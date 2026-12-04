from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from ..auth import Verified, new_id, notify, now, rate_limit, require_member, timestamp
from ..database import db_session, jdumps, jloads
from ..models import TeamFormationRequest
from ..services.team_formation import STANDARD_TRACKS, form_optimal_teams

router = APIRouter(prefix="/api/matching", tags=["team matching"])


class Decision(BaseModel):
    decision: Literal["accepted", "declined"]


def clear_expired(conn):
    conn.execute("UPDATE team_proposals SET status='expired' WHERE status='pending' AND expires_at<=?", (timestamp(),))


def open_proposal(conn, user_id):
    return conn.execute(
        """SELECT p.id FROM team_proposals p JOIN proposal_members m ON m.proposal_id=p.id
           WHERE m.user_id=? AND p.status='pending' AND p.expires_at>?""", (user_id,timestamp()),
    ).fetchone()


def current_team(conn, user_id):
    return conn.execute("""SELECT t.* FROM teams t JOIN team_members m ON m.team_id=t.id
                           WHERE m.user_id=? AND t.status='active'""", (user_id,)).fetchone()


def cancel_proposals(conn, user_id):
    conn.execute("""UPDATE team_proposals SET status='cancelled' WHERE status='pending'
                    AND id IN (SELECT proposal_id FROM proposal_members WHERE user_id=?)""", (user_id,))


@router.get("")
def status(account: Verified):
    user_id = account["user_id"]
    with db_session() as conn:
        pool = conn.execute("SELECT * FROM matching_pool WHERE user_id=?", (user_id,)).fetchone()
        proposals = conn.execute(
            """SELECT p.*,m.decision FROM team_proposals p JOIN proposal_members m ON m.proposal_id=p.id
               WHERE m.user_id=? ORDER BY p.created_at DESC LIMIT 30""", (user_id,),
        ).fetchall()
        team = current_team(conn,user_id)
        items = []
        for proposal in proposals:
            state = "expired" if proposal["status"] == "pending" and proposal["expires_at"] <= timestamp() else proposal["status"]
            members = []
            rationale = []
            if state == "pending":
                members = [dict(row) for row in conn.execute(
                    """SELECT u.name,u.headline,m.role,m.decision FROM proposal_members m
                       JOIN users u ON u.id=m.user_id WHERE m.proposal_id=? ORDER BY u.name""", (proposal["id"],),
                )]
                rationale = jloads(proposal["rationale_json"], [])
            items.append({"id":proposal["id"], "status":state, "decision":proposal["decision"],
                          "team_id":proposal["team_id"], "members":members, "rationale":rationale,
                          "created_at":proposal["created_at"],"expires_at":proposal["expires_at"]})
    return {"in_pool": bool(pool), "team_size": pool["team_size"] if pool else None,
            "team_id": team["id"] if team else None, "proposals":items}


@router.post("/pool")
def join(account: Verified):
    user_id = account["user_id"]
    with db_session() as conn:
        conn.execute("BEGIN IMMEDIATE")
        details = conn.execute("SELECT * FROM profile_details WHERE user_id=?", (user_id,)).fetchone()
        if not details["completed_at"] or current_team(conn,user_id):
            raise HTTPException(409, "Complete your profile and leave any active team before joining the pool.")
        size = jloads(details["details_json"])["collaboration"]["team_size"]
        conn.execute("INSERT INTO matching_pool VALUES (?,?,?) ON CONFLICT(user_id) DO UPDATE SET team_size=excluded.team_size",
                     (user_id,size,now()))
    return status(account)


@router.delete("/pool")
def leave_pool(account: Verified):
    with db_session() as conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("DELETE FROM matching_pool WHERE user_id=?", (account["user_id"],))
        cancel_proposals(conn,account["user_id"])
    return status(account)


