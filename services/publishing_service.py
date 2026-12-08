"""Create, edit, schedule and publish posts through the official platform APIs.
A post is marked 'published' ONLY when the platform confirms it. Failures keep the real error message."""
from datetime import timedelta
from sqlalchemy import select
import config
from database import session_scope
from models import Post, SocialAccount, SocialToken, Client, MediaFile, Campaign
from utils.permissions import require
from utils.helpers import utcnow
from services import activity_service, social_service
from services.scope import scoped
from services.subscription_service import require_active, access_state
from integrations import facebook_service, instagram_service, linkedin_service

VIDEO_EXT = (".mp4", ".mov")


def full_text(caption, hashtags):
    return (caption or "").strip() + (f"\n\n{hashtags.strip()}" if (hashtags or "").strip() else "")


def validate_post(platform, caption, hashtags, media, media_url):
    """Returns a list of problems (empty = OK). Checks platform rules BEFORE anything is sent."""
    errs, text = [], full_text(caption, hashtags)
    limit = config.CAPTION_LIMITS.get(platform, 3000)
    if len(text) > limit:
        errs.append(f"{platform} text is {len(text)} characters (limit {limit}).")
    if platform == "Instagram":
        url = (media_url or "").strip()
        if not url.startswith("https://"):
            errs.append("Instagram needs a PUBLIC https link to the image or video (Instagram downloads it itself).")
        elif url.lower().endswith(".png"):
            errs.append("Instagram only accepts JPEG images (or MP4 for Reels).")
    elif not text.strip() and not media:
        errs.append("Write some text or add a picture.")
    if platform == "LinkedIn" and media and media["kind"] == "video":
        errs.append("Video posts to LinkedIn are not supported yet. Use an image or text.")
    return errs


def _media(s, media_id):
    m = s.get(MediaFile, media_id) if media_id else None
    if not m:
        return None
    return {"kind": "video" if (m.mime or "").startswith("video") else "image", "name": m.filename, "data": m.data, "mime": m.mime}


def _row(p, client, acc):
    return {"id": p.id, "client_id": p.client_id, "client": client, "platform": p.platform, "account_id": p.account_id,
            "account": acc, "headline": p.headline, "caption": p.caption, "hashtags": p.hashtags, "status": p.status,
            "scheduled_at": p.scheduled_at, "published_at": p.published_at, "error": p.error_message,
            "media_id": p.media_id, "media_url": p.media_url, "campaign_id": p.campaign_id, "demo": p.is_demo,
            "retries": p.retry_count or 0, "external_id": p.external_post_id}


def _own(s, user, post_id):
    return s.scalar(scoped(user, select(Post).where(Post.id == post_id), Post))


def create_posts(user, client_id, targets, captions, headline="", hashtags="", media_id=None, media_url="",
                 campaign_id=None, schedule_utc=None):
    """targets = [(platform, account_id or None)]. captions = {'default': text, 'Instagram': text...}.
    Saves drafts, or scheduled posts if schedule_utc is given. Returns (ok, message, [post ids])."""
    require(user, "posts.write"); require_active(user)
    if schedule_utc:
        require(user, "posts.publish")
    if not targets:
        return False, "Choose at least one account or platform.", []
    ids = []
    with session_scope() as s:
        if not s.scalar(scoped(user, select(Client.id).where(Client.id == client_id), Client)):
            return False, "Client not found.", []
        if media_id and not s.scalar(scoped(user, select(MediaFile.id).where(MediaFile.id == media_id), MediaFile)):
            return False, "Media file not found.", []
        for platform, acc_id in targets:
            if acc_id and not s.scalar(scoped(user, select(SocialAccount.id).where(
                    SocialAccount.id == acc_id, SocialAccount.client_id == client_id), SocialAccount)):
                return False, "Account not found.", []
            p = Post(client_id=client_id, platform=platform, account_id=acc_id, headline=(headline or "").strip(),
                     caption=(captions.get(platform) or captions.get("default") or "").strip(), hashtags=(hashtags or "").strip(),
                     media_id=media_id, media_url=(media_url or "").strip() or None, campaign_id=campaign_id, status="draft")
            s.add(p); s.flush(); ids.append(p.id)
    activity_service.log(user, "Created posts", f"{len(ids)} post(s)", client_id)
    if schedule_utc:
        bad = []
        for pid in ids:
            ok, msg = schedule_post(user, pid, schedule_utc)
            if not ok:
                bad.append(f"#{pid}: {msg}")
        if bad:
            return False, "Saved as drafts, but could not schedule: " + " | ".join(bad), ids
        return True, f"Scheduled {len(ids)} post(s).", ids
    return True, f"Saved {len(ids)} draft(s).", ids


