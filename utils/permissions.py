"""Role-based access control. Pages are hidden by role AND services re-check permissions."""
SA, AA, MM, CC, CU = "Super Admin", "Agency Admin", "Marketing Manager", "Content Creator", "Client User"
ALL = {SA, AA, MM, CC, CU}

PAGE_ACCESS = {
    "dashboard": {AA, MM, CC, CU},
    "clients": {SA, AA, MM},
    "social_accounts": {AA, MM},
    "content_studio": {AA, MM, CC},
    "ai_generator": {AA, MM, CC},
    "content_calendar": {AA, MM, CC, CU},
    "publishing": {AA, MM},
    "campaigns": {AA, MM},
    "email_marketing": {AA, MM},
    "customers": {AA, MM},
    "analytics": {AA, MM, CC, CU},
    "media_library": {AA, MM, CC, CU},
    "settings": ALL,
    "subscription": {AA},
}

PERMISSIONS = {
    "clients.write": {SA, AA, MM},
    "clients.delete": {SA, AA},
    "users.manage": {AA},
    "demo.manage": {SA, AA},
    "posts.write": {AA, MM, CC},
    "posts.publish": {AA, MM},
    "social.manage": {AA, MM},
    "campaigns.write": {AA, MM},
    "media.write": {AA, MM, CC},
    "owner": {SA},
}

def can(user: dict, perm: str) -> bool:
    return bool(user) and user.get("role") in PERMISSIONS.get(perm, set())

def can_view(user: dict, page: str) -> bool:
    return bool(user) and user.get("role") in PAGE_ACCESS.get(page, set())

def require(user: dict, perm: str):
    if not can(user, perm):
        raise PermissionError("You do not have permission to do that.")

def is_owner(user) -> bool:
    return bool(user) and user.get("role") == SA
