from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import Field, HttpUrl, model_validator

from ..auth import Reviewer, Verified, new_id, notify, now
from ..database import db_session
from .users import Input, Text

router = APIRouter(prefix="/api/verification",tags=["skill evidence"])


class Evidence(Input):
    skill_name: Text
    title: Text
    source: Literal["artifact","assessment","project","peer_review","github"]
    reference: HttpUrl | None = None
    record_id: str | None = Field(default=None,max_length=80)
    limitations: str = Field(min_length=3,max_length=1200)

    @model_validator(mode="after")
    def validate_source(self):
        if not self.reference and not self.record_id:
            raise ValueError("Provide an evidence link or choose a Cohertia record.")
        if self.record_id and self.source not in {"project","peer_review"}:
            raise ValueError("Choose a record type that matches the evidence source.")
        return self


class Review(Input):
    outcome: Literal["supported","assessment_verified","project_demonstrated","withdrawn"]
    notes: str = Field(min_length=10,max_length=2000)


class Dispute(Input):
    reason: str = Field(min_length=5,max_length=2000)


class Resolution(Input):
    resolution: str = Field(min_length=10,max_length=2000)
    withdraw: bool = False


@router.get("/evidence")
def list_evidence(account: Verified):
    with db_session() as conn:
        items = [dict(row) for row in conn.execute(
            """SELECT e.*,p.record_date,p.summary AS record_summary FROM evidence_records e
               LEFT JOIN evidence_provenance p ON p.evidence_id=e.id WHERE e.user_id=? ORDER BY e.created_at DESC""", (account["user_id"],),
        )]
        disputes = [dict(row) for row in conn.execute(
            "SELECT * FROM evidence_disputes WHERE user_id=? ORDER BY created_at DESC", (account["user_id"],),
        )]
    return {"items":items,"disputes":disputes}


@router.get("/sources")
def sources(account: Verified):
    user_id = account["user_id"]
    with db_session() as conn:
        projects = conn.execute(
            """SELECT s.id,s.title,s.submitted_at AS created_at FROM project_submissions s
               JOIN submission_participants p ON p.submission_id=s.id WHERE p.user_id=?
               ORDER BY s.submitted_at DESC LIMIT 50""", (user_id,),
        )
        reviews = conn.execute(
            """SELECT id,'Peer review' AS title,created_at FROM peer_evaluations
               WHERE evaluatee_id=? ORDER BY created_at DESC LIMIT 50""", (user_id,),
        )
        return {"project": [dict(row) for row in projects], "peer_review": [dict(row) for row in reviews]}


@router.post("/evidence",status_code=201)
def submit(payload: Evidence, account: Verified):
    identifier = new_id()
    user_id = account["user_id"]
    with db_session() as conn:
        conn.execute("BEGIN IMMEDIATE")
        provenance = None
        reference = str(payload.reference) if payload.reference else None
        if payload.record_id and payload.source == "project":
            project = conn.execute(
                """SELECT s.* FROM project_submissions s JOIN submission_participants p ON p.submission_id=s.id
                   WHERE s.id=? AND p.user_id=?""", (payload.record_id,user_id),
            ).fetchone()
            if not project:
                raise HTTPException(404,"Project record not found.")
            provenance = (payload.record_id, project["submitted_at"], f"Recorded participant in the team submission: {project['title']}.")
            reference = reference or project["repo_url"]
        elif payload.record_id and payload.source == "peer_review":
            review = conn.execute("SELECT * FROM peer_evaluations WHERE id=? AND evaluatee_id=?",
                                  (payload.record_id,user_id)).fetchone()
            if not review:
                raise HTTPException(404,"Peer review not found.")
            provenance = (payload.record_id, review["created_at"], review["feedback"])
        conn.execute("""INSERT INTO evidence_records(id,user_id,skill_name,source,title,reference,limitations,status,created_at)
                        VALUES (?,?,?,?,?,?,?,'submitted',?)""",
                     (identifier,user_id,payload.skill_name,payload.source,payload.title,reference,payload.limitations,now()))
        if provenance:
            conn.execute("INSERT INTO evidence_provenance VALUES (?,?,?,?)", (identifier,*provenance))
    return {"id":identifier}


@router.delete("/evidence/{evidence_id}")
def withdraw(evidence_id: str, account: Verified):
    with db_session() as conn:
        result = conn.execute("UPDATE evidence_records SET status='withdrawn' WHERE id=? AND user_id=?",
                              (evidence_id,account["user_id"]))
        if not result.rowcount:
            raise HTTPException(404,"Evidence not found.")
    return {"status":"withdrawn"}