def update_post(user, post_id, **fields):
    require(user, "posts.write"); require_active(user)
    allowed = {"headline", "caption", "hashtags", "media_id", "media_url", "account_id", "campaign_id"}
    with session_scope() as s:
        p = _own(s, user, post_id)
        if not p:
            return False, "Post not found."
        if p.status in ("published", "publishing"):
            return False, "A published post cannot be edited."
        if fields.get("account_id") and not s.scalar(scoped(user, select(SocialAccount.id).where(
                SocialAccount.id == fields["account_id"], SocialAccount.client_id == p.client_id), SocialAccount)):
            return False, "Account not found."
        for k, v in fields.items():
            if k in allowed:
                setattr(p, k, v)
        if p.status == "failed":
            p.status, p.error_message = "draft", None
    return True, "Post updated."


def schedule_post(user, post_id, when_utc):
    """Also used to reschedule. when_utc is naive UTC."""
    require(user, "posts.publish"); require_active(user)
    if when_utc < utcnow() + timedelta(minutes=1):
        return False, "Choose a time in the future."
    with session_scope() as s:
        p = _own(s, user, post_id)
        if not p:
            return False, "Post not found."
        if p.status in ("published", "publishing"):
            return False, "This post was already published."
        acc = s.get(SocialAccount, p.account_id) if p.account_id else None
        if not acc or acc.status not in ("connected", "demo"):
            return False, "Choose a connected account for this post first."
        errs = validate_post(p.platform, p.caption, p.hashtags, _media(s, p.media_id), p.media_url)
        if errs:
            return False, " ".join(errs)
        p.status, p.scheduled_at, p.error_message = "scheduled", when_utc, None
        cid = p.client_id
    activity_service.log(user, "Scheduled post", f"#{post_id}", cid)
    return True, "Scheduled."


def unschedule(user, post_id):
    require(user, "posts.publish"); require_active(user)
    with session_scope() as s:
        p = _own(s, user, post_id)
        if not p or p.status != "scheduled":
            return False, "Only scheduled posts can be moved back to drafts."
        p.status, p.scheduled_at = "draft", None
    return True, "Moved back to drafts."


def delete_post(user, post_id):
    require(user, "posts.write"); require_active(user)
    with session_scope() as s:
        p = _own(s, user, post_id)
        if not p:
            return False, "Post not found."
        if p.status == "publishing":
            return False, "This post is being published right now."
        s.delete(p)
    return True, "Post deleted."


def duplicate_post(user, post_id):
    require(user, "posts.write"); require_active(user)
    with session_scope() as s:
        p = _own(s, user, post_id)
        if not p:
            return False, "Post not found."
        s.add(Post(client_id=p.client_id, campaign_id=p.campaign_id, account_id=p.account_id, platform=p.platform,
                   headline=p.headline, caption=p.caption, hashtags=p.hashtags, media_id=p.media_id, media_url=p.media_url,
                   status="draft"))
    return True, "Duplicated as a draft."


def list_posts(user, client_id=None, platform=None, status=None, campaign_id=None, start=None, end=None, limit=500):
    with session_scope() as s:
        q = scoped(user, select(Post, Client.business_name, SocialAccount.account_name)
                   .join(Client, Client.id == Post.client_id).outerjoin(SocialAccount, SocialAccount.id == Post.account_id), Post)
        if client_id:
            q = q.where(Post.client_id == client_id)
        if platform and platform != "All":
            q = q.where(Post.platform == platform)
        if status and status != "All":
            q = q.where(Post.status == status)
        if campaign_id:
            q = q.where(Post.campaign_id == campaign_id)
        when = Post.scheduled_at
        if start:
            q = q.where(when >= start)
        if end:
            q = q.where(when < end)
        q = q.order_by(Post.created_at.desc(), Post.id.desc()).limit(limit)
        return [_row(p, c, a) for p, c, a in s.execute(q)]


# ------------------------------ publishing ------------------------------
def _finish(post_id, ok, result, demo=False):
    with session_scope() as s:
        p = s.get(Post, post_id)
        if ok:
            p.status, p.published_at, p.external_post_id = "published", utcnow(), str(result)
            p.error_message = "DEMO account: nothing was sent to the platform." if demo else None
            p.is_demo = bool(demo)
        else:
            p.status, p.error_message, p.retry_count = "failed", str(result)[:500], (p.retry_count or 0) + 1
        cid = p.client_id
    return cid


