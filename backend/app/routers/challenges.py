from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import AwareDatetime, Field, HttpUrl, field_validator, model_validator

from ..auth import Reviewer, Verified, new_id, notify, now, rate_limit, require_member
from ..database import db_session, jdumps, jloads
from ..services.challenges import LISTINGS, canonical_url, iso_utc, serialize_challenge
from .users import Input, ShortText, Text

router = APIRouter(prefix="/api/challenges", tags=["challenge discovery"])
ChallengeStatus = Literal['active', 'upcoming', 'registration_closed', 'archived', 'check_source']
EventFormat = Literal['online', 'in_person', 'hybrid']
Category = Literal['external_hackathon', 'partner_hackathon', 'open_practice', 'community_project', 'user_proposed']


class OfficialListing(Input):
    title: Text
    summary: str = Field(default='', max_length=1000)
    source_platform: Text
    organiser: Text
    domain: Text
    official_url: HttpUrl
    registration_url: HttpUrl | None = None
    format: EventFormat | None = None
    eligibility: str = Field(default='', max_length=500)
    prize: ShortText = ''
    official_skills: list[Text] = Field(default_factory=list, max_length=20)
    suggested_skills: list[Text] = Field(default_factory=list, max_length=20)
    team_min: int | None = Field(default=None, ge=1, le=100)
    team_max: int | None = Field(default=None, ge=1, le=100)
    published_at: AwareDatetime | None = None
    registration_opens_at: AwareDatetime | None = None
    registration_deadline: AwareDatetime | None = None
    submission_deadline: AwareDatetime | None = None
    event_ends_at: AwareDatetime | None = None
    archived: bool = False

    @field_validator('official_url', 'registration_url')
    @classmethod
    def public_link(cls, url):
        if url and (url.scheme != 'https' or url.username is not None or url.password is not None):
            raise ValueError('Use a public HTTPS URL without credentials.')
        return url

    @model_validator(mode='after')
    def validate_bounds(self):
        if self.team_min and self.team_max and self.team_min > self.team_max:
            raise ValueError('Minimum team size cannot exceed maximum team size.')
        timeline = [value for value in (self.registration_opens_at, self.registration_deadline, self.submission_deadline) if value]
        if timeline != sorted(timeline):
            raise ValueError('Registration and submission milestones must be in chronological order.')
        return self


class Review(Input):
    decision: Literal['approved', 'declined']
    notes: str = Field(min_length=10, max_length=2000)


@router.get('')
def discover(account: Verified, q: str = Query('', max_length=150), source: str = Query('', max_length=100),
             domain: str = Query('', max_length=100), skill: str = Query('', max_length=100),
             eligibility: str = Query('', max_length=100), format: EventFormat | None = None,
             category: Category | None = None, status: ChallengeStatus | None = None,
             before: AwareDatetime | None = None, saved: bool = False, recommended: bool = False, team_id: str | None = None):
    user_id = account['user_id']
    at = datetime.now(UTC)
    with db_session() as conn:
        saved_ids = {row[0] for row in conn.execute('SELECT hackathon_id FROM saved_challenges WHERE user_id=?', (user_id,))}
        details = jloads(conn.execute('SELECT details_json FROM profile_details WHERE user_id=?', (user_id,)).fetchone()[0])
        if team_id:
            require_member(conn, team_id, user_id)
            combined = {key: [] for key in ('skills', 'interests', 'domains', 'learning')}
            for row in conn.execute('''SELECT d.details_json FROM profile_details d JOIN team_members m USING(user_id)
                        WHERE m.team_id=?''', (team_id,)):
                skills = jloads(row[0]).get('skills', {})
                for key, items in combined.items():
                    items.extend(skills.get(key, []))
            details = {'skills': combined}
        listings = [serialize_challenge(row, at, saved_ids, details) for row in conn.execute(LISTINGS + ' ORDER BY h.created_at DESC,h.id')]
    result = []
    for listing in listings:
        searchable = ' '.join(value or '' for value in (listing['title'], listing['summary'], listing['source_platform'], listing['organiser'], listing['domain']))
        skills = listing['official_skills'] + listing['suggested_skills']
        if (q.strip().casefold() not in searchable.casefold()
                or source.strip().casefold() not in listing['source_platform'].casefold()
                or domain.strip().casefold() not in listing['domain'].casefold()
                or (skill and not any(skill.strip().casefold() in item.casefold() for item in skills))
                or eligibility.strip().casefold() not in (listing['eligibility'] or '').casefold()):
            continue
        if ((format and listing['format'] != format) or (category and listing['category'] != category)
                or (status and listing['status'] != status) or (saved and not listing['saved'])
                or (recommended and (listing['status'] == 'archived' or not listing['reasons']))):
            continue
        deadline = listing['registration_deadline'] or listing['submission_deadline']
        if before and (not deadline or datetime.fromisoformat(deadline) >= before):
            continue
        result.append(listing)
    if recommended:
        result.sort(key=lambda listing: -len(listing['reasons']))
    elif not status and not saved:
        result.sort(key=lambda listing: listing['status'] == 'archived')
    return result[:200]


