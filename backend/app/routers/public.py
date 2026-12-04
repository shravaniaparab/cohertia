from datetime import UTC, datetime
import os

from fastapi import APIRouter, Query

from ..database import db_session
from ..services.challenges import LISTINGS, serialize_challenge

router = APIRouter(prefix="/api/public", tags=["public discovery"])


@router.get("/information")
def information():
    return {"operator": os.getenv("COHERTIA_OPERATOR_NAME", "").strip() or None,
            "support_email": os.getenv("COHERTIA_SUPPORT_EMAIL", "").strip() or None}


@router.get("/challenges")
def challenges(q: str = Query("", max_length=150), archived: bool = False,
               limit: int = Query(15, ge=1, le=50)):
    now = datetime.now(UTC)
    term = q.strip().casefold()
    with db_session() as conn:
        rows = conn.execute(LISTINGS + """
            AND p.source='external' AND m.category='external_hackathon' AND m.last_verified_at IS NOT NULL
            ORDER BY m.last_verified_at DESC,h.id""")
        result = []
        for row in rows:
            match = " ".join((row["title"], row["domain"], row["source_platform"], row["organizer"]))
            if term not in match.casefold():
                continue
            item = serialize_challenge(row, now, set(), {})
            if (item["status"] == "archived") != archived:
                continue
            item.pop("saved")
            item.pop("reasons")
            result.append(item)
            if len(result) == limit:
                break
    return result
