from datetime import date
from typing import Annotated, Literal
from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import Field, HttpUrl, StringConstraints

from ..auth import Verified, new_id, notify, now, require_member
from ..database import db_session
from .matching import cancel_proposals
from .users import Input, Text

router = APIRouter(prefix="/api/teams", tags=["team workspace"])
Description = Annotated[str, StringConstraints(strip_whitespace=True,max_length=5000)]
Body = Annotated[str, StringConstraints(strip_whitespace=True,min_length=1,max_length=5000)]
TaskStatus = Literal["todo","in_progress","review","done"]
MilestoneStatus = Literal["planned","in_progress","completed"]


class Project(Input):
    name: Text
    title: Text
    objectives: Body
    hackathon_id: str | None = None
    repository: HttpUrl | None = None


class Task(Input):
    title: Text
    description: Description = ""
    assignee_id: str | None = None
    due_date: date | None = None
    evidence_url: HttpUrl | None = None
    category: Literal["engineering","design","research","documentation","qa","operations"] = "engineering"


class TaskChange(Input):
    status: TaskStatus
    assignee_id: str | None = None
    evidence_url: HttpUrl | None = None


class Milestone(Input):
    title: Text
    description: Description = ""
    target_date: date


class MilestoneChange(Input):
    status: MilestoneStatus


class Message(Input):
    content: Body


class Document(Input):
    title: Text
    content: Body


class Submission(Input):
    title: Text
    summary: Body
    repo_url: HttpUrl
    demo_url: HttpUrl | None = None


class PeerReview(Input):
    evaluatee_id: str
    technical_rating: int = Field(ge=1,le=5)
    collaboration_rating: int = Field(ge=1,le=5)
    non_coding_rating: int = Field(ge=1,le=5)
    communication_rating: int = Field(ge=1,le=5)
    feedback: Body


def url(value):
    return str(value) if value else None


def activity(conn, team_id, user_id, kind, title):
    conn.execute("INSERT INTO project_activity VALUES (?,?,?,?,?,?)",
                 (new_id(),team_id,user_id,kind,title,now()))


def serialize_team(conn, row):
    keys = ("id","name","project_title","project_summary","github_repo","hackathon_id","status","created_at")
    members = [dict(item) for item in conn.execute(
        """SELECT u.id AS user_id,u.name,u.headline,m.role_in_team FROM team_members m
           JOIN users u ON u.id=m.user_id WHERE m.team_id=? ORDER BY u.name""", (row["id"],),
    )]
    return {**{key:row[key] for key in keys}, "members":members}


@router.get("")
def list_teams(account: Verified):
    with db_session() as conn:
        return [serialize_team(conn,row) for row in conn.execute(
            """SELECT t.* FROM teams t JOIN team_members m ON m.team_id=t.id
               WHERE m.user_id=? ORDER BY t.created_at DESC""", (account["user_id"],),
        )]


@router.get("/{team_id}/workspace")
def workspace(team_id: str, account: Verified):
    with db_session() as conn:
        require_member(conn,team_id,account["user_id"])
        team = serialize_team(conn,conn.execute("SELECT * FROM teams WHERE id=?", (team_id,)).fetchone())
        # Columns for each workspace view are fixed and intentionally exclude legacy scores.
        queries = {
            "tasks": "SELECT * FROM team_tasks WHERE team_id=? ORDER BY created_at DESC",
            "milestones": "SELECT id,title,description,target_date,status FROM team_milestones WHERE team_id=? ORDER BY target_date",
            "messages": "SELECT * FROM (SELECT * FROM team_messages WHERE team_id=? ORDER BY created_at DESC LIMIT 100) ORDER BY created_at",
            "docs": "SELECT * FROM team_docs WHERE team_id=? ORDER BY updated_at DESC",
            "submissions": "SELECT id,title,summary,repo_url,demo_url,submitted_at FROM project_submissions WHERE team_id=? ORDER BY submitted_at DESC",
            "uploads": "SELECT id,filename,created_at FROM project_uploads WHERE team_id=? ORDER BY created_at DESC",
            "activity": "SELECT kind,title,created_at FROM project_activity WHERE team_id=? ORDER BY created_at DESC LIMIT 50",
        }
        result = {key:[dict(row) for row in conn.execute(query,(team_id,))] for key,query in queries.items()}
        result["peer_reviews"] = [dict(row) for row in conn.execute(
            """SELECT p.id,p.feedback,p.created_at,p.evaluatee_id,p.evaluator_id,p.technical_rating,p.collaboration_rating,
                      p.non_coding_rating,p.communication_rating,u.name AS evaluatee_name
               FROM peer_evaluations p JOIN users u ON u.id=p.evaluatee_id
               WHERE p.team_id=? AND (p.evaluator_id=? OR p.evaluatee_id=?) ORDER BY p.created_at DESC""",
            (team_id,account["user_id"],account["user_id"]),
        )]
        return {"team":team, **result}


