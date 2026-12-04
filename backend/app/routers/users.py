from datetime import datetime
from functools import lru_cache
from typing import Annotated, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError, available_timezones

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, StringConstraints

from ..auth import Verified, is_recent_auth, now, security_notice
from ..database import db_session, jdumps, jloads

router = APIRouter(prefix="/api/users", tags=["profiles"])
Role = Literal["student","developer","designer","researcher","working_professional","other","recruiter","organiser"]
Track = Literal["backend","frontend","ai_ml","product_design","devops_security","leadership_ops"]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=160)]
TimeWindow = Annotated[str, StringConstraints(pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]-(?:[01][0-9]|2[0-3]):[0-5][0-9]$")]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Skill(Input):
    name: Text
    track: Track
    proficiency: Literal["learning","practising","experienced","advanced"]
    priority: Literal["primary","secondary"]


class Roles(Input):
    roles: list[Role] = Field(min_length=1, max_length=8)


class Personal(Input):
    name: Text
    headline: Text
    bio: str = Field(default="", max_length=2000)
    country: ShortText = ""
    timezone: Text = "UTC"
    education: str = Field(default="", max_length=1600)
    experience: str = Field(default="", max_length=1600)
    experience_years: float = Field(default=0, ge=0, le=80)
    languages: list[Text] = Field(default_factory=list, max_length=15)
    portfolio: list[HttpUrl] = Field(default_factory=list, max_length=10)
    picture: HttpUrl | None = None


class Skills(Input):
    skills: list[Skill] = Field(max_length=40)
    interests: list[Text] = Field(default_factory=list, max_length=20)
    domains: list[Text] = Field(default_factory=list, max_length=20)
    learning: list[Text] = Field(default_factory=list, max_length=20)
    previous_experience: str = Field(default="", max_length=1600)


class Integration(Input):
    linkedin: HttpUrl | None = None
    portfolio: HttpUrl | None = None


class Collaboration(Input):
    hours: int = Field(ge=1, le=80)
    team_size: int = Field(ge=2, le=6)
    communication: Literal["balanced","async_structured","sync_collaborative"]
    commitment: Literal["short_project","ongoing","flexible"]
    experience_level: Literal["new_to_projects","some_projects","experienced"]
    goal: Literal["learn","compete","build","flexible"]
    working_hours: TimeWindow
    working_style: Literal["deep_focus","rapid_iteration","research_driven","user_centric"] = "rapid_iteration"
    leadership: Literal["lead","co_lead","specialist","facilitator"] = "specialist"
    collaboration: Literal["pair_programming","autonomous_modules","cross_functional_sprints"] = "cross_functional_sprints"


class Career(Input):
    looking_for: list[Literal["full_time","internship","remote","international","research","freelance"]] = Field(default_factory=list, max_length=6)
    preferred_roles: list[Text] = Field(default_factory=list, max_length=15)
    min_salary_usd: int | None = Field(default=None, ge=0, le=10000000)
    preferred_locations: list[Text] = Field(default_factory=list, max_length=20)


class Privacy(Input):
    share_candidate: bool
    share_evidence: bool
    share_team: bool


SECTIONS = {
    "roles": (1, Roles), "personal": (2, Personal), "skills": (3, Skills),
    "integration": (4, Integration), "collaboration": (5, Collaboration), "career": (6, Career),
}
OPTIONAL = {"integration","career"}
SELF_RATINGS = {"learning": 1, "practising": 2, "experienced": 4, "advanced": 5}


@lru_cache(maxsize=1)
def _timezone_catalog(ref: datetime) -> list[dict]:
    items = []
    for tz_name in sorted(available_timezones()):
        if tz_name.startswith(("Etc/", "SystemV/", "posix/", "right/")) and tz_name != "Etc/UTC":
            continue
        try:
            zi = ZoneInfo(tz_name)
            dt = ref.astimezone(zi)
            offset = dt.utcoffset()
            if offset is None:
                continue
            mins = int(offset.total_seconds() // 60)
            sign = "+" if mins >= 0 else "-"
            abs_m = abs(mins)
            utc_str = f"UTC{sign}{abs_m // 60:02d}:{abs_m % 60:02d}"
            abbr = dt.tzname() or ""
            friendly = tz_name.replace("_", " ").replace("/", " / ")
            label_text = f"{friendly} ({utc_str}{', ' + abbr if abbr and abbr != utc_str else ''})"
            items.append({"id": tz_name, "label": label_text, "offset_minutes": mins})
        except (ZoneInfoNotFoundError, ValueError):
            continue
    items.sort(key=lambda x: (x["offset_minutes"], x["id"]))
    return items


@router.get("/timezones")
def list_timezones():
    return _timezone_catalog(datetime.now().astimezone().replace(minute=0, second=0, microsecond=0))


def profile(conn, user_id: str) -> dict:
    row = conn.execute(
        """SELECT u.name,u.headline,p.* FROM profile_details p JOIN users u ON u.id=p.user_id
           WHERE p.user_id=?""", (user_id,),
    ).fetchone()
    integrations = conn.execute(
        "SELECT provider,summary_json,connected_at FROM external_accounts WHERE user_id=?", (user_id,),
    ).fetchall()
    activity = conn.execute(
        """SELECT kind,title,created_at FROM project_activity
           WHERE user_id=? ORDER BY created_at DESC LIMIT 50""", (user_id,),
    ).fetchall()
    return {
        "id": user_id, "name": row["name"], "headline": row["headline"], "roles": jloads(row["roles_json"], []),
        "step": row["step"], "onboarded": bool(row["completed_at"]), "details": jloads(row["details_json"]),
        "privacy": {key: bool(row[key]) for key in ("share_candidate","share_evidence","share_team")},
        "integrations": {item["provider"]: {**jloads(item["summary_json"]), "connected_at": item["connected_at"]} for item in integrations},
        "activity": [dict(item) for item in activity],
    }


@router.get("/me")
def get_profile(account: Verified):
    with db_session() as conn:
        return profile(conn, account["user_id"])


def save_section(conn, user_id: str, section: str, value: Input):
    position, _ = SECTIONS[section]
    row = conn.execute("SELECT * FROM profile_details WHERE user_id=?", (user_id,)).fetchone()
    if row["step"] < position:
        raise HTTPException(409, "Complete the previous onboarding steps first.")
    details = jloads(row["details_json"])
    data = value.model_dump(mode="json")
    if section == "roles":
        conn.execute("UPDATE profile_details SET roles_json=? WHERE user_id=?", (jdumps(list(dict.fromkeys(value.roles))), user_id))
    elif section == "personal":
        try:
            offset = datetime.now(ZoneInfo(value.timezone)).utcoffset().total_seconds() / 3600
        except (ValueError, ZoneInfoNotFoundError):
            raise HTTPException(422, [{"field": "timezone", "message": "Choose a time zone from the suggestions."}]) from None
        conn.execute("UPDATE users SET name=?,headline=?,bio=?,country=?,timezone_offset=?,experience_years=?,updated_at=? WHERE id=?",
                     (value.name,value.headline,value.bio,value.country,offset,value.experience_years,now(),user_id))
    elif section == "skills":
        unique = {skill.name.casefold(): skill for skill in value.skills}
        if len(unique) != len(value.skills):
            raise HTTPException(422, "List each skill once.")
        skills = [{"name": item.name, "track": item.track, "self_rating": SELF_RATINGS[item.proficiency]} for item in value.skills]
        conn.execute("UPDATE users SET skills_json=?,domain_interests_json=?,updated_at=? WHERE id=?",
                     (jdumps(skills),jdumps(list(dict.fromkeys(value.domains + value.interests))),now(),user_id))
    elif section == "collaboration":
        if value.working_hours[:5] == value.working_hours[6:]:
            raise HTTPException(422, "Choose different start and end times.")
        conn.execute("""UPDATE users SET availability_hours=?,active_window=?,communication_style=?,working_style=?,
                        leadership_preference=?,collaboration_preference=?,updated_at=? WHERE id=?""",
                     (value.hours,value.working_hours,value.communication,value.working_style,value.leadership,value.collaboration,now(),user_id))
        conn.execute("UPDATE matching_pool SET team_size=? WHERE user_id=?", (value.team_size,user_id))
    elif section == "career":
        conn.execute("UPDATE users SET employment_prefs_json=?,updated_at=? WHERE id=?", (jdumps(data),now(),user_id))
    details[section] = data
    conn.execute("UPDATE profile_details SET details_json=?,step=MAX(step,?) WHERE user_id=?",
                 (jdumps(details), position+1, user_id))


@router.put("/me/onboarding/roles")
def save_roles(value: Roles, account: Verified):
    return put("roles", value, account)


@router.put("/me/onboarding/personal")
def save_personal(value: Personal, account: Verified):
    return put("personal", value, account)


@router.put("/me/onboarding/skills")
def save_skills(value: Skills, account: Verified):
    return put("skills", value, account)


@router.put("/me/onboarding/integration")
def save_integration(value: Integration, account: Verified):
    return put("integration", value, account)


@router.put("/me/onboarding/collaboration")
def save_collaboration(value: Collaboration, account: Verified):
    return put("collaboration", value, account)


@router.put("/me/onboarding/career")
def save_career(value: Career, account: Verified):
    return put("career", value, account)


def put(section, value, account):
    with db_session() as conn:
        conn.execute("BEGIN IMMEDIATE")
        save_section(conn, account["user_id"], section, value)
        return profile(conn, account["user_id"])


@router.post("/me/onboarding/{section}/skip")
def skip(section: str, account: Verified):
    if section not in OPTIONAL:
        raise HTTPException(422, "This step is required.")
    user_id = account["user_id"]
    with db_session() as conn:
        conn.execute("BEGIN IMMEDIATE")
        saved = jloads(conn.execute("SELECT details_json FROM profile_details WHERE user_id=?", (user_id,)).fetchone()[0])
        if section not in saved:
            save_section(conn,user_id,section,SECTIONS[section][1]())
        return profile(conn,user_id)


@router.post("/me/onboarding/complete")
def complete(account: Verified):
    with db_session() as conn:
        result = conn.execute(
            """UPDATE profile_details SET completed_at=COALESCE(completed_at,?)
               WHERE user_id=? AND step=7""", (now(),account["user_id"]),
        )
        if not result.rowcount:
            raise HTTPException(409, "Finish the onboarding steps first.")
        return profile(conn, account["user_id"])


@router.put("/me/privacy")
def update_privacy(payload: Privacy, account: Verified):
    with db_session() as conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("UPDATE profile_details SET share_candidate=?,share_evidence=?,share_team=? WHERE user_id=?",
                     (payload.share_candidate,payload.share_evidence,payload.share_team,account["user_id"]))
        if not payload.share_candidate or not payload.share_evidence:
            conn.execute("UPDATE individual_offers SET status='withdrawn',responded_at=? WHERE status='pending' AND candidate_id=?",
                         (now(),account['user_id']))
        if not payload.share_team:
            conn.execute("""UPDATE team_recruitment_offers SET status='cancelled' WHERE status='awaiting_member_consent'
                            AND team_id IN (SELECT team_id FROM team_members WHERE user_id=?)""", (account["user_id"],))
        return profile(conn, account["user_id"])


@router.delete("/me/integrations/{provider}")
def disconnect(provider: Literal["github","google"], account: Verified):
    if not is_recent_auth(account):
        raise HTTPException(403, "Sign out and sign in again before disconnecting a provider.")
    with db_session() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if not conn.execute("SELECT password_hash FROM accounts WHERE user_id=?", (account["user_id"],)).fetchone()["password_hash"]:
            other = conn.execute("SELECT 1 FROM external_accounts WHERE user_id=? AND provider<>?", (account["user_id"],provider)).fetchone()
            if not other:
                raise HTTPException(409, "Set a password or connect another sign-in provider first.")
        removed = conn.execute("DELETE FROM external_accounts WHERE user_id=? AND provider=?", (account["user_id"],provider))
        if removed.rowcount:
            security_notice(conn, account["user_id"], "provider_disconnected", f"{provider.title()} was disconnected from your Cohertia account.")
        return profile(conn, account["user_id"])
