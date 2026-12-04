from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import Field, HttpUrl, model_validator

from ..auth import Recruiter, Reviewer, Verified, new_id, notify, now, require_member
from ..database import db_session, jdumps, jloads
from .matching import Decision
from .users import Input, Text

router = APIRouter(prefix="/api/recruitment",tags=["recruitment"])


class VerificationRequest(Input):
    organisation: Text
    website: HttpUrl
    justification: str = Field(min_length=10,max_length=2000)


class Moderation(Input):
    decision: Literal["approved","declined"]


class Opportunity(Input):
    title: Text
    type: Literal["full_time","internship","remote","international","research","freelance","team_contract"]
    target: Literal["individual","team","both"] = "individual"
    location: Text
    remote_policy: Literal["remote","hybrid","onsite"]
    international: bool = False
    salary_min: int | None = Field(default=None,ge=0,le=10000000)
    salary_max: int | None = Field(default=None,ge=0,le=10000000)
    currency: str = Field(default="USD",pattern=r"^[A-Z]{3}$")
    skills: list[Text] = Field(default_factory=list,max_length=30)
    domain: Text
    description: str = Field(min_length=10,max_length=5000)
    eligibility: str = Field(min_length=3,max_length=2000)
    application_url: HttpUrl

    @model_validator(mode="after")
    def validate_salary(self):
        if (self.salary_min is None) != (self.salary_max is None) or (self.salary_min is not None and self.salary_min > self.salary_max):
            raise ValueError("Provide a valid compensation range or leave both amounts blank.")
        return self


class Offer(Input):
    title: Text
    message: str = Field(min_length=10,max_length=3000)
    compensation: str = Field(default="",max_length=200)
    team_id: str
    opportunity_id: str | None = None
    engagement_type: Literal['project_contract','group_internship','whole_team_hire'] = 'project_contract'


@router.post("/verification",status_code=202)
def request_verification(payload: VerificationRequest, account: Verified):
    user_id = account["user_id"]
    with db_session() as conn:
        conn.execute("BEGIN IMMEDIATE")
        details = conn.execute("SELECT roles_json,completed_at FROM profile_details WHERE user_id=?", (user_id,)).fetchone()
        if not details["completed_at"] or not set(jloads(details["roles_json"],[])) & {"recruiter","organiser"}:
            raise HTTPException(403,"Complete onboarding with a recruiter or organiser role first.")
        if conn.execute("SELECT recruiter_status FROM accounts WHERE user_id=?", (user_id,)).fetchone()[0] == "approved":
            raise HTTPException(409,"This account is already approved.")
        conn.execute("""INSERT INTO recruiter_requests(user_id,organisation,website,justification,requested_at) VALUES (?,?,?,?,?)
                        ON CONFLICT(user_id) DO UPDATE SET organisation=excluded.organisation,website=excluded.website,
                        justification=excluded.justification,requested_at=excluded.requested_at,reviewed_at=NULL,reviewed_by=NULL""",
                     (user_id,payload.organisation,str(payload.website),payload.justification,now()))
        conn.execute("UPDATE accounts SET recruiter_status='pending' WHERE user_id=?", (user_id,))
    return {"state":"pending"}


@router.get("/verification/queue")
def queue(account: Reviewer):
    with db_session() as conn:
        return [dict(row) for row in conn.execute(
            """SELECT r.*,a.email FROM recruiter_requests r JOIN accounts a ON a.user_id=r.user_id
               WHERE a.recruiter_status='pending' AND a.user_id<>? ORDER BY r.requested_at""", (account["user_id"],),
        )]


@router.post("/verification/{user_id}")
def moderate(user_id: str,payload: Moderation,account: Reviewer):
    with db_session() as conn:
        conn.execute("BEGIN IMMEDIATE")
        updated = conn.execute("""UPDATE accounts SET recruiter_status=? WHERE user_id=? AND user_id<>?
                                  AND recruiter_status='pending'""", (payload.decision,user_id,account["user_id"]))
        if not updated.rowcount:
            raise HTTPException(404,"Pending verification request not found.")
        conn.execute("UPDATE recruiter_requests SET reviewed_at=?,reviewed_by=? WHERE user_id=?", (now(),account["user_id"],user_id))
        notify(conn,user_id,"recruitment",f"Your recruiter verification request was {payload.decision}.")
    return {"state":payload.decision}