@router.put("/{team_id}/project")
def edit_project(team_id: str, payload: Project, account: Verified):
    with db_session() as conn:
        conn.execute("BEGIN IMMEDIATE")
        require_member(conn,team_id,account["user_id"])
        if payload.hackathon_id and not conn.execute(
            """SELECT 1 FROM published_challenges p JOIN hackathons h ON h.id=p.hackathon_id
               WHERE p.hackathon_id=? AND h.status='open'""", (payload.hackathon_id,),
        ).fetchone():
            raise HTTPException(422,"Choose a published challenge.")
        conn.execute("UPDATE teams SET name=?,project_title=?,project_summary=?,github_repo=?,hackathon_id=? WHERE id=?",
                     (payload.name,payload.title,payload.objectives,url(payload.repository),payload.hackathon_id,team_id))
        activity(conn,team_id,account["user_id"],"project_updated",payload.title)
    return workspace(team_id,account)


@router.post("/{team_id}/leave")
def leave(team_id: str, account: Verified):
    user_id = account["user_id"]
    with db_session() as conn:
        conn.execute("BEGIN IMMEDIATE")
        require_member(conn,team_id,user_id)
        cancel_proposals(conn,user_id)
        conn.execute("""UPDATE team_recruitment_offers SET status='cancelled'
                        WHERE team_id=? AND status='awaiting_member_consent'""", (team_id,))
        conn.execute("DELETE FROM team_members WHERE team_id=? AND user_id=?", (team_id,user_id))
        conn.execute("UPDATE team_tasks SET assignee_id=NULL WHERE team_id=? AND assignee_id=? AND status<>'done'", (team_id,user_id))
        for member in conn.execute("SELECT user_id FROM team_members WHERE team_id=?", (team_id,)):
            notify(conn,member[0],"team","A teammate left. You can request a replacement from My Team.")
        conn.execute("""UPDATE teams SET status='archived' WHERE id=? AND NOT EXISTS
                        (SELECT 1 FROM team_members WHERE team_id=?)""", (team_id,team_id))
    return {"message":"You left the team."}


@router.post("/{team_id}/tasks", status_code=201)
def add_task(team_id: str, payload: Task, account: Verified):
    with db_session() as conn:
        conn.execute("BEGIN IMMEDIATE")
        require_member(conn,team_id,account["user_id"])
        if payload.assignee_id:
            require_member(conn,team_id,payload.assignee_id)
        task_id = new_id()
        conn.execute(
            """INSERT INTO team_tasks(id,team_id,title,description,assignee_id,category,due_date,evidence_url,created_at)
               VALUES (?,?,?,?,?,?,?,?,?)""", (task_id,team_id,payload.title,payload.description,payload.assignee_id,
                                               payload.category,payload.due_date.isoformat() if payload.due_date else None,url(payload.evidence_url),now()),
        )
        if payload.assignee_id and payload.assignee_id != account["user_id"]:
            notify(conn,payload.assignee_id,"task","You were assigned a project task.")
    return {"id":task_id}


