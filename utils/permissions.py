ROLE_PERMISSIONS: dict[str, set[str]] = {
    "Super Admin": set(),
    "Agency Admin": set(),
    "Marketing Manager": {"Settings"},
    "Content Creator": {"Settings", "Client Management"},
    "Client User": {"Client Management", "Social Media Accounts", "Settings"},
}


def can_access_section(role_name: str, section_name: str) -> bool:
    """Return True if the user's role is permitted to view the given section."""
    if role_name in ("Super Admin", "Agency Admin"):
        return True
    restricted = ROLE_PERMISSIONS.get(role_name, {"Settings"})
    return section_name not in restricted
