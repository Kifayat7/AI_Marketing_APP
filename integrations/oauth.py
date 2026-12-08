"""Official 'Log in with Facebook / LinkedIn' connection flows. We only ever receive tokens, never passwords."""
from datetime import timedelta
from urllib.parse import urlencode
import requests
from sqlalchemy import select
import config
from database import session_scope
from models import OAuthState
from utils.security import new_token, hash_token
from utils.helpers import utcnow
from services import social_service

META_SCOPES = ("pages_show_list,pages_manage_posts,pages_read_engagement,read_insights,"
               "instagram_basic,instagram_content_publish,instagram_manage_insights")


def configured(platform):
    if platform == "meta":
        return bool(config.META_APP_ID and config.META_APP_SECRET)
    return bool(config.LINKEDIN_CLIENT_ID and config.LINKEDIN_CLIENT_SECRET)


def start_url(user, client_id, platform):
    """Creates a one-time state and returns the official login URL."""
    state = new_token()
    with session_scope() as s:
        s.add(OAuthState(state_hash=hash_token(state), user_id=user["id"], tenant_id=user.get("tenant_id"),
                         client_id=client_id, platform=platform, expires_at=utcnow() + timedelta(minutes=15)))
    if platform == "meta":
        q = {"client_id": config.META_APP_ID, "redirect_uri": config.OAUTH_REDIRECT, "state": state,
             "scope": META_SCOPES, "response_type": "code"}
        return f"https://www.facebook.com/{config.GRAPH_VERSION}/dialog/oauth?{urlencode(q)}"
    q = {"response_type": "code", "client_id": config.LINKEDIN_CLIENT_ID, "redirect_uri": config.OAUTH_REDIRECT,
         "state": state, "scope": config.LINKEDIN_SCOPES}
    return f"https://www.linkedin.com/oauth/v2/authorization?{urlencode(q)}"


def handle_callback(code, state):
    """Called when the platform sends the user back with ?code=...&state=... Returns (ok, message)."""
    with session_scope() as s:
        row = s.scalar(select(OAuthState).where(OAuthState.state_hash == hash_token(state or "")))
        if not row or row.used_at or row.expires_at < utcnow():
            return False, "This connection link expired. Go to Social Media Accounts and start again."
        row.used_at = utcnow()
        platform, client_id = row.platform, row.client_id
        actor = {"id": row.user_id, "role": "Agency Admin", "tenant_id": row.tenant_id}
    try:
        return _meta(code, actor, client_id) if platform == "meta" else _linkedin(code, actor, client_id)
    except Exception as e:
        return False, f"Connection failed: {e}"


def _meta(code, actor, client_id):
    g = f"https://graph.facebook.com/{config.GRAPH_VERSION}"
    base = {"client_id": config.META_APP_ID, "client_secret": config.META_APP_SECRET}
    r = requests.get(f"{g}/oauth/access_token", params={**base, "redirect_uri": config.OAUTH_REDIRECT, "code": code}, timeout=30)
    if not r.ok:
        return False, r.json().get("error", {}).get("message", "Facebook rejected the login.")
    short = r.json()["access_token"]
    r = requests.get(f"{g}/oauth/access_token", params={**base, "grant_type": "fb_exchange_token", "fb_exchange_token": short}, timeout=30)
    long_token = r.json().get("access_token", short) if r.ok else short
    r = requests.get(f"{g}/me/accounts", params={"fields": "id,name,access_token,instagram_business_account{id,username}",
                                                  "limit": 100, "access_token": long_token}, timeout=30)
    pages = r.json().get("data", []) if r.ok else []
    if not pages:
        return False, "No Facebook Pages were shared. Start again and tick the Pages you want to connect."
    done, notes = [], []
    for p in pages:
        ok, msg = social_service.add_account(actor, client_id, "Facebook", p["name"], p["id"], p["access_token"])
        (done if ok else notes).append(p["name"] if ok else msg)
        ig = p.get("instagram_business_account")
        if ig:
            ok, msg = social_service.add_account(actor, client_id, "Instagram", "@" + ig.get("username", "instagram"), ig["id"], p["access_token"])
            (done if ok else notes).append("@" + ig.get("username", "instagram") if ok else msg)
    text = f"Connected: {', '.join(done)}." if done else "Nothing was connected."
    return bool(done), text + (" Skipped: " + "; ".join(sorted(set(notes))) if notes else "")


def _linkedin(code, actor, client_id):
    r = requests.post("https://www.linkedin.com/oauth/v2/accessToken", timeout=30, data={
        "grant_type": "authorization_code", "code": code, "redirect_uri": config.OAUTH_REDIRECT,
        "client_id": config.LINKEDIN_CLIENT_ID, "client_secret": config.LINKEDIN_CLIENT_SECRET})
    if not r.ok:
        return False, r.json().get("error_description", "LinkedIn rejected the login.")
    j = r.json()
    from integrations import linkedin_service
    ok, info = linkedin_service.validate(j["access_token"])
    if not ok:
        return False, info
    name, urn = info
    ok, msg = social_service.add_account(actor, client_id, "LinkedIn", name, urn, j["access_token"],
                                         utcnow() + timedelta(seconds=int(j.get("expires_in", 5184000))))
    return ok, f"Connected LinkedIn: {name}." if ok else msg