def serialize(row):
    keys = ("id","title","org_name","opportunity_type","target_mode","location","remote_policy","currency",
            "domain","description","created_at","application_url","eligibility","source")
    return {**{key:row[key] for key in keys},"salary_min":row["salary_min"] if row["salary_min"]>=0 else None,
            "salary_max":row["salary_max"] if row["salary_max"]>=0 else None,"international":bool(row["international_eligible"]),
            "skills":jloads(row["required_skills_json"],[])}


@router.get("/opportunities")
def list_opportunities(account: Verified,q: str="",kind: str=""):
    user_id = account["user_id"]
    with db_session() as conn:
        profile = jloads(conn.execute("SELECT details_json FROM profile_details WHERE user_id=?", (user_id,)).fetchone()[0])
        opportunities = [serialize(row) for row in conn.execute(
            """SELECT o.*,p.application_url,p.eligibility,p.source FROM opportunities o
               JOIN published_opportunities p ON p.opportunity_id=o.id JOIN accounts a ON a.user_id=p.publisher_id
               WHERE o.status='open' AND a.recruiter_status='approved' AND (?='' OR o.opportunity_type=?)
               ORDER BY o.created_at DESC LIMIT 300""", (kind,kind),
        )]
    skills = {s["name"].casefold() for s in profile.get("skills",{}).get("skills",[])}
    preferences = profile.get("career",{}).get("looking_for",[])
    career = profile.get("career",{})
    preferred_roles = [role.casefold() for role in career.get("preferred_roles",[])]
    preferred_locations = [place.casefold() for place in career.get("preferred_locations",[])]
    compensation = career.get("min_salary_usd")
    results = []
    for opportunity in opportunities:
        text = " ".join(opportunity[key] for key in ("title","org_name","description","domain"))
        if q.strip().casefold() not in text.casefold():
            continue
        matched = [skill for skill in opportunity["skills"] if skill.casefold() in skills]
        reasons = []
        if opportunity["target_mode"] != "team":
            if matched:
                reasons.append("Matches your listed skills: " + ", ".join(matched))
            if opportunity["opportunity_type"] in preferences or ("remote" in preferences and opportunity["remote_policy"]=="remote") or ("international" in preferences and opportunity["international"]):
                reasons.append("Matches your career preferences")
            if any(role in opportunity["title"].casefold() for role in preferred_roles):
                reasons.append("Matches a preferred role")
            if any(place in opportunity["location"].casefold() for place in preferred_locations):
                reasons.append("Matches a preferred location")
            if compensation is not None and opportunity["currency"] == "USD" and opportunity["salary_max"] is not None and opportunity["salary_max"] >= compensation:
                reasons.append("Published compensation range reaches your minimum")
        results.append({**opportunity,"reasons":reasons})
    return sorted(results,key=lambda item: -len(item["reasons"]))


@router.post("/opportunities",status_code=201)
def publish(payload: Opportunity,account: Recruiter):
    identifier = new_id()
    with db_session() as conn:
        org = conn.execute("SELECT organisation FROM recruiter_requests WHERE user_id=?", (account["user_id"],)).fetchone()[0]
        conn.execute("""INSERT INTO opportunities(id,org_name,title,opportunity_type,target_mode,location,remote_policy,
                        international_eligible,salary_min,salary_max,currency,required_skills_json,preferred_skills_json,
                        domain,description,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,'[]',?,?,?)""",
                     (identifier,org,payload.title,payload.type,payload.target,payload.location,payload.remote_policy,
                      payload.international,payload.salary_min if payload.salary_min is not None else -1,
                      payload.salary_max if payload.salary_max is not None else -1,payload.currency,jdumps(payload.skills),
                      payload.domain,payload.description,now()))
        conn.execute("INSERT INTO published_opportunities VALUES (?,?,?,?,?)",
                     (identifier,account["user_id"],str(payload.application_url),payload.eligibility,"Verified employer listing"))
    return {"id":identifier}