def publish_post(post_id, actor=None):
    """Sends ONE post now. actor=None is used by the background scheduler. Returns (ok, message)."""
    if actor is not None:
        require(actor, "posts.publish"); require_active(actor)
    with session_scope() as s:
        p = _own(s, actor, post_id) if actor is not None else s.get(Post, post_id)
        if not p:
            return False, "Post not found."
        if p.status in ("published", "publishing"):
            return False, "This post is already published or being published."
        acc = s.get(SocialAccount, p.account_id) if p.account_id else None
        media = _media(s, p.media_id)
        info = {"platform": p.platform, "text": full_text(p.caption, p.hashtags), "caption": p.caption, "hashtags": p.hashtags,
                "media_url": p.media_url, "media": media, "acc": acc.id if acc else None, "ext": acc.external_id if acc else None,
                "demo": bool(acc and acc.is_demo), "acc_status": acc.status if acc else None}
        if not acc:
            p.status, p.error_message = "failed", "No account selected for this post."
            return False, "No account selected for this post."
        errs = validate_post(info["platform"], info["caption"], info["hashtags"], media, info["media_url"])
        if errs:
            p.status, p.error_message = "failed", " ".join(errs)
            return False, " ".join(errs)
        p.status = "publishing"
    if info["demo"]:
        cid = _finish(post_id, True, "DEMO", demo=True)
        return True, "Demo account: marked as published, NOT sent to any platform."
    token = social_service.token_for(info["acc"])
    if not token:
        _finish(post_id, False, "The account token is missing or expired. Reconnect the account in Social Media Accounts.")
        return False, "Account token missing or expired. Reconnect the account."
    try:
        if info["platform"] == "Facebook":
            ok, res = facebook_service.publish(info["ext"], token, info["text"], info["media"])
        elif info["platform"] == "Instagram":
            url = info["media_url"]
            ok, res = instagram_service.publish(info["ext"], token, info["text"], url, url.lower().endswith(VIDEO_EXT))
        else:
            img = info["media"] if info["media"] and info["media"]["kind"] == "image" else None
            ok, res = linkedin_service.publish(info["ext"], token, info["text"], img)
    except Exception as e:                       # never leave a post stuck in 'publishing'
        ok, res = False, f"Unexpected error: {e}"
    cid = _finish(post_id, ok, res)
    activity_service.log(actor or {"name": "scheduler"}, "Published post" if ok else "Publishing failed", f"#{post_id} {info['platform']}" + ("" if ok else f": {res}"), cid)
    return (True, f"Published to {info['platform']}.") if ok else (False, f"{info['platform']} said: {res}")


def publish_due():
    """Called every minute by the scheduler (and by worker.py). Publishes posts whose time has come,
    but only for agencies whose subscription is active."""
    with session_scope() as s:
        rows = [(r[0], r[1]) for r in s.execute(
            select(Post.id, Client.tenant_id).join(Client, Client.id == Post.client_id)
            .where(Post.status == "scheduled", Post.scheduled_at <= utcnow()).order_by(Post.scheduled_at).limit(50))]
    active, results = {}, []
    for pid, tid in rows:
        if tid not in active:
            active[tid] = tid is None or access_state({"id": tid, "role": "Agency Admin", "tenant_id": tid}) == "active"
        if not active[tid]:
            _finish(pid, False, "Subscription is not active, so the scheduled post was not sent.")
            results.append((pid, False, "Subscription not active."))
        else:
            results.append((pid, *publish_post(pid)))
    return results


def retry(user, post_id):
    require(user, "posts.publish"); require_active(user)
    with session_scope() as s:
        p = _own(s, user, post_id)
        if not p or p.status != "failed":
            return False, "Only failed posts can be retried."
        p.status, p.error_message = "draft", None
    return publish_post(post_id, user)


def reset_stuck(user):
    """A post stuck in 'publishing' for >15 minutes (app was closed mid-send) becomes failed so it can be retried."""
    require(user, "posts.publish")
    n = 0
    with session_scope() as s:
        for p in s.scalars(scoped(user, select(Post).where(Post.status == "publishing"), Post)):
            p.status, p.error_message = "failed", "Interrupted while publishing. Check the platform before retrying to avoid a duplicate."
            n += 1
    return n