def compatible_candidates(conn, size: int, anchor: str, commitment: str):
    rows = conn.execute(
        """SELECT p.user_id,d.details_json FROM matching_pool p JOIN accounts a ON a.user_id=p.user_id
           JOIN profile_details d ON d.user_id=p.user_id
           WHERE p.user_id<>? AND p.team_size=? AND a.verified_at IS NOT NULL AND d.completed_at IS NOT NULL
           AND NOT EXISTS (SELECT 1 FROM team_members m JOIN teams t ON t.id=m.team_id
                           WHERE m.user_id=p.user_id AND t.status='active')
           AND NOT EXISTS (SELECT 1 FROM proposal_members m JOIN team_proposals t ON t.id=m.proposal_id
                           WHERE m.user_id=p.user_id AND t.status='pending')
           AND NOT EXISTS (SELECT 1 FROM proposal_members m JOIN team_proposals t ON t.id=m.proposal_id
                           WHERE m.user_id=p.user_id AND t.creator_id=? AND m.decision='declined' AND t.expires_at>?)
           ORDER BY p.joined_at LIMIT 300""", (anchor,size,anchor,timestamp()),
    )
    result = []
    for row in rows:
        preference = jloads(row["details_json"])["collaboration"]["commitment"]
        if preference == commitment or "flexible" in (preference,commitment):
            result.append(row["user_id"])
    return result


@router.post("/search")
def search(request: Request, account: Verified, replacement_team_id: str | None = None):
    user_id = account["user_id"]
    rate_limit(request,"team-search",30,user_id)
    with db_session() as conn:
        conn.execute("BEGIN IMMEDIATE")
        clear_expired(conn)
        if open_proposal(conn,user_id):
            raise HTTPException(409, "Respond to your current proposal before searching again.")
        personal = jloads(conn.execute("SELECT details_json FROM profile_details WHERE user_id=?", (user_id,)).fetchone()[0])
        if replacement_team_id:
            require_member(conn,replacement_team_id,user_id)
            roster = [r[0] for r in conn.execute("SELECT user_id FROM team_members WHERE team_id=?", (replacement_team_id,))]
            size = min(6,len(roster)+1)
            if len(roster) >= 6 or any(open_proposal(conn,member) for member in roster):
                raise HTTPException(409, "This team has a full roster or a pending proposal.")
        else:
            roster = [user_id]
            pool = conn.execute("SELECT team_size FROM matching_pool WHERE user_id=?", (user_id,)).fetchone()
            if not pool:
                raise HTTPException(409, "Join the matching pool first.")
            size = pool["team_size"]
        commitment = personal["collaboration"]["commitment"]
        candidates = compatible_candidates(conn,size,user_id,commitment)
        if len(candidates) < size-len(roster):
            return {"state":"waiting","message":"There aren’t enough available people with compatible team-size and commitment preferences yet."}
        proposal_id = new_id()
        if replacement_team_id:
            # Compare candidates with the current roster. The invitation requires the full roster’s consent.
            from ..services.team_formation import _load_users_for_formation, _score_candidate_team
            people = {row["id"]: row for row in _load_users_for_formation(conn, roster+candidates)}
            req = TeamFormationRequest(team_size=size, required_tracks=STANDARD_TRACKS, weight_verified_proficiency=0)
            recommendation = max(
                (_score_candidate_team([people[member] for member in roster]+[people[candidate]], req,{})
                 for candidate in candidates), key=lambda item: item["overall_score"],
            )
        else:
            preferences = personal.get("skills", {})
            recommendation = form_optimal_teams(conn, TeamFormationRequest(
                team_size=size, anchor_user_id=user_id, candidate_pool_ids=roster+candidates,
                num_recommendations=1, required_tracks=STANDARD_TRACKS, desired_skills=preferences.get("learning", []),
                domain_focus=next(iter(preferences.get("domains", [])), ""),
                weight_verified_proficiency=0,
            ))["recommendations"][0]
        people = [jloads(conn.execute("SELECT details_json FROM profile_details WHERE user_id=?",
                                     (member["user_id"],)).fetchone()[0]) for member in recommendation["members"]]
        interests = [{name.casefold() for name in person.get("skills",{}).get("interests",[])
                      + person.get("skills",{}).get("domains",[])} for person in people]
        shared = sorted(set.intersection(*interests))
        coverage = [track.replace("_"," ") for track, detail in recommendation["track_coverage"].items() if detail["coverage"] > 0]
        rationale = ["Team size and project commitment match the participants’ preferences."]
        if coverage:
            rationale.append("Self-reported skills cover " + ", ".join(coverage) + ".")
        if shared:
            rationale.append("Shared project interests: " + ", ".join(shared) + ".")
        communication = {person["collaboration"]["communication"] for person in people}
        if len(communication) == 1:
            rationale.append("Everyone listed the same communication preference.")
        rationale.append(f"Estimated whole-team working-hours overlap is {recommendation['utc_overlap_hours']} hours per day.")
        conn.execute("""INSERT INTO team_proposals
                        (id, creator_id, existing_team_id, team_id, rationale_json, status, created_at, expires_at)
                        VALUES (?,?,?,NULL,?,'pending',?,?)""",
                     (proposal_id,user_id,replacement_team_id,jdumps(rationale),now(),timestamp()+7*86400))
        for member in recommendation["members"]:
            candidate = member["user_id"]
            conn.execute("INSERT INTO proposal_members VALUES (?,?,?,?)",
                         (proposal_id,candidate,member["suggested_role"],"accepted" if candidate==user_id else "pending"))
            if candidate != user_id:
                notify(conn,candidate,"proposal","You have a team proposal to review.")
    return {"state":"proposed","id":proposal_id}