@router.patch("/{team_id}/tasks/{task_id}")
def update_task(team_id: str, task_id: str, payload: TaskChange, account: Verified):
    with db_session() as conn:
        conn.execute("BEGIN IMMEDIATE")
        require_member(conn,team_id,account["user_id"])
        task = conn.execute("SELECT * FROM team_tasks WHERE team_id=? AND id=?", (team_id,task_id)).fetchone()
        if not task:
            raise HTTPException(404,"Task not found.")
        assignee = payload.assignee_id if "assignee_id" in payload.model_fields_set else task["assignee_id"]
        evidence = url(payload.evidence_url) if "evidence_url" in payload.model_fields_set else task["evidence_url"]
        if assignee and assignee != task["assignee_id"]:
            require_member(conn,team_id,assignee)
        conn.execute("UPDATE team_tasks SET status=?,assignee_id=?,evidence_url=? WHERE id=?", (payload.status,assignee,evidence,task_id))
        if payload.status == "done" and task["status"] != "done":
            activity(conn,team_id,assignee or account["user_id"],"task_completed",task["title"])
    return {"id":task_id,"status":payload.status}


@router.post("/{team_id}/milestones", status_code=201)
def add_milestone(team_id: str, payload: Milestone, account: Verified):
    with db_session() as conn:
        conn.execute("BEGIN IMMEDIATE")
        require_member(conn,team_id,account["user_id"])
        identifier = new_id()
        conn.execute("INSERT INTO team_milestones(id,team_id,title,description,target_date,status) VALUES (?,?,?,?,?,'planned')",
                     (identifier,team_id,payload.title,payload.description,payload.target_date.isoformat()))
    return {"id":identifier}


@router.patch("/{team_id}/milestones/{milestone_id}")
def update_milestone(team_id: str, milestone_id: str, payload: MilestoneChange, account: Verified):
    with db_session() as conn:
        conn.execute("BEGIN IMMEDIATE")
        require_member(conn,team_id,account["user_id"])
        result = conn.execute("UPDATE team_milestones SET status=? WHERE team_id=? AND id=?", (payload.status,team_id,milestone_id))
        if not result.rowcount:
            raise HTTPException(404,"Milestone not found.")
    return {"id":milestone_id,"status":payload.status}


@router.post("/{team_id}/messages", status_code=201)
def post_message(team_id: str, payload: Message, account: Verified):
    user_id = account["user_id"]
    with db_session() as conn:
        conn.execute("BEGIN IMMEDIATE")
        require_member(conn,team_id,user_id)
        name = conn.execute("SELECT name FROM users WHERE id=?", (user_id,)).fetchone()[0]
        identifier = new_id()
        conn.execute("""INSERT INTO team_messages(id,team_id,sender_id,sender_name,content,created_at)
                        VALUES (?,?,?,?,?,?)""", (identifier,team_id,user_id,name,payload.content,now()))
    return {"id":identifier}


@router.post("/{team_id}/docs", status_code=201)
def create_document(team_id: str, payload: Document, account: Verified):
    with db_session() as conn:
        conn.execute("BEGIN IMMEDIATE")
        require_member(conn,team_id,account["user_id"])
        identifier = new_id()
        conn.execute("INSERT INTO team_docs VALUES (?,?,?,?,?,?)",
                     (identifier,team_id,payload.title,payload.content,account["user_id"],now()))
    return {"id":identifier}