@router.get('/{challenge_id}')
def details(challenge_id: str, account: Verified):
    with db_session() as conn:
        row = conn.execute(LISTINGS + ' AND h.id=?', (challenge_id,)).fetchone()
        if not row:
            raise HTTPException(404, 'Challenge not found.')
        return serialize_challenge(row, datetime.now(UTC), set(), {})


@router.put('/{challenge_id}/saved')
def save(challenge_id: str, account: Verified):
    with db_session() as conn:
        conn.execute('BEGIN IMMEDIATE')
        if not conn.execute(LISTINGS + ' AND h.id=?', (challenge_id,)).fetchone():
            raise HTTPException(404, 'Challenge not found.')
        conn.execute('INSERT INTO saved_challenges VALUES (?,?,?) ON CONFLICT(user_id,hackathon_id) DO NOTHING',
                     (account['user_id'], challenge_id, now()))
    return {'saved': True}


@router.delete('/{challenge_id}/saved')
def unsave(challenge_id: str, account: Verified):
    with db_session() as conn:
        conn.execute('DELETE FROM saved_challenges WHERE user_id=? AND hackathon_id=?', (account['user_id'], challenge_id))
    return {'saved': False}


@router.post('/submissions', status_code=202)
def suggest(listing: OfficialListing, request: Request, account: Verified):
    rate_limit(request, 'challenge-suggestion', 8, account['user_id'])
    link = canonical_url(str(listing.official_url))
    identifier = new_id()
    with db_session() as conn:
        conn.execute('BEGIN IMMEDIATE')
        duplicate = conn.execute('''SELECT 1 FROM hackathon_metadata WHERE canonical_url=? AND category='external_hackathon'
            UNION ALL SELECT 1 FROM challenge_submissions WHERE canonical_url=? AND status='pending' ''', (link, link)).fetchone()
        if duplicate:
            raise HTTPException(409, 'This official link is already listed or awaiting review.')
        conn.execute('''INSERT INTO challenge_submissions(id,submitter_id,canonical_url,record_json,submitted_at)
                        VALUES (?,?,?,?,?)''', (identifier, account['user_id'], link, listing.model_dump_json(), now()))
    return {'id': identifier, 'status': 'pending'}


@router.get('/submissions/review')
def queue(account: Reviewer):
    with db_session() as conn:
        return [{'id': row['id'], 'submitted_at': row['submitted_at'], 'listing': jloads(row['record_json'])}
                for row in conn.execute('''SELECT * FROM challenge_submissions WHERE status='pending'
                        AND (submitter_id IS NULL OR submitter_id<>?) ORDER BY submitted_at LIMIT 100''', (account['user_id'],))]


@router.post('/submissions/{submission_id}/review')
def moderate(submission_id: str, review: Review, account: Reviewer):
    with db_session() as conn:
        conn.execute('BEGIN IMMEDIATE')
        row = conn.execute('''SELECT * FROM challenge_submissions WHERE id=? AND status='pending'
                           AND (submitter_id IS NULL OR submitter_id<>?)''', (submission_id, account['user_id'])).fetchone()
        if not row:
            raise HTTPException(404, 'Pending submission not found.')
        identifier = None
        checked_at = now()
        if review.decision == 'approved':
            value = OfficialListing.model_validate_json(row['record_json'])
            identifier = new_id()
            conn.execute('''INSERT INTO hackathons(id,title,organizer,kind,domain,description,problem_statement,
                required_tracks_json,desired_skills_json,prize_pool,deadline,team_size_min,team_size_max,is_external,external_url,created_at,status)
                VALUES (?,?,?,'external',?,'',?,'[]',?,?,?,?,?,1,?,?,?)''',
                (identifier, value.title, value.organiser, value.domain, value.summary, jdumps(value.official_skills), value.prize,
                 value.submission_deadline.date().isoformat() if value.submission_deadline else '', value.team_min or 0,
                 value.team_max or 0, row['canonical_url'], checked_at, 'closed' if value.archived else 'open'))
            conn.execute('''INSERT INTO hackathon_metadata(hackathon_id,source_platform,canonical_url,registration_url,category,
                event_format,format_known,eligibility,published_at,registration_opens_at,registration_deadline,submission_deadline,
                event_ends_at,inferred_skills_json,official_skills_json,last_verified_at)
                VALUES (?,?,?,?,'external_hackathon',?,?,?,?,?,?,?,?,?,?,?)''',
                (identifier, value.source_platform, row['canonical_url'], str(value.registration_url) if value.registration_url else None,
                 value.format or 'online', bool(value.format), value.eligibility, iso_utc(value.published_at), iso_utc(value.registration_opens_at),
                 iso_utc(value.registration_deadline), iso_utc(value.submission_deadline), iso_utc(value.event_ends_at),
                 jdumps(value.suggested_skills), jdumps(value.official_skills), checked_at))
            conn.execute("INSERT INTO published_challenges VALUES (?,?,'external')", (identifier, account['user_id']))
        conn.execute('''UPDATE challenge_submissions SET status=?,reviewed_at=?,reviewed_by=?,review_notes=?,hackathon_id=? WHERE id=?''',
                     (review.decision, checked_at, account['user_id'], review.notes, identifier, submission_id))
        if row['submitter_id']:
            notify(conn, row['submitter_id'], 'challenge', f'Your external challenge suggestion was {review.decision}.')
    return {'id': identifier, 'status': review.decision}
