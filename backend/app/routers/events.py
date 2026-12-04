from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import AwareDatetime, EmailStr, Field, HttpUrl, field_validator, model_validator

from ..auth import Organiser, Reviewer, Verified, new_id, now, rate_limit, require_member, session_account
from ..database import db_session, jdumps, jloads
from ..services.challenges import iso_utc
from ..services.mail import enqueue
from .challenges import EventFormat, OfficialListing
from .users import Input, ShortText, Text, Track

router = APIRouter(prefix='/api/events', tags=['organiser portal'])


class Event(Input):
    title: Text
    domain: Text
    summary: str = Field(min_length=10, max_length=5000)
    eligibility: str = Field(min_length=3, max_length=2000)
    format: EventFormat
    registration_deadline: AwareDatetime
    submission_deadline: AwareDatetime
    team_min: int = Field(ge=1, le=6)
    team_max: int = Field(ge=1, le=6)

    @model_validator(mode='after')
    def check_schedule(self):
        if self.team_min > self.team_max or not datetime.now(UTC) < self.registration_deadline <= self.submission_deadline:
            raise ValueError('Choose a valid team-size range and future deadlines in order.')
        return self


class Statement(Input):
    title: Text
    summary: str = Field(min_length=10, max_length=5000)
    skills: list[Text] = Field(default_factory=list, max_length=20)
    tracks: list[Track] = Field(default_factory=list, max_length=6)


class Registration(Input):
    team_id: str | None = None
    statement_id: str | None = None


class Announcement(Input):
    title: Text
    body: str = Field(min_length=10, max_length=5000)


class Judge(Input):
    email: EmailStr


class Evaluation(Input):
    innovation_score: int = Field(ge=1, le=10)
    execution_score: int = Field(ge=1, le=10)
    impact_score: int = Field(ge=1, le=10)
    comments: str = Field(min_length=10, max_length=3000)


class Partnership(Input):
    organisation_name: Text
    website: HttpUrl
    contact_name: Text
    contact_email: EmailStr
    event_scale: ShortText = ''
    goals: str = Field(min_length=10, max_length=3000)

    @field_validator('website')
    @classmethod
    def website_link(cls,url):
        return OfficialListing.public_link(url)


class PartnershipDecision(Input):
    decision: Literal['approved','declined']
    notes: str = Field(min_length=10, max_length=2000)


class Achievement(Input):
    achievement: ShortText = ''


def native_event(conn, event_id):
    event = conn.execute('''SELECT h.*,p.publisher_id,m.registration_deadline,m.submission_deadline,m.eligibility,m.event_format
                           FROM hackathons h JOIN published_challenges p ON p.hackathon_id=h.id
                           LEFT JOIN hackathon_metadata m ON m.hackathon_id=h.id
                           WHERE h.id=? AND p.source='organisation' ''', (event_id,)).fetchone()
    if not event:
        raise HTTPException(404, 'Event not found.')
    return event


def owned_event(conn, event_id, account):
    event = native_event(conn, event_id)
    if event['publisher_id'] != account['user_id']:
        raise HTTPException(404, 'Event not found.')
    return event


def event_submissions(conn, event_id):
    return [dict(row) for row in conn.execute('''SELECT s.id,s.title,s.summary,s.repo_url,s.demo_url,s.submitted_at,t.name AS team
        FROM project_submissions s JOIN teams t ON s.team_id=t.id JOIN event_registrations r ON r.team_id=s.team_id AND r.hackathon_id=s.hackathon_id
        WHERE s.hackathon_id=? AND r.status IN ('registered','completed') AND s.submitted_at<=COALESCE(
            (SELECT submission_deadline FROM hackathon_metadata WHERE hackathon_id=?), s.submitted_at)
        ORDER BY s.submitted_at DESC''', (event_id,event_id))]