@router.get("/my-opportunities")
def own_listings(account: Recruiter):
    with db_session() as conn:
        return [dict(row) for row in conn.execute(
            """SELECT o.id,o.title,o.status,o.created_at FROM opportunities o JOIN published_opportunities p
               ON p.opportunity_id=o.id WHERE p.publisher_id=? ORDER BY o.created_at DESC""", (account["user_id"],),
        )]


@router.post("/opportunities/{opportunity_id}/close")
def close_listing(opportunity_id: str, account: Recruiter):
    with db_session() as conn:
        result = conn.execute(
            """UPDATE opportunities SET status='closed' WHERE id=? AND EXISTS
               (SELECT 1 FROM published_opportunities p WHERE p.opportunity_id=opportunities.id AND p.publisher_id=?)""",
            (opportunity_id,account["user_id"]),
        )
        if not result.rowcount:
            raise HTTPException(404,"Listing not found.")
    return {"status":"closed"}


def shared_teams(conn):
    return conn.execute(
        """SELECT t.* FROM teams t WHERE t.status='active'
           AND EXISTS(SELECT 1 FROM team_members m WHERE m.team_id=t.id)
           AND NOT EXISTS(SELECT 1 FROM team_members m LEFT JOIN profile_details d ON d.user_id=m.user_id
                          WHERE m.team_id=t.id AND COALESCE(d.share_team,0)=0)
           AND EXISTS(SELECT 1 FROM project_submissions s WHERE s.team_id=t.id)""",
    )


@router.get("/discover")
def discover(account: Recruiter,q: str="",blind: bool=False):
    term = q.strip().casefold()[:120]
    with db_session() as conn:
        candidates = []
        for row in conn.execute("""SELECT u.id,u.name,u.headline,p.share_evidence FROM users u
                                   JOIN profile_details p ON p.user_id=u.id JOIN accounts a ON a.user_id=u.id
                                   WHERE p.share_candidate=1 AND p.completed_at IS NOT NULL AND a.verified_at IS NOT NULL"""):
            evidence = []
            if row["share_evidence"]:
                evidence = [dict(item) for item in conn.execute(
                    """SELECT skill_name,title,source,status,reference,limitations,reviewed_at FROM evidence_records
                       WHERE user_id=? AND status IN ('supported','assessment_verified','project_demonstrated')
                       AND NOT EXISTS (SELECT 1 FROM evidence_disputes d WHERE d.evidence_id=evidence_records.id AND d.resolved_at IS NULL)
                       ORDER BY reviewed_at DESC LIMIT 20""", (row["id"],),
                )]
            if blind:
                evidence = [{key:item[key] for key in ("skill_name","source","status","reviewed_at")} for item in evidence]
            name = None if blind else row["name"]
            headline = None if blind else row["headline"]
            searchable = " ".join([name or "",headline or ""]+[item["skill_name"] for item in evidence])
            if term in searchable.casefold() and evidence:
                candidates.append({"id":row["id"],"name":name,"headline":headline,"evidence":evidence})
        teams = []
        for team in shared_teams(conn):
            skills = [row[0] for row in conn.execute(
                """SELECT DISTINCT e.skill_name FROM evidence_records e JOIN team_members m ON m.user_id=e.user_id
                   JOIN profile_details d ON d.user_id=e.user_id WHERE m.team_id=? AND d.share_candidate=1 AND d.share_evidence=1
                   AND e.status='project_demonstrated' AND NOT EXISTS
                   (SELECT 1 FROM evidence_disputes ds WHERE ds.evidence_id=e.id AND ds.resolved_at IS NULL)
                   ORDER BY e.skill_name LIMIT 20""", (team["id"],),
            )]
            submissions = [dict(item) for item in conn.execute(
                "SELECT title,repo_url,submitted_at FROM project_submissions WHERE team_id=? ORDER BY submitted_at DESC LIMIT 10", (team["id"],),
            )]
            name = None if blind else team["name"]
            title = None if blind else team["project_title"]
            searchable = " ".join([name or "", title or "", *skills, *(item["title"] for item in submissions if not blind)])
            if term in searchable.casefold():
                teams.append({"id":team["id"],"name":name,"title":title,"skills":skills,"projects":submissions if not blind else []})
    return {"candidates":candidates,"teams":teams}


