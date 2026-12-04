from datetime import date
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import Field, HttpUrl

from ..auth import Verified, new_id, now
from ..database import db_session, jdumps, jloads
from .users import Input, Text, Track

router = APIRouter(prefix="/api/hackathons", tags=["project challenges"])
Source = Literal["community","platform","organisation","external","ai_generated"]


class Challenge(Input):
    title: Text
    domain: Text
    problem_statement: str = Field(min_length=10,max_length=5000)
    source: Source
    external_url: HttpUrl | None = None
    deadline: date | None = None
    desired_skills: list[Text] = Field(default_factory=list,max_length=20)
    required_tracks: list[Track] = Field(default_factory=list,max_length=6)


def serialize(row):
    return {
        **{key:row[key] for key in ("id","title","domain","organizer","problem_statement","external_url","created_at","source")},
        "deadline": row["deadline"] or None, "desired_skills":jloads(row["desired_skills_json"],[]),
    }


@router.get("")
def list_challenges(account: Verified, source: Source | None = None, q: str = ""):
    term = q.strip().casefold()[:100]
    with db_session() as conn:
        rows = conn.execute(
            """SELECT h.*,p.source FROM hackathons h JOIN published_challenges p ON p.hackathon_id=h.id
               WHERE h.status='open' AND (? IS NULL OR p.source=?) ORDER BY h.created_at DESC LIMIT 200""", (source,source),
        )
        return [serialize(row) for row in rows if term in f"{row['title']} {row['domain']} {row['problem_statement']}".casefold()]


@router.post("",status_code=201)
def create(payload: Challenge, account: Verified):
    user_id = account["user_id"]
    if payload.source in {"platform","ai_generated"} and not account["reviewer"]:
        raise HTTPException(403,"Only platform reviewers can publish with this source.")
    if payload.source == "organisation" and account["organiser_status"] != "approved":
        raise HTTPException(403,"Organiser approval is required.")
    if payload.source == "external":
        raise HTTPException(422,"Submit the official link for source review from Discover challenges.")
    identifier = new_id()
    with db_session() as conn:
        publisher = conn.execute("SELECT name FROM users WHERE id=?", (user_id,)).fetchone()[0]
        if payload.source == "organisation":
            publisher = conn.execute("SELECT organisation FROM organiser_requests WHERE user_id=?", (user_id,)).fetchone()[0]
        conn.execute("""INSERT INTO hackathons(id,title,organizer,kind,domain,description,problem_statement,
                        required_tracks_json,desired_skills_json,prize_pool,deadline,is_external,external_url,created_at)
                        VALUES (?,?,?,?,?,'',?,?,?,'',?,?,?,?)""",
                     (identifier,payload.title,publisher,payload.source,payload.domain,payload.problem_statement,
                      jdumps(payload.required_tracks),jdumps(payload.desired_skills),payload.deadline.isoformat() if payload.deadline else "",
                      payload.source=="external",str(payload.external_url) if payload.external_url else None,now()))
        conn.execute("INSERT INTO published_challenges VALUES (?,?,?)", (identifier,user_id,payload.source))
        return serialize(conn.execute("""SELECT h.*,p.source FROM hackathons h JOIN published_challenges p
                                        ON p.hackathon_id=h.id WHERE h.id=?""", (identifier,)).fetchone())
