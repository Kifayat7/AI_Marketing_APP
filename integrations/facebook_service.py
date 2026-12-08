"""Facebook Pages through the official Graph API (never passwords, never scraping)."""
import requests
import config


def _url(path):
    return f"https://graph.facebook.com/{config.GRAPH_VERSION}/{path}"


def _error(r):
    try:
        return r.json().get("error", {}).get("message") or r.text[:200]
    except Exception:
        return r.text[:200] or f"HTTP {r.status_code}"


def validate_page(page_id, token):
    """Returns (ok, page name or error message)."""
    try:
        r = requests.get(_url(page_id), params={"fields": "name", "access_token": token}, timeout=20)
    except requests.RequestException as e:
        return False, f"Network error: {e}"
    return (True, r.json().get("name", "Facebook Page")) if r.ok else (False, _error(r))


def publish(page_id, token, caption, media=None):
    """media = {'kind': 'image'|'video', 'name', 'data', 'mime'} or None. Returns (ok, post id or error)."""
    try:
        if not media:
            r = requests.post(_url(f"{page_id}/feed"), data={"message": caption, "access_token": token}, timeout=30)
        elif media["kind"] == "image":
            r = requests.post(_url(f"{page_id}/photos"), data={"message": caption, "access_token": token},
                              files={"source": (media["name"], media["data"], media["mime"])}, timeout=120)
        else:
            r = requests.post(_url(f"{page_id}/videos"), data={"description": caption, "access_token": token},
                              files={"source": (media["name"], media["data"], media["mime"])}, timeout=600)
    except requests.RequestException as e:
        return False, f"Network error: {e}"
    if r.ok:
        j = r.json()
        return True, str(j.get("post_id") or j.get("id"))
    return False, _error(r)


def engagement(post_id, token):
    """Likes / comments / shares of one post. Returns (ok, dict or error)."""
    try:
        r = requests.get(_url(post_id), params={"fields": "likes.summary(true).limit(0),comments.summary(true).limit(0),shares",
                                                "access_token": token}, timeout=20)
    except requests.RequestException as e:
        return False, f"Network error: {e}"
    if not r.ok:
        return False, _error(r)
    j = r.json()
    return True, {"likes": j.get("likes", {}).get("summary", {}).get("total_count", 0),
                  "comments": j.get("comments", {}).get("summary", {}).get("total_count", 0),
                  "shares": j.get("shares", {}).get("count", 0)}
