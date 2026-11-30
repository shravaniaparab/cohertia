from collections import Counter

from ..auth import now


def fetch_github_profile_summary(client, user: dict) -> dict:
    repositories = client.get("https://api.github.com/user/repos", params={
        "visibility": "public", "affiliation": "owner", "sort": "updated", "per_page": 30,
    })
    repositories.raise_for_status()
    events = client.get(f"https://api.github.com/users/{user['login']}/events/public", params={"per_page": 30})
    events.raise_for_status()
    public = [repo for repo in repositories.json() if not repo["private"]]
    activity = Counter(event["type"] for event in events.json() if event.get("public"))
    return {
        "source": "GitHub API", "fetched_at": now(), "public_repos": user["public_repos"],
        "repositories": [
            {"name": repo["name"], "url": repo["html_url"], "language": repo["language"], "updated_at": repo["updated_at"]}
            for repo in public
        ],
        "languages": sorted({repo["language"] for repo in public if repo["language"]}),
        "recent_public_events": dict(activity),
        "limitations": "Based on the first 30 recently updated public owned repositories and first 30 public events. Repository languages are GitHub primary languages. Activity and ownership do not establish proficiency.",
    }
