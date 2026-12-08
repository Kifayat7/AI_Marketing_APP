"""LinkedIn posting through the official Posts API. author = 'urn:li:person:ID' or 'urn:li:organization:ID'."""
import requests
import config

API = "https://api.linkedin.com"


def _headers(token, json_body=True):
    h = {"Authorization": f"Bearer {token}", "X-Restli-Protocol-Version": "2.0.0", "LinkedIn-Version": config.LINKEDIN_VERSION}
    if json_body:
        h["Content-Type"] = "application/json"
    return h


def _error(r):
    try:
        j = r.json()
        return j.get("message") or j.get("error_description") or r.text[:200]
    except Exception:
        return r.text[:200] or f"HTTP {r.status_code}"


def _escape(text):
    """LinkedIn treats these characters specially in post text."""
    for ch in "\\|{}@[]()<>*_~":
        text = text.replace(ch, "\\" + ch)
    return text


def validate(token):
    """Returns (ok, (name, person urn) or error)."""
    try:
        r = requests.get(f"{API}/v2/userinfo", headers=_headers(token, False), timeout=20)
    except requests.RequestException as e:
        return False, f"Network error: {e}"
    if not r.ok:
        return False, _error(r)
    j = r.json()
    return True, (j.get("name") or "LinkedIn member", f"urn:li:person:{j.get('sub')}")


def publish(author, token, text, image=None):
    """image = {'name','data','mime'} or None. Returns (ok, post id or error)."""
    body = {"author": author, "commentary": _escape(text), "visibility": "PUBLIC",
            "distribution": {"feedDistribution": "MAIN_FEED", "targetEntities": [], "thirdPartyDistributionChannels": []},
            "lifecycleState": "PUBLISHED", "isReshareDisabledByAuthor": False}
    try:
        if image:
            r = requests.post(f"{API}/rest/images?action=initializeUpload", headers=_headers(token),
                              json={"initializeUploadRequest": {"owner": author}}, timeout=30)
            if not r.ok:
                return False, _error(r)
            v = r.json()["value"]
            up = requests.put(v["uploadUrl"], data=image["data"], headers={"Authorization": f"Bearer {token}"}, timeout=120)
            if not up.ok:
                return False, f"Image upload failed ({up.status_code})."
            body["content"] = {"media": {"id": v["image"], "altText": "Post image"}}
        r = requests.post(f"{API}/rest/posts", headers=_headers(token), json=body, timeout=30)
    except requests.RequestException as e:
        return False, f"Network error: {e}"
    return (True, r.headers.get("x-restli-id", "ok")) if r.status_code in (200, 201) else (False, _error(r))