@router.post('', status_code=201)
def publish(value: Event, account: Organiser):
    identifier = new_id()
    user_id = account['user_id']
    created = now()
    with db_session() as conn:
        conn.execute('BEGIN IMMEDIATE')
        organisation = conn.execute('SELECT organisation FROM organiser_requests WHERE user_id=?', (user_id,)).fetchone()
        if not organisation:
            raise HTTPException(409, 'A verified organiser affiliation is required.')
        conn.execute('''INSERT INTO hackathons(id,title,organizer,kind,domain,description,problem_statement,required_tracks_json,
            desired_skills_json,prize_pool,deadline,team_size_min,team_size_max,created_at)
            VALUES (?,?,?,'organisation',?,'',?,'[]','[]','',?,?,?,?)''', (identifier,value.title,organisation[0],value.domain,
            value.summary,value.submission_deadline.date().isoformat(),value.team_min,value.team_max,created))
        conn.execute("INSERT INTO published_challenges VALUES (?,?,'organisation')", (identifier,user_id))
        conn.execute('''INSERT INTO hackathon_metadata(hackathon_id,category,event_format,eligibility,published_at,registration_deadline,submission_deadline)
                        VALUES (?,'community_project',?,?,?,?,?)''', (identifier,value.format,value.eligibility,created,
                            iso_utc(value.registration_deadline),iso_utc(value.submission_deadline)))
    return {'id': identifier}


@router.post('/partnerships', status_code=202)
def apply_partnership(value: Partnership, request: Request):
    rate_limit(request,'partnership',6)
    account = session_account(request)
    identifier = new_id()
    with db_session() as conn:
        conn.execute('''INSERT INTO partnership_requests(id,user_id,organisation_name,website,contact_name,contact_email,event_scale,goals,created_at)
                        VALUES (?,?,?,?,?,?,?,?,?)''', (identifier,account['user_id'] if account else None,value.organisation_name,
                         str(value.website),value.contact_name,value.contact_email,value.event_scale,value.goals,now()))
        enqueue(conn, "partnership_received", "Cohertia received a partnership request using this address. If you did not submit it, ignore this message.",
                "partnerships", recipient=value.contact_email)
    return {'id': identifier, 'status': 'pending'}


@router.get('/partnerships/review')
def partnership_queue(account: Reviewer):
    with db_session() as conn:
        return [dict(row) for row in conn.execute('''SELECT * FROM partnership_requests WHERE status='pending'
                          AND (user_id IS NULL OR user_id<>?) ORDER BY created_at LIMIT 100''', (account['user_id'],))]


@router.post('/partnerships/{request_id}/review')
def assess_partnership(request_id: str, value: PartnershipDecision, account: Reviewer):
    with db_session() as conn:
        result = conn.execute('''UPDATE partnership_requests SET status=?,reviewed_by=?,reviewed_at=?,review_notes=? WHERE id=?
                        AND status='pending' AND (user_id IS NULL OR user_id<>?)''', (value.decision,account['user_id'],now(),value.notes,request_id,account['user_id']))
        if not result.rowcount:
            raise HTTPException(404, 'Pending partnership request not found.')
    return {'status': value.decision}


@router.get('/judging')
def judging(account: Verified):
    with db_session() as conn:
        return [dict(row) for row in conn.execute('''SELECT h.id,h.title FROM event_judges j JOIN hackathons h ON h.id=j.hackathon_id
            JOIN published_challenges p ON p.hackathon_id=h.id JOIN accounts a ON a.user_id=p.publisher_id
            WHERE j.user_id=? AND a.organiser_status='approved' ORDER BY h.title''',(account['user_id'],))]


@router.get('/{event_id}')
def event_details(event_id: str, account: Verified):
    with db_session() as conn:
        event = native_event(conn, event_id)
        statements = [dict(row) for row in conn.execute('''SELECT id,title,summary,required_skills_json,required_tracks_json FROM event_problem_statements
                WHERE hackathon_id=? ORDER BY created_at''', (event_id,))]
        for item in statements:
            item['skills'] = jloads(item.pop('required_skills_json'), [])
            item['tracks'] = jloads(item.pop('required_tracks_json'), [])
        announcements = [dict(row) for row in conn.execute('SELECT title,body,created_at FROM event_announcements WHERE hackathon_id=? ORDER BY created_at DESC', (event_id,))]
        registered = conn.execute('''SELECT status,achievement FROM event_registrations WHERE hackathon_id=? AND (user_id=? OR team_id IN
                                      (SELECT team_id FROM team_members WHERE user_id=?))''', (event_id,account['user_id'],account['user_id'])).fetchall()
        return {'id': event_id, 'title': event['title'], 'summary': event['problem_statement'], 'eligibility': event['eligibility'],
                'format': event['event_format'], 'organiser': event['organizer'], 'registration_deadline': event['registration_deadline'],
                'submission_deadline': event['submission_deadline'], 'team_min': event['team_size_min'], 'team_max': event['team_size_max'],
                'statements': statements, 'announcements': announcements, 'registered': any(row['status'] != 'withdrawn' for row in registered),
                'achievements': [row['achievement'] for row in registered if row['status'] == 'completed' and row['achievement']]}


