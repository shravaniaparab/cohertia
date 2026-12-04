from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from ..database import jloads


LISTINGS = """SELECT h.*,p.source,m.hackathon_id AS metadata_id,m.source_platform,m.canonical_url,m.registration_url,
    m.category,m.event_format,m.format_known,m.eligibility,m.published_at,m.registration_opens_at,m.registration_deadline,
    m.submission_deadline,m.event_ends_at,m.inferred_skills_json,m.official_skills_json,m.last_verified_at,
    m.freshness_warning,m.moderation_status,m.duplicate_of_id
    FROM hackathons h JOIN published_challenges p ON p.hackathon_id=h.id
    LEFT JOIN hackathon_metadata m ON m.hackathon_id=h.id
    WHERE (m.moderation_status IS NULL OR m.moderation_status IN ('approved','archived'))
    AND m.duplicate_of_id IS NULL AND p.source<>'ai_generated'"""


def canonical_url(url: str) -> str:
    parts = urlsplit(url)
    query = sorted((key, value) for key, value in parse_qsl(parts.query, keep_blank_values=True)
                   if not key.casefold().startswith('utm_') and key.casefold() not in {'fbclid', 'gclid'})
    host = parts.hostname
    if parts.port and parts.port != 443:
        host = parts.netloc.lower()
    return urlunsplit((parts.scheme, host, parts.path.rstrip('/') or '/', urlencode(query), parts.fragment))


def iso_utc(value):
    return value.astimezone(UTC).isoformat() if value else None


def availability(row, at):
    if row['status'] != 'open' or row['moderation_status'] == 'archived':
        return 'archived'
    cutoff = row['submission_deadline'] or row['event_ends_at']
    if cutoff and datetime.fromisoformat(cutoff) <= at:
        return 'archived'
    if not cutoff and row['deadline']:
        try:
            if datetime.fromisoformat(row['deadline']).date() < at.date():
                return 'archived'
        except ValueError:
            pass
    if row['registration_opens_at'] and datetime.fromisoformat(row['registration_opens_at']) > at:
        return 'upcoming'
    if row['registration_deadline'] and datetime.fromisoformat(row['registration_deadline']) <= at:
        return 'registration_closed'
    if row['source'] == 'external' and not row['registration_deadline']:
        return 'check_source'
    return 'active'


def serialize_challenge(row, at, saved_ids, details):
    external = row['source'] == 'external'
    source = row['source_platform'] or ('External listing' if external else 'Cohertia')
    category = row['category'] or {'community': 'user_proposed', 'organisation': 'community_project',
                                  'platform': 'open_practice', 'external': 'external_hackathon'}[row['source']]
    verified = row['last_verified_at']
    warning = row['freshness_warning']
    if external and not verified:
        warning = 'This legacy link has no recorded source review.'
    elif verified and datetime.fromisoformat(verified) < at - timedelta(days=90):
        warning = warning or 'Source details were last checked more than 90 days ago.'
    official = jloads(row['official_skills_json'], [])
    suggested = jloads(row['inferred_skills_json'], [])
    if not row['metadata_id']:
        suggested = jloads(row['desired_skills_json'], [])
    profile_skills = details.get('skills', {})
    skills = {skill['name'].casefold() for skill in profile_skills.get('skills', [])}
    interests = {item.casefold() for key in ('domains', 'interests') for item in profile_skills.get(key, [])}
    learning = {item.casefold() for item in profile_skills.get('learning', [])}
    reasons = []
    overlap = [item for item in official if item.casefold() in skills]
    if overlap:
        reasons.append('Official skills you list: ' + ', '.join(overlap))
    inferred_overlap = [item for item in suggested if item.casefold() in skills]
    if inferred_overlap:
        reasons.append('Suggested skills you list: ' + ', '.join(inferred_overlap))
    if row['domain'].casefold() in interests:
        reasons.append('Matches your interest in ' + row['domain'])
    learning_matches = [item for item in official + suggested if item.casefold() in learning]
    if learning_matches:
        reasons.append('Matches your learning goals: ' + ', '.join(dict.fromkeys(learning_matches)))
    organiser = row['organizer'] if not external or row['metadata_id'] else None
    return {
        'id': row['id'], 'title': row['title'], 'domain': row['domain'], 'organiser': organiser,
        'summary': row['problem_statement'], 'category': category, 'source_platform': source,
        'native_event': row['source'] == 'organisation',
        'official_url': row['canonical_url'] or (row['external_url'] if external else None),
        'registration_url': row['registration_url'], 'format': row['event_format'] if row['format_known'] else None,
        'eligibility': row['eligibility'] or None,
        'published_at': row['published_at'], 'registration_opens_at': row['registration_opens_at'],
        'registration_deadline': row['registration_deadline'], 'submission_deadline': row['submission_deadline'],
        'event_ends_at': row['event_ends_at'], 'deadline': row['deadline'] or None,
        'team_min': row['team_size_min'] if row['metadata_id'] and row['team_size_min'] else None,
        'team_max': row['team_size_max'] if row['metadata_id'] and row['team_size_max'] else None,
        'prize': row['prize_pool'] or None, 'last_verified_at': verified, 'freshness_warning': warning,
        'official_skills': official, 'suggested_skills': suggested, 'status': availability(row, at),
        'saved': row['id'] in saved_ids, 'reasons': reasons,
    }