@router.get("/review")
def review_queue(account: Reviewer):
    with db_session() as conn:
        evidence = [dict(item) for item in conn.execute(
            """SELECT e.id,e.skill_name,e.source,e.title,e.reference,e.limitations,e.created_at,
                      p.record_date,p.summary AS record_summary FROM evidence_records e
               LEFT JOIN evidence_provenance p ON p.evidence_id=e.id
               WHERE e.status='submitted' AND e.user_id<>? ORDER BY e.created_at LIMIT 100""", (account["user_id"],),
        )]
        disputes = [dict(item) for item in conn.execute(
            """SELECT d.id,d.reason,d.created_at,e.title,e.source,e.status,e.reference,e.review_notes,
                      p.record_date,p.summary AS record_summary FROM evidence_disputes d
               JOIN evidence_records e ON e.id=d.evidence_id LEFT JOIN evidence_provenance p ON p.evidence_id=e.id WHERE d.resolved_at IS NULL AND d.user_id<>?
               ORDER BY d.created_at LIMIT 100""", (account["user_id"],),
        )]
    return {"evidence":evidence,"disputes":disputes}


@router.post("/evidence/{evidence_id}/review")
def review(evidence_id: str, payload: Review, account: Reviewer):
    with db_session() as conn:
        conn.execute("BEGIN IMMEDIATE")
        item = conn.execute("SELECT * FROM evidence_records WHERE id=? AND user_id<>?", (evidence_id,account["user_id"])).fetchone()
        if not item or item["status"] != "submitted":
            raise HTTPException(404,"Pending evidence not found.")
        required_source = {"assessment_verified":"assessment","project_demonstrated":"project"}.get(payload.outcome)
        if required_source and item["source"] != required_source:
            raise HTTPException(422,"The review outcome must match the evidence source.")
        conn.execute("""UPDATE evidence_records SET status=?,reviewed_by=?,reviewed_at=?,review_notes=? WHERE id=?""",
                     (payload.outcome,account["user_id"],now(),payload.notes,evidence_id))
        notify(conn,item["user_id"],"evidence","Your skill evidence has been reviewed.")
    return {"status":payload.outcome}


@router.post("/evidence/{evidence_id}/disputes",status_code=201)
def dispute(evidence_id: str, payload: Dispute, account: Verified):
    identifier = new_id()
    user_id = account["user_id"]
    with db_session() as conn:
        conn.execute("BEGIN IMMEDIATE")
        item = conn.execute("SELECT reviewed_at FROM evidence_records WHERE id=? AND user_id=?", (evidence_id,user_id)).fetchone()
        if not item or not item["reviewed_at"]:
            raise HTTPException(404,"Reviewed evidence not found.")
        if conn.execute("SELECT 1 FROM evidence_disputes WHERE evidence_id=? AND resolved_at IS NULL", (evidence_id,)).fetchone():
            raise HTTPException(409,"This evidence already has an open dispute.")
        conn.execute("INSERT INTO evidence_disputes(id,evidence_id,user_id,reason,created_at) VALUES (?,?,?,?,?)",
                     (identifier,evidence_id,user_id,payload.reason,now()))
    return {"id":identifier}


@router.post("/disputes/{dispute_id}/resolve")
def resolve(dispute_id: str, payload: Resolution, account: Reviewer):
    with db_session() as conn:
        conn.execute("BEGIN IMMEDIATE")
        dispute = conn.execute("""SELECT d.*,e.reviewed_by FROM evidence_disputes d JOIN evidence_records e ON e.id=d.evidence_id
                                  WHERE d.id=? AND d.resolved_at IS NULL AND d.user_id<>?""",
                               (dispute_id,account["user_id"])).fetchone()
        if not dispute:
            raise HTTPException(404,"Open dispute not found.")
        if dispute["reviewed_by"] == account["user_id"]:
            raise HTTPException(403,"A different reviewer must resolve this dispute.")
        conn.execute("UPDATE evidence_disputes SET resolved_at=?,resolution=?,reviewer_id=? WHERE id=?",
                     (now(),payload.resolution,account["user_id"],dispute_id))
        if payload.withdraw:
            conn.execute("UPDATE evidence_records SET status='withdrawn' WHERE id=?", (dispute["evidence_id"],))
        notify(conn,dispute["user_id"],"evidence","Your evidence dispute has been resolved.")
    return {"status":"resolved"}