@router.post('/{event_id}/registrations', status_code=201)
def register(event_id: str, value: Registration, account: Verified):
    user_id = account['user_id']
    with db_session() as conn:
        conn.execute('BEGIN IMMEDIATE')
        event = native_event(conn,event_id)
        if event['status'] != 'open' or not event['registration_deadline'] or now() >= event['registration_deadline']:
            raise HTTPException(409, 'Registration is closed or unavailable.')
        if not conn.execute('SELECT completed_at FROM profile_details WHERE user_id=?',(user_id,)).fetchone()[0]:
            raise HTTPException(403, 'Finish builder setup before registering.')
        count = 1
        if value.team_id:
            require_member(conn,value.team_id,user_id)
            team = conn.execute("SELECT status,hackathon_id FROM teams WHERE id=?",(value.team_id,)).fetchone()
            if team['status'] != 'active' or team['hackathon_id'] != event_id:
                raise HTTPException(409, 'Select this event in your active team project before registering the team.')
            count = conn.execute('SELECT COUNT(*) FROM team_members WHERE team_id=?',(value.team_id,)).fetchone()[0]
        if not event['team_size_min'] <= count <= event['team_size_max']:
            raise HTTPException(422, 'Registration does not meet the published team size.')
        if value.statement_id and not conn.execute('SELECT 1 FROM event_problem_statements WHERE id=? AND hackathon_id=?',(value.statement_id,event_id)).fetchone():
            raise HTTPException(422, 'Select a problem statement from this event.')
        subject = None if value.team_id else user_id
        conn.execute('''INSERT INTO event_registrations(id,hackathon_id,user_id,team_id,problem_statement_id,registered_at)
                        VALUES (?,?,?,?,?,?) ON CONFLICT DO NOTHING''', (new_id(),event_id,subject,value.team_id,value.statement_id,now()))
    return {'status': 'registered'}


@router.get('/{event_id}/manage')
def manage(event_id: str, account: Organiser):
    with db_session() as conn:
        event = owned_event(conn,event_id,account)
        registrations = [dict(row) for row in conn.execute('''SELECT r.id,r.status,r.achievement,r.registered_at,COALESCE(u.name,t.name) AS name,
            CASE WHEN r.team_id IS NULL THEN 'individual' ELSE 'team' END AS kind,s.title AS statement FROM event_registrations r
            LEFT JOIN users u ON u.id=r.user_id LEFT JOIN teams t ON t.id=r.team_id
            LEFT JOIN event_problem_statements s ON s.id=r.problem_statement_id WHERE r.hackathon_id=?''',(event_id,))]
        judges = [dict(row) for row in conn.execute('SELECT u.name FROM event_judges j JOIN users u ON u.id=j.user_id WHERE j.hackathon_id=?',(event_id,))]
        evaluations = [dict(row) for row in conn.execute('''SELECT e.submission_id,e.innovation_score,e.execution_score,e.impact_score,e.comments,u.name
            FROM submission_evaluations e JOIN users u ON u.id=e.judge_id WHERE e.hackathon_id=?''',(event_id,))]
        return {'id':event_id,'title':event['title'],'registrations':registrations,'submissions':event_submissions(conn,event_id),
                'judges':judges,'evaluations':evaluations}