@router.get("/offers")
def offers(account: Verified):
    user_id = account["user_id"]
    with db_session() as conn:
        return [dict(row) for row in conn.execute(
            """SELECT o.id,o.team_id,o.org_name,o.title,o.message,o.compensation,o.status,o.created_at,d.decision
               FROM team_recruitment_offers o JOIN organisation_team_offers p ON p.id=o.id
               LEFT JOIN team_offer_decisions d ON d.offer_id=o.id AND d.user_id=?
               WHERE p.publisher_id=? OR (d.user_id IS NOT NULL AND EXISTS
                 (SELECT 1 FROM team_members m WHERE m.team_id=o.team_id AND m.user_id=d.user_id))
               ORDER BY o.created_at DESC""", (user_id,user_id),
        )]


@router.post("/offers",status_code=201)
def offer(payload: Offer,account: Recruiter):
    identifier = new_id()
    with db_session() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if not any(team["id"]==payload.team_id for team in shared_teams(conn)):
            raise HTTPException(404,"This team is unavailable for recruiting.")
        if payload.opportunity_id and not conn.execute("""SELECT 1 FROM opportunities o JOIN published_opportunities p ON p.opportunity_id=o.id
            WHERE o.id=? AND p.publisher_id=? AND o.status='open' AND o.target_mode IN ('team','both')""",
            (payload.opportunity_id,account['user_id'])).fetchone():
            raise HTTPException(404,'Open team listing not found.')
        org = conn.execute("SELECT organisation FROM recruiter_requests WHERE user_id=?", (account["user_id"],)).fetchone()[0]
        conn.execute("""INSERT INTO team_recruitment_offers(id,org_name,title,engagement_type,team_id,compensation,message,opportunity_id,
                        status,member_consents_json,created_at) VALUES (?,?,?,?,?,?,?,?,'awaiting_member_consent','{}',?)""",
                     (identifier,org,payload.title,payload.engagement_type,payload.team_id,payload.compensation,payload.message,payload.opportunity_id,now()))
        conn.execute("INSERT INTO organisation_team_offers VALUES (?,?)", (identifier,account["user_id"]))
        for member in conn.execute("SELECT user_id FROM team_members WHERE team_id=?", (payload.team_id,)):
            conn.execute("INSERT INTO team_offer_decisions(offer_id,user_id) VALUES (?,?)", (identifier,member[0]))
            notify(conn,member[0],"offer","Your team received a recruitment offer.")
    return {"id":identifier}


@router.post("/offers/{offer_id}/decision")
def decide(offer_id: str,payload: Decision,account: Verified):
    user_id = account["user_id"]
    with db_session() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("""SELECT o.* FROM team_recruitment_offers o JOIN team_offer_decisions d ON d.offer_id=o.id
                              WHERE o.id=? AND d.user_id=?""", (offer_id,user_id)).fetchone()
        if not row:
            raise HTTPException(404,"Offer not found.")
        require_member(conn,row["team_id"],user_id)
        if row["status"] != "awaiting_member_consent":
            return {"status":row["status"]}
        conn.execute("UPDATE team_offer_decisions SET decision=? WHERE offer_id=? AND user_id=?",
                     (payload.decision,offer_id,user_id))
        current_members = {item[0] for item in conn.execute("SELECT user_id FROM team_members WHERE team_id=?", (row["team_id"],))}
        decisions = {item[0]:item[1] for item in conn.execute("SELECT user_id,decision FROM team_offer_decisions WHERE offer_id=?", (offer_id,))}
        if current_members != decisions.keys():
            status = "cancelled"
        elif payload.decision == "declined":
            status = "declined"
        else:
            status = "accepted" if all(v=="accepted" for v in decisions.values()) else row["status"]
        conn.execute("UPDATE team_recruitment_offers SET status=? WHERE id=?", (status,offer_id))
    return {"status":status}
