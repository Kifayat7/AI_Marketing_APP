"""Instagram Professional accounts (Graph API). Instagram can only fetch media from a PUBLIC https URL."""
import time
import requests
import config


def _url(path):
    return f"https://graph.facebook.com/{config.GRAPH_VERSION}/{path}"


def _error(r):
    try:
        return r.json().get("error", {}).get("message") or r.text[:200]
    except Exception:
        return r.text[:200] or f"HTTP {r.status_code}"


def validate_account(ig_id, token):
    try:
        r = requests.get(_url(ig_id), params={"fields": "username", "access_token": token}, timeout=20)
    except requests.RequestException as e:
        return False, f"Network error: {e}"
    return (True, "@" + r.json().get("username", "instagram")) if r.ok else (False, _error(r))


def publish(ig_id, token, caption, media_url, is_video=False):
    """Two steps: create a media container, then publish it. Returns (ok, media id or error)."""
    data = {"caption": caption, "access_token": token}
    data.update({"media_type": "REELS", "video_url": media_url} if is_video else {"image_url": media_url})
    try:
        r = requests.post(_url(f"{ig_id}/media"), data=data, timeout=60)
        if not r.ok:
            return False, _error(r)
        container = r.json()["id"]
        if is_video:                                   # videos need processing time
            for _ in range(24):
                st = requests.get(_url(container), params={"fields": "status_code", "access_token": token}, timeout=20).json()
                if st.get("status_code") == "FINISHED":
                    break
                if st.get("status_code") == "ERROR":
                    return False, "Instagram could not process the video."
                time.sleep(5)
        r = requests.post(_url(f"{ig_id}/media_publish"), data={"creation_id": container, "access_token": token}, timeout=60)
    except requests.RequestException as e:
        return False, f"Network error: {e}"
    return (True, str(r.json().get("id"))) if r.ok else (False, _error(r))


def engagement(media_id, token):
    try:
        r = requests.get(_url(media_id), params={"fields": "like_count,comments_count", "access_token": token}, timeout=20)
    except requests.RequestException as e:
        return False, f"Network error: {e}"
    if not r.ok:
        return False, _error(r)
    j = r.json()
    return True, {"likes": j.get("like_count", 0), "comments": j.get("comments_count", 0), "shares": 0}