@router.put('/{event_id}/registrations/{registration_id}/completion')
def record_completion(event_id: str, registration_id: str, value: Achievement, account: Organiser):
    with db_session() as conn:
        conn.execute('BEGIN IMMEDIATE')
        owned_event(conn,event_id,account)
        result = conn.execute("""UPDATE event_registrations SET status='completed',achievement=?
                              WHERE id=? AND hackathon_id=? AND status IN ('registered','completed')""",
                              (value.achievement,registration_id,event_id))
        if not result.rowcount:
            raise HTTPException(404,'Registration not found.')
    return {'status':'completed'}


@router.post('/{event_id}/statements', status_code=201)
def add_statement(event_id: str, value: Statement, account: Organiser):
    identifier = new_id()
    with db_session() as conn:
        conn.execute('BEGIN IMMEDIATE')
        owned_event(conn,event_id,account)
        conn.execute('''INSERT INTO event_problem_statements(id,hackathon_id,title,summary,required_skills_json,required_tracks_json,created_at)
                        VALUES (?,?,?,?,?,?,?)''',(identifier,event_id,value.title,value.summary,jdumps(value.skills),jdumps(value.tracks),now()))
    return {'id':identifier}


@router.post('/{event_id}/announcements', status_code=201)
def announce(event_id: str, value: Announcement, account: Organiser):
    identifier = new_id()
    with db_session() as conn:
        conn.execute('BEGIN IMMEDIATE')
        owned_event(conn,event_id,account)
        conn.execute('INSERT INTO event_announcements VALUES (?,?,?,?,?,?)',(identifier,event_id,account['user_id'],value.title,value.body,now()))
    return {'id':identifier}


@router.post('/{event_id}/judges', status_code=201)
def assign_judge(event_id: str, value: Judge, account: Organiser):
    with db_session() as conn:
        conn.execute('BEGIN IMMEDIATE')
        owned_event(conn,event_id,account)
        judge = conn.execute('SELECT user_id FROM accounts WHERE email=? AND verified_at IS NOT NULL AND user_id<>?',
                              (value.email.casefold(),account['user_id'])).fetchone()
        if not judge:
            raise HTTPException(404, 'No other verified account uses that address.')
        conn.execute('INSERT INTO event_judges VALUES (?,?,?,?) ON CONFLICT DO NOTHING',(event_id,judge[0],account['user_id'],now()))
    return {'assigned':True}


def require_judge(conn,event_id,account):
    if not conn.execute('''SELECT 1 FROM event_judges j JOIN published_challenges p ON p.hackathon_id=j.hackathon_id
                           JOIN accounts a ON a.user_id=p.publisher_id WHERE j.hackathon_id=? AND j.user_id=? AND a.organiser_status='approved' ''',
                        (event_id,account['user_id'])).fetchone():
        raise HTTPException(404, 'Judge assignment not found.')


@router.get('/{event_id}/judging')
def judging_queue(event_id: str, account: Verified):
    with db_session() as conn:
        require_judge(conn,event_id,account)
        return {'title':native_event(conn,event_id)['title'],'submissions':event_submissions(conn,event_id)}


@router.put('/{event_id}/judging/{submission_id}')
def evaluate(event_id: str, submission_id: str, value: Evaluation, account: Verified):
    with db_session() as conn:
        conn.execute('BEGIN IMMEDIATE')
        require_judge(conn,event_id,account)
        entry = next((item for item in event_submissions(conn,event_id) if item['id']==submission_id),None)
        if not entry:
            raise HTTPException(404,'Registered submission not found.')
        if conn.execute('''SELECT 1 FROM project_submissions s JOIN team_members m ON m.team_id=s.team_id
                          WHERE s.id=? AND m.user_id=?''',(submission_id,account['user_id'])).fetchone():
            raise HTTPException(403,'A judge cannot score their own team.')
        conn.execute('''INSERT INTO submission_evaluations(id,submission_id,hackathon_id,judge_id,innovation_score,execution_score,impact_score,comments,evaluated_at)
                        VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(submission_id,judge_id) DO UPDATE SET innovation_score=excluded.innovation_score,
                        execution_score=excluded.execution_score,impact_score=excluded.impact_score,comments=excluded.comments,evaluated_at=excluded.evaluated_at''',
                     (new_id(),submission_id,event_id,account['user_id'],value.innovation_score,value.execution_score,value.impact_score,value.comments,now()))
    return {'recorded':True}
