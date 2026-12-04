from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import Field

from ..auth import Recruiter, Verified, new_id, notify, now, rate_limit
from ..database import db_session, jloads
from . import recruitment
from .matching import Decision
from .users import Input, Text

router = APIRouter(prefix='/api/recruitment/pipeline', tags=['recruitment pipeline'])
Target = Literal['candidate','team']
Stage = Literal['shortlisted','contacted','interviewing','offer_extended','hired','archived']


class Shortlist(Input):
    stage: Stage = 'shortlisted'
    notes: str = Field(default='', max_length=2000)


class IndividualProposal(Input):
    candidate_id: str
    opportunity_id: str | None = None
    title: Text
    compensation: str = Field(default='', max_length=200)
    message: str = Field(min_length=10, max_length=3000)


def candidate(conn, candidate_id):
    return conn.execute('''SELECT u.name FROM users u JOIN profile_details d ON d.user_id=u.id JOIN accounts a ON a.user_id=u.id
        WHERE u.id=? AND a.verified_at IS NOT NULL AND d.completed_at IS NOT NULL AND d.share_candidate=1 AND d.share_evidence=1
        AND EXISTS(SELECT 1 FROM evidence_records e WHERE e.user_id=u.id AND e.status IN ('supported','assessment_verified','project_demonstrated')
            AND NOT EXISTS(SELECT 1 FROM evidence_disputes s WHERE s.evidence_id=e.id AND s.resolved_at IS NULL))''',(candidate_id,)).fetchone()


def owned_opportunity(conn, opportunity_id, publisher_id):
    row = conn.execute('''SELECT o.* FROM opportunities o JOIN published_opportunities p ON p.opportunity_id=o.id
                         WHERE o.id=? AND p.publisher_id=? AND o.status='open' ''',(opportunity_id,publisher_id)).fetchone()
    if not row:
        raise HTTPException(404,'Open listing not found.')
    return row


@router.get('/recommendations')
def recommendations(opportunity_id: str, account: Recruiter):
    with db_session() as conn:
        listing = owned_opportunity(conn,opportunity_id,account['user_id'])
    data = recruitment.discover(account, blind=True)
    required = jloads(listing['required_skills_json'],[])

    def rank(items, skills_for):
        matches = []
        for item in items:
            seen = {skill.casefold() for skill in skills_for(item)}
            covered = [skill for skill in required if skill.casefold() in seen]
            if covered:
                matches.append({'id':item['id'],'covered_skills':covered,'missing_skills':[skill for skill in required if skill not in covered],
                                'reason':'Shared, reviewed evidence overlaps the published skill requirements.'})
        return sorted(matches,key=lambda match: -len(match['covered_skills']))

    return {'candidates':rank(data['candidates'],lambda item: [evidence['skill_name'] for evidence in item['evidence']]) if listing['target_mode'] != 'team' else [],
            'teams':rank(data['teams'],lambda item: item['skills']) if listing['target_mode'] != 'individual' else []}


@router.get('/shortlist')
def shortlist(account: Recruiter):
    with db_session() as conn:
        rows = conn.execute('SELECT * FROM recruiter_shortlists WHERE recruiter_id=? ORDER BY updated_at DESC',(account['user_id'],)).fetchall()
        teams = {row['id']:row['name'] for row in recruitment.shared_teams(conn)}
        result = []
        for row in rows:
            if row['target_type'] == 'team':
                name = teams.get(row['target_id'])
            else:
                eligible = candidate(conn,row['target_id'])
                name = eligible['name'] if eligible else None
            if name:
                result.append({'target_id':row['target_id'],'target_type':row['target_type'],'stage':row['stage'],'notes':row['notes'],'name':name})
        return result


@router.put('/shortlist/{target}/{target_id}')
def update_shortlist(target: Target, target_id: str, value: Shortlist, account: Recruiter):
    with db_session() as conn:
        conn.execute('BEGIN IMMEDIATE')
        visible = candidate(conn,target_id) if target == 'candidate' else any(row['id']==target_id for row in recruitment.shared_teams(conn))
        if not visible or target_id == account['user_id']:
            raise HTTPException(404,'Recruitment target is unavailable.')
        saved = now()
        conn.execute('''INSERT INTO recruiter_shortlists(id,recruiter_id,target_type,target_id,stage,notes,updated_at,created_at)
                        VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(recruiter_id,target_type,target_id)
                        DO UPDATE SET stage=CASE WHEN ? THEN excluded.stage ELSE recruiter_shortlists.stage END,
                        notes=CASE WHEN ? THEN excluded.notes ELSE recruiter_shortlists.notes END,updated_at=excluded.updated_at''',
                     (new_id(),account['user_id'],target,target_id,value.stage,value.notes,saved,saved,
                      'stage' in value.model_fields_set,'notes' in value.model_fields_set))
    return {'stage':value.stage}


