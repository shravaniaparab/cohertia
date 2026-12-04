from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import EmailStr, Field, HttpUrl

from ..auth import Organiser, Reviewer, Verified, notify, now
from ..database import db_session, jdumps, jloads
from ..services.workspaces import workspace_state
from .users import Input, Text

router = APIRouter(prefix="/api/workspaces", tags=["role workspaces"])
ProfessionalRole = Literal["recruiter", "organiser"]


class Workspace(Input):
    workspace: Literal["builder", "recruiter", "organiser", "reviewer"]


class Affiliation(Input):
    organisation: Text
    name: Text
    designation: Text
    official_email: EmailStr
    website: HttpUrl
    evidence: str = Field(min_length=10, max_length=2000)


class RecruiterApplication(Affiliation):
    affiliation: str = Field(min_length=3, max_length=300)
    hiring_preferences: list[Text] = Field(default_factory=list, max_length=15)


class OrganiserApplication(Affiliation):
    description: str = Field(min_length=10, max_length=2000)
    experience: str = Field(default="", max_length=2000)


class Decision(Input):
    decision: Literal["approved", "declined"]
    notes: str = Field(min_length=10, max_length=2000)


@router.put("/active")
def switch_workspace(value: Workspace, account: Verified):
    user_id = account["user_id"]
    with db_session() as conn:
        conn.execute("BEGIN IMMEDIATE")
        current = conn.execute("SELECT * FROM accounts WHERE user_id=?", (user_id,)).fetchone()
        details = conn.execute("SELECT * FROM profile_details WHERE user_id=?", (user_id,)).fetchone()
        if value.workspace not in workspace_state(current, details)["available_workspaces"]:
            raise HTTPException(403, "Finish setup and obtain any required approval before switching.")
        conn.execute("UPDATE profile_details SET active_workspace=? WHERE user_id=?", (value.workspace, user_id))
    return {"active_workspace": value.workspace}


def prepare_application(conn, user_id: str, role: ProfessionalRole, value: Affiliation):
    conn.execute("BEGIN IMMEDIATE")
    statuses = conn.execute("SELECT recruiter_status,organiser_status FROM accounts WHERE user_id=?", (user_id,)).fetchone()
    if statuses[f"{role}_status"] in {"pending", "approved"}:
        raise HTTPException(409, "This role already has a pending or approved affiliation.")
    row = conn.execute("SELECT * FROM profile_details WHERE user_id=?", (user_id,)).fetchone()
    details = jloads(row["details_json"])
    details[f"{role}_application"] = value.model_dump(mode="json")
    roles = list(dict.fromkeys([*jloads(row["roles_json"], []), role]))
    category, workspace = row["account_category"], row["active_workspace"]
    if not row["completed_at"] and all(status == "none" for status in statuses):
        category = workspace = role
        conn.execute("UPDATE users SET name=?,updated_at=? WHERE id=?", (value.name, now(), user_id))
    conn.execute("""UPDATE profile_details SET roles_json=?,details_json=?,account_category=?,active_workspace=?
                    WHERE user_id=?""", (jdumps(roles), jdumps(details), category, workspace, user_id))


@router.post("/recruiter/application", status_code=202)
def apply_recruiter(value: RecruiterApplication, account: Verified):
    user_id = account["user_id"]
    justification = f"{value.name} · {value.designation} · {value.official_email}\n{value.affiliation}\n{value.evidence}"
    with db_session() as conn:
        prepare_application(conn, user_id, "recruiter", value)
        conn.execute("""INSERT INTO recruiter_requests(user_id,organisation,website,justification,requested_at)
                        VALUES (?,?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET organisation=excluded.organisation,
                        website=excluded.website,justification=excluded.justification,requested_at=excluded.requested_at,
                        reviewed_at=NULL,reviewed_by=NULL""",
                     (user_id, value.organisation, str(value.website), justification, now()))
        conn.execute("UPDATE accounts SET recruiter_status='pending' WHERE user_id=?", (user_id,))
    return {"state": "pending"}


@router.post("/organiser/application", status_code=202)
def apply_organiser(value: OrganiserApplication, account: Verified):
    user_id = account["user_id"]
    with db_session() as conn:
        prepare_application(conn, user_id, "organiser", value)
        conn.execute("""INSERT INTO organiser_requests(user_id,organisation,website,official_email,representative_name,
                        representative_role,description,previous_experience,verification_evidence,requested_at)
                        VALUES (?,?,?,?,?,?,?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET
                        organisation=excluded.organisation,website=excluded.website,official_email=excluded.official_email,
                        representative_name=excluded.representative_name,representative_role=excluded.representative_role,
                        description=excluded.description,previous_experience=excluded.previous_experience,
                        verification_evidence=excluded.verification_evidence,requested_at=excluded.requested_at,
                        reviewed_at=NULL,reviewed_by=NULL,review_notes=NULL""",
                     (user_id, value.organisation, str(value.website), value.official_email, value.name, value.designation,
                      value.description, value.experience, value.evidence, now()))
        conn.execute("UPDATE accounts SET organiser_status='pending' WHERE user_id=?", (user_id,))
    return {"state": "pending"}


@router.get("/organiser/verification")
def organiser_queue(account: Reviewer):
    with db_session() as conn:
        return [dict(row) for row in conn.execute("""SELECT r.* FROM organiser_requests r JOIN accounts a USING(user_id)
                     WHERE a.organiser_status='pending' AND r.user_id<>? ORDER BY r.requested_at""", (account["user_id"],))]


@router.post("/organiser/verification/{user_id}")
def assess_organiser(user_id: str, value: Decision, account: Reviewer):
    with db_session() as conn:
        conn.execute("BEGIN IMMEDIATE")
        result = conn.execute("""UPDATE accounts SET organiser_status=? WHERE user_id=? AND user_id<>?
                    AND organiser_status='pending' AND EXISTS(SELECT 1 FROM organiser_requests r WHERE r.user_id=accounts.user_id)""",
                              (value.decision, user_id, account["user_id"]))
        if not result.rowcount:
            raise HTTPException(404, "Pending organiser request not found.")
        conn.execute("UPDATE organiser_requests SET reviewed_at=?,reviewed_by=?,review_notes=? WHERE user_id=?",
                     (now(), account["user_id"], value.notes, user_id))
        notify(conn, user_id, "organiser", f"Your organiser verification request was {value.decision}.")
    return {"state": value.decision}


@router.get("/organiser/overview")
def organiser_overview(account: Organiser):
    with db_session() as conn:
        affiliation = conn.execute("SELECT organisation,website FROM organiser_requests WHERE user_id=?", (account["user_id"],)).fetchone()
        events = conn.execute("""SELECT h.id,h.title,h.status,h.deadline FROM published_challenges p JOIN hackathons h ON h.id=p.hackathon_id
                                  WHERE p.publisher_id=? AND p.source='organisation' ORDER BY h.created_at DESC""", (account["user_id"],))
        return {"affiliation": dict(affiliation) if affiliation else None, "events": [dict(event) for event in events]}
