"""Connected social accounts. Tokens are encrypted; nothing sensitive is ever returned to a page."""
from sqlalchemy import select, func
from database import session_scope
from models import SocialAccount, SocialToken, Client
from utils.permissions import require
from utils.crypto import encrypt, decrypt
from utils.helpers import utcnow
from services import activity_service
from services.scope import scoped
from services.subscription_service import require_active, limits, access_state
from integrations import facebook_service, instagram_service, linkedin_service


def list_accounts(user, client_id=None):
    with session_scope() as s:
        q = scoped(user, select(SocialAccount, Client).join(Client, Client.id == SocialAccount.client_id), SocialAccount)
        if client_id:
            q = q.where(SocialAccount.client_id == client_id)
        out = []
        for a, c in s.execute(q.order_by(Client.business_name, SocialAccount.platform)):
            tok = s.scalar(select(SocialToken).where(SocialToken.account_id == a.id))
            status = a.status
            if status == "connected" and tok and tok.expires_at and tok.expires_at < utcnow():
                status = "expired"
            out.append({"id": a.id, "client_id": c.id, "client": c.business_name, "platform": a.platform, "name": a.account_name,
                        "status": status, "demo": a.is_demo, "expires": tok.expires_at if tok else None,
                        "connected_at": a.connected_at, "error": a.last_error})
        return out


def add_account(actor, client_id, platform, name, external_id, token, expires_at=None):
    """Used by OAuth and the manual token forms. actor needs id, role, tenant_id. Returns (ok, message)."""
    if access_state(actor) != "active":
        return False, "Your subscription is not active."
    tid = actor.get("tenant_id")
    with session_scope() as s:
        if not s.scalar(select(Client.id).where(Client.id == client_id, Client.tenant_id == tid)):
            return False, "Client not found."
        acc = s.scalar(select(SocialAccount).where(SocialAccount.client_id == client_id, SocialAccount.platform == platform,
                                                   SocialAccount.external_id == str(external_id)))
        if not acc:
            used = s.scalar(select(func.count(SocialAccount.id)).where(
                SocialAccount.is_demo.is_(False), SocialAccount.client_id.in_(select(Client.id).where(Client.tenant_id == tid)))) or 0
            if used >= limits(actor)["max_social"]:
                return False, "Your plan's social account limit is reached."
            acc = SocialAccount(client_id=client_id, platform=platform, external_id=str(external_id), account_name=name)
            s.add(acc); s.flush()
        acc.account_name, acc.status, acc.connected_at, acc.last_error = name, "connected", utcnow(), None
        tok = s.scalar(select(SocialToken).where(SocialToken.account_id == acc.id))
        if not tok:
            tok = SocialToken(account_id=acc.id); s.add(tok)
        tok.token_encrypted, tok.expires_at = encrypt(token), expires_at
        aid = acc.id
    activity_service.log(actor, "Connected account", f"{platform}: {name}", client_id)
    return True, f"{platform} account '{name}' connected."


def _guard(user):
    require(user, "social.manage")
    require_active(user)


def connect_facebook_token(user, client_id, page_id, token):
    _guard(user)
    ok, res = facebook_service.validate_page((page_id or "").strip(), (token or "").strip())
    return add_account(user, client_id, "Facebook", res, page_id.strip(), token.strip()) if ok else (False, res)


def connect_instagram_token(user, client_id, ig_id, token):
    _guard(user)
    ok, res = instagram_service.validate_account((ig_id or "").strip(), (token or "").strip())
    return add_account(user, client_id, "Instagram", res, ig_id.strip(), token.strip()) if ok else (False, res)


def connect_linkedin_token(user, client_id, token, org_id=""):
    _guard(user)
    ok, res = linkedin_service.validate((token or "").strip())
    if not ok:
        return False, res
    name, urn = res
    if (org_id or "").strip():
        urn, name = f"urn:li:organization:{org_id.strip()}", f"{name} (company page {org_id.strip()})"
    return add_account(user, client_id, "LinkedIn", name, urn, token.strip())


def add_demo_account(user, client_id, platform):
    """Clearly labelled demo account: posts to it are NOT sent anywhere."""
    _guard(user)
    with session_scope() as s:
        c = s.scalar(scoped(user, select(Client).where(Client.id == client_id), Client))
        if not c:
            return False, "Client not found."
        s.add(SocialAccount(client_id=client_id, platform=platform, account_name=f"{c.business_name} {platform} (DEMO)",
                            external_id="demo", status="demo", is_demo=True, connected_at=utcnow()))
    return True, "Demo account added. Posts to it are never sent to a real platform."


def token_for(account_id):
    """Decrypted token for internal use only (publishing). Returns None if missing or expired."""
    with session_scope() as s:
        tok = s.scalar(select(SocialToken).where(SocialToken.account_id == account_id))
        if not tok or not tok.token_encrypted:
            return None
        if tok.expires_at and tok.expires_at < utcnow():
            return None
        try:
            return decrypt(tok.token_encrypted)
        except Exception:
            return None


def check_account(user, account_id):
    """Asks the platform whether the saved token still works."""
    _guard(user)
    with session_scope() as s:
        a = s.scalar(scoped(user, select(SocialAccount).where(SocialAccount.id == account_id), SocialAccount))
        if not a:
            return False, "Account not found."
        platform, ext, demo = a.platform, a.external_id, a.is_demo
    if demo:
        return True, "Demo account (nothing to check)."
    token = token_for(account_id)
    if not token:
        ok, res = False, "Token missing or expired. Please reconnect."
    elif platform == "Facebook":
        ok, res = facebook_service.validate_page(ext, token)
    elif platform == "Instagram":
        ok, res = instagram_service.validate_account(ext, token)
    else:
        ok, res = linkedin_service.validate(token)
    with session_scope() as s:
        a = s.get(SocialAccount, account_id)
        a.status, a.last_error = ("connected", None) if ok else ("expired", str(res)[:300])
    return ok, "Connection is working." if ok else f"Problem: {res}"


def disconnect(user, account_id):
    """Deletes the stored token. The account stays in the list (and in post history) as disconnected."""
    _guard(user)
    with session_scope() as s:
        a = s.scalar(scoped(user, select(SocialAccount).where(SocialAccount.id == account_id), SocialAccount))
        if not a:
            return False, "Account not found."
        for t in s.scalars(select(SocialToken).where(SocialToken.account_id == account_id)):
            s.delete(t)
        a.status, name, cid = "disconnected", a.account_name, a.client_id
    activity_service.log(user, "Disconnected account", name, cid)
    return True, "Disconnected. Your access token was deleted."


def remove(user, account_id):
    _guard(user)
    with session_scope() as s:
        a = s.scalar(scoped(user, select(SocialAccount).where(SocialAccount.id == account_id), SocialAccount))
        if not a:
            return False, "Account not found."
        s.delete(a)
    return True, "Account removed."
