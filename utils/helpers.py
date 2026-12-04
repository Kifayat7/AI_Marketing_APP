def can_access_section(role_name: str | None, section_name: str) -> bool:
    if not role_name:
        return False
    if role_name == "Super Admin":
        return True
    allowed_by_role = {
        "Agency Admin": {
            "Dashboard",
            "Client Management",
            "Social Media Accounts",
            "AI Content Generator",
            "Content Studio",
            "Media Library",
            "Content Calendar",
            "Social Media Publishing",
            "Campaign Management",
            "Email Marketing",
            "Customer Management",
            "Analytics & Reports",
            "Settings",
        },
        "Marketing Manager": {
            "Dashboard",
            "AI Content Generator",
            "Content Studio",
            "Media Library",
            "Content Calendar",
            "Social Media Publishing",
            "Campaign Management",
            "Email Marketing",
            "Customer Management",
            "Analytics & Reports",
        },
        "Content Creator": {
            "Dashboard",
            "AI Content Generator",
            "Content Studio",
            "Media Library",
            "Content Calendar",
        },
        "Client User": {
            "Dashboard",
            "Analytics & Reports",
        },
    }
    return section_name in allowed_by_role.get(role_name, {"Dashboard"})