@router.post("/{team_id}/submissions", status_code=201)
def submit(team_id: str, payload: Submission, account: Verified):
    with db_session() as conn:
        conn.execute("BEGIN IMMEDIATE")
        require_member(conn,team_id,account["user_id"])
        challenge = conn.execute("SELECT hackathon_id FROM teams WHERE id=?", (team_id,)).fetchone()[0]
        identifier = new_id()
        conn.execute("""INSERT INTO project_submissions(id,team_id,hackathon_id,title,summary,repo_url,demo_url,submitted_at)
                        VALUES (?,?,?,?,?,?,?,?)""",
                     (identifier,team_id,challenge,payload.title,payload.summary,url(payload.repo_url),url(payload.demo_url),now()))
        for member in conn.execute("SELECT user_id FROM team_members WHERE team_id=?", (team_id,)):
            conn.execute("INSERT INTO submission_participants VALUES (?,?)", (identifier,member[0]))
            activity(conn,team_id,member[0],"team_submission",payload.title)
    return {"id":identifier}


@router.post("/{team_id}/peer-evaluations", status_code=201)
def peer_review(team_id: str, payload: PeerReview, account: Verified):
    user_id = account["user_id"]
    if payload.evaluatee_id == user_id:
        raise HTTPException(422,"Choose a teammate to review.")
    with db_session() as conn:
        conn.execute("BEGIN IMMEDIATE")
        require_member(conn,team_id,user_id)
        require_member(conn,team_id,payload.evaluatee_id)
        if not conn.execute("SELECT 1 FROM project_submissions WHERE team_id=?", (team_id,)).fetchone():
            raise HTTPException(409,"Submit a project before leaving a peer review.")
        if conn.execute("SELECT 1 FROM peer_evaluations WHERE team_id=? AND evaluator_id=? AND evaluatee_id=?",
                        (team_id,user_id,payload.evaluatee_id)).fetchone():
            raise HTTPException(409,"You already reviewed this teammate.")
        identifier = new_id()
        conn.execute("INSERT INTO peer_evaluations VALUES (?,?,?,?,?,?,?,?,?,?)",
                     (identifier,team_id,user_id,payload.evaluatee_id,payload.technical_rating,payload.collaboration_rating,
                      payload.non_coding_rating,payload.communication_rating,payload.feedback,now()))
        notify(conn,payload.evaluatee_id,"peer_review","A teammate left you a project review.")
    return {"id":identifier}


@router.post("/{team_id}/uploads", status_code=201)
async def upload(team_id: str, request: Request, account: Verified, filename: str):
    filename = filename.strip()
    if not filename or len(filename) > 160 or any(ord(c)<32 or c in "/\\" for c in filename):
        raise HTTPException(422,"Choose a file with a valid name.")
    with db_session() as conn:
        require_member(conn,team_id,account["user_id"])
    content = bytearray()
    async for chunk in request.stream():
        if len(content)+len(chunk) > 5*1024*1024:
            raise HTTPException(413,"Evidence files must be 5 MB or smaller.")
        content.extend(chunk)
    if not content:
        raise HTTPException(422,"Choose a non-empty file.")
    with db_session() as conn:
        conn.execute("BEGIN IMMEDIATE")
        require_member(conn,team_id,account["user_id"])
        used = conn.execute("SELECT COALESCE(SUM(length(content)),0) FROM project_uploads WHERE team_id=?", (team_id,)).fetchone()[0]
        if used+len(content) > 50*1024*1024:
            raise HTTPException(409,"This team has reached its evidence storage limit.")
        identifier = new_id()
        conn.execute("INSERT INTO project_uploads VALUES (?,?,?,?,?,?)", (identifier,team_id,account["user_id"],filename,bytes(content),now()))
        activity(conn,team_id,account["user_id"],"evidence_uploaded",filename)
    return {"id":identifier}


@router.get("/{team_id}/uploads/{upload_id}")
def download(team_id: str, upload_id: str, account: Verified):
    with db_session() as conn:
        require_member(conn,team_id,account["user_id"])
        row = conn.execute("SELECT filename,content FROM project_uploads WHERE team_id=? AND id=?", (team_id,upload_id)).fetchone()
        if not row:
            raise HTTPException(404,"Evidence file not found.")
    return Response(row["content"],media_type="application/octet-stream",headers={
        "Content-Disposition":f"attachment; filename*=UTF-8''{quote(row['filename'],safe='')}",
    })