@router.delete('/shortlist/{target}/{target_id}')
def remove_shortlist(target: Target, target_id: str, account: Recruiter):
    with db_session() as conn:
        conn.execute('DELETE FROM recruiter_shortlists WHERE recruiter_id=? AND target_type=? AND target_id=?',
                     (account['user_id'],target,target_id))
    return {'removed':True}


@router.get('/individual-offers')
def individual_offers(account: Verified):
    user_id = account['user_id']
    with db_session() as conn:
        rows = conn.execute('''SELECT id,publisher_id,candidate_id,org_name,title,compensation,message,status,created_at,responded_at
            FROM individual_offers WHERE candidate_id=? OR (publisher_id=? AND ?='approved') ORDER BY created_at DESC''',
            (user_id,user_id,account['recruiter_status'])).fetchall()
        result = []
        for row in rows:
            sent = user_id == row['publisher_id']
            profile = candidate(conn,row['candidate_id']) if sent else None
            result.append({**{key:row[key] for key in ('id','org_name','title','compensation','message','status','created_at','responded_at')},
                           'direction':'sent' if sent else 'received','candidate_name':profile['name'] if profile else None})
        return result


@router.post('/individual-offers',status_code=201)
def propose(value: IndividualProposal, request: Request, account: Recruiter):
    publisher_id = account['user_id']
    rate_limit(request,'individual-offer',20,publisher_id)
    with db_session() as conn:
        conn.execute('BEGIN IMMEDIATE')
        if value.candidate_id == publisher_id or not candidate(conn,value.candidate_id):
            raise HTTPException(404,'Candidate is unavailable.')
        if value.opportunity_id and owned_opportunity(conn,value.opportunity_id,publisher_id)['target_mode'] == 'team':
            raise HTTPException(422,'Choose a listing that accepts individuals.')
        duplicate = conn.execute('''SELECT 1 FROM individual_offers WHERE publisher_id=? AND candidate_id=?
                      AND status='pending' AND opportunity_id IS ? AND title=? COLLATE NOCASE''',
                      (publisher_id,value.candidate_id,value.opportunity_id,value.title)).fetchone()
        if duplicate:
            raise HTTPException(409,'This candidate already has a pending proposal for the listing and title.')
        affiliation = conn.execute('SELECT organisation FROM recruiter_requests WHERE user_id=?',(publisher_id,)).fetchone()
        if not affiliation:
            raise HTTPException(409,'A verified recruiter affiliation is required.')
        identifier = new_id()
        conn.execute('''INSERT INTO individual_offers(id,publisher_id,candidate_id,opportunity_id,org_name,title,compensation,message,created_at)
                        VALUES (?,?,?,?,?,?,?,?,?)''',(identifier,publisher_id,value.candidate_id,value.opportunity_id,affiliation[0],value.title,
                        value.compensation,value.message,now()))
        notify(conn,value.candidate_id,'individual_offer','You received an individual recruitment proposal.')
    return {'id':identifier}


@router.post('/individual-offers/{offer_id}/decision')
def decide(offer_id: str, value: Decision, account: Verified):
    user_id = account['user_id']
    with db_session() as conn:
        conn.execute('BEGIN IMMEDIATE')
        row = conn.execute('''SELECT o.status,o.publisher_id,a.recruiter_status FROM individual_offers o
                              JOIN accounts a ON a.user_id=o.publisher_id WHERE o.id=? AND candidate_id=?''',(offer_id,user_id)).fetchone()
        if not row:
            raise HTTPException(404,'Proposal not found.')
        if row['status'] != 'pending':
            return {'status':row['status']}
        status = value.decision if row['recruiter_status'] == 'approved' and candidate(conn,user_id) else 'withdrawn'
        conn.execute('UPDATE individual_offers SET status=?,responded_at=? WHERE id=?',(status,now(),offer_id))
        notify(conn,row['publisher_id'],'individual_offer',f'An individual recruitment proposal was {status}.')
    return {'status':status}


@router.delete('/individual-offers/{offer_id}')
def withdraw(offer_id: str, account: Recruiter):
    with db_session() as conn:
        result = conn.execute("UPDATE individual_offers SET status='withdrawn',responded_at=? WHERE id=? AND publisher_id=? AND status='pending'",
                              (now(),offer_id,account['user_id']))
        if not result.rowcount:
            raise HTTPException(404,'Pending proposal not found.')
    return {'status':'withdrawn'}
