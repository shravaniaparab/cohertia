def workspace_state(account, details):
    category = details["account_category"]
    builder_ready = bool(details["completed_at"])
    workspaces = []
    if account["verified_at"]:
        if builder_ready:
            workspaces.append("builder")
        if account["recruiter_status"] == "approved":
            workspaces.append("recruiter")
        if account["organiser_status"] == "approved":
            workspaces.append("organiser")
        if account["reviewer"] and (builder_ready or category != "builder"):
            workspaces.append("reviewer")
    current = details["active_workspace"]
    if current not in workspaces:
        current = category if category in workspaces else next(iter(workspaces), None)
    return {
        "account_category": category,
        "active_workspace": current,
        "available_workspaces": workspaces,
        "builder_ready": builder_ready,
        "onboarded": builder_ready or (category != "builder" and account[f"{category}_status"] != "none"),
        "organiser_status": account["organiser_status"],
    }
