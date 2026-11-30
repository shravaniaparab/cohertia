from __future__ import annotations

from fastapi import APIRouter, HTTPException

from ..database import db_session, jloads
from ..models import DisputeCreate, DisputeResolve, RepoVerificationRequest
from ..services.verification import analyze_and_verify_contribution, create_dispute, resolve_dispute

router = APIRouter(prefix="/api/verification", tags=["verification"])


@router.get("/evidence")
def list_evidence(user_id: str | None = None, status: str | None = None):
    with db_session() as conn:
        query = """
            SELECT se.*, u.name as user_name
            FROM skill_evidence se
            JOIN users u ON u.id = se.user_id
            WHERE 1=1
        """
        params: list[str] = []
        if user_id:
            query += " AND se.user_id = ?"
            params.append(user_id)
        if status:
            query += " AND se.status = ?"
            params.append(status)
        query += " ORDER BY se.created_at DESC"
        rows = conn.execute(query, params).fetchall()
        return [
            {
                "id": r["id"],
                "user_id": r["user_id"],
                "user_name": r["user_name"],
                "skill_name": r["skill_name"],
                "source_type": r["source_type"],
                "title": r["title"],
                "description": r["description"],
                "artifact_url": r["artifact_url"],
                "is_non_coding": bool(r["is_non_coding"]),
                "metrics": jloads(r["metrics_json"], {}),
                "quality_score": r["quality_score"],
                "confidence": r["confidence"],
                "anomaly_flags": jloads(r["anomaly_flags_json"], []),
                "status": r["status"],
                "created_at": r["created_at"],
            }
            for r in rows
        ]


@router.post("/analyze")
def run_verification(payload: RepoVerificationRequest):
    with db_session() as conn:
        try:
            return analyze_and_verify_contribution(conn, payload)
        except ValueError as e:
            raise HTTPException(status_code=404, detail=str(e))


@router.get("/disputes")
def list_disputes():
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT d.*, u.name as user_name, se.skill_name, se.title as evidence_title,
                   se.quality_score, se.confidence, se.anomaly_flags_json, se.status as evidence_status
            FROM assessment_disputes d
            JOIN users u ON u.id = d.user_id
            JOIN skill_evidence se ON se.id = d.evidence_id
            ORDER BY d.created_at DESC
            """
        ).fetchall()
        return [
            {
                "id": r["id"],
                "evidence_id": r["evidence_id"],
                "user_id": r["user_id"],
                "user_name": r["user_name"],
                "skill_name": r["skill_name"],
                "evidence_title": r["evidence_title"],
                "quality_score": r["quality_score"],
                "confidence": r["confidence"],
                "anomaly_flags": jloads(r["anomaly_flags_json"], []),
                "evidence_status": r["evidence_status"],
                "reason": r["reason"],
                "supporting_context": r["supporting_context"],
                "status": r["status"],
                "reviewer_notes": r["reviewer_notes"],
                "resolution": r["resolution"],
                "created_at": r["created_at"],
                "resolved_at": r["resolved_at"],
            }
            for r in rows
        ]


@router.post("/disputes", status_code=201)
def open_dispute(payload: DisputeCreate):
    with db_session() as conn:
        try:
            return create_dispute(conn, payload)
        except ValueError as e:
            raise HTTPException(status_code=404, detail=str(e))


@router.post("/disputes/{dispute_id}/resolve")
def resolve_dispute_endpoint(dispute_id: str, payload: DisputeResolve):
    with db_session() as conn:
        try:
            return resolve_dispute(conn, dispute_id, payload)
        except ValueError as e:
            raise HTTPException(status_code=404, detail=str(e))