@router.post("/proposals/{proposal_id}/decision")
def decide(proposal_id: str, payload: Decision, account: Verified):
    user_id = account["user_id"]
    with db_session() as conn:
        conn.execute("BEGIN IMMEDIATE")
        clear_expired(conn)
        proposal = conn.execute(
            """SELECT p.*,m.decision FROM team_proposals p JOIN proposal_members m ON m.proposal_id=p.id
               WHERE p.id=? AND m.user_id=?""", (proposal_id,user_id),
        ).fetchone()
        if not proposal:
            raise HTTPException(404, "Proposal not found.")
        if proposal["status"] != "pending":
            return {"status":proposal["status"],"team_id":proposal["team_id"]}
        conn.execute("UPDATE proposal_members SET decision=? WHERE proposal_id=? AND user_id=?",
                     (payload.decision,proposal_id,user_id))
        members = conn.execute("SELECT * FROM proposal_members WHERE proposal_id=?", (proposal_id,)).fetchall()
        if payload.decision == "declined":
            conn.execute("UPDATE team_proposals SET status='declined' WHERE id=?", (proposal_id,))
            for other in members:
                if other["user_id"] != user_id:
                    notify(conn,other["user_id"],"proposal","A team proposal closed. You can search again.")
            return {"status":"declined"}
        if any(member["decision"] != "accepted" for member in members):
            return {"status":"pending"}
        team_id = proposal["existing_team_id"] or new_id()
        if not proposal["existing_team_id"]:
            conn.execute(
                """INSERT INTO teams(id,name,tagline,project_title,project_summary,project_type,
                   collaboration_score,delivery_score,availability_status,created_at)
                   VALUES (?,'New team','','','','custom_idea',0,0,'private',?)""", (team_id,now()),
            )
        if proposal["existing_team_id"]:
            conn.execute("""UPDATE team_recruitment_offers SET status='cancelled'
                            WHERE team_id=? AND status='awaiting_member_consent'""", (team_id,))
        for member in members:
            member_id = member["user_id"]
            conn.execute("INSERT INTO team_members VALUES (?,?,?,?) ON CONFLICT(team_id,user_id) DO NOTHING",
                         (team_id,member_id,member["role"],now()))
            conn.execute("DELETE FROM matching_pool WHERE user_id=?", (member_id,))
            notify(conn,member_id,"team","Everyone accepted. Your team workspace is ready.")
        conn.execute("UPDATE team_proposals SET status='formed',team_id=? WHERE id=?", (team_id,proposal_id))
    return {"status":"formed","team_id":team_id}
