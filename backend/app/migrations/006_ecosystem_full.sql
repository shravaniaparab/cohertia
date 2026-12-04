-- Organisations, memberships, organiser verification, and partnership requests
CREATE TABLE IF NOT EXISTS organisations (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    kind TEXT NOT NULL CHECK(kind IN ('company','hackathon_organiser','university','research','community')),
    website TEXT NOT NULL,
    official_email TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    verification_status TEXT NOT NULL DEFAULT 'pending' CHECK(verification_status IN ('pending','approved','declined')),
    partnership_status TEXT NOT NULL DEFAULT 'none' CHECK(partnership_status IN ('none','requested','approved','declined')),
    verified_by TEXT REFERENCES accounts(user_id) ON DELETE SET NULL,
    verified_at TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS organisation_members (
    org_id TEXT NOT NULL REFERENCES organisations(id) ON DELETE CASCADE,
    user_id TEXT NOT NULL REFERENCES accounts(user_id) ON DELETE CASCADE,
    role TEXT NOT NULL CHECK(role IN ('owner','recruiter','organiser','judge')),
    joined_at TEXT NOT NULL,
    PRIMARY KEY(org_id, user_id)
);

CREATE TABLE IF NOT EXISTS organiser_requests (
    user_id TEXT PRIMARY KEY REFERENCES accounts(user_id) ON DELETE CASCADE,
    organisation TEXT NOT NULL,
    website TEXT NOT NULL,
    official_email TEXT NOT NULL,
    representative_name TEXT NOT NULL,
    representative_role TEXT NOT NULL,
    description TEXT NOT NULL,
    previous_experience TEXT NOT NULL DEFAULT '',
    verification_evidence TEXT NOT NULL,
    requested_at TEXT NOT NULL,
    reviewed_at TEXT,
    reviewed_by TEXT REFERENCES accounts(user_id) ON DELETE SET NULL,
    review_notes TEXT
);

CREATE TABLE IF NOT EXISTS partnership_requests (
    id TEXT PRIMARY KEY,
    user_id TEXT REFERENCES accounts(user_id) ON DELETE SET NULL,
    organisation_name TEXT NOT NULL,
    website TEXT NOT NULL,
    contact_name TEXT NOT NULL,
    contact_email TEXT NOT NULL,
    event_scale TEXT NOT NULL DEFAULT '',
    goals TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','approved','declined')),
    reviewed_by TEXT REFERENCES accounts(user_id) ON DELETE SET NULL,
    reviewed_at TEXT,
    review_notes TEXT,
    created_at TEXT NOT NULL
);

-- External challenge sources, ingestion runs, enriched metadata, saved challenges, moderation reports
CREATE TABLE IF NOT EXISTS challenge_sources (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    adapter_type TEXT NOT NULL CHECK(adapter_type IN ('devpost_public','github_topics','curated_submission','partner_native')),
    base_url TEXT NOT NULL,
    enabled INTEGER NOT NULL DEFAULT 1,
    last_synced_at TEXT,
    last_status TEXT NOT NULL DEFAULT 'never_synced',
    last_error TEXT,
    records_count INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS ingestion_runs (
    id TEXT PRIMARY KEY,
    source_id TEXT NOT NULL REFERENCES challenge_sources(id) ON DELETE CASCADE,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    status TEXT NOT NULL CHECK(status IN ('running','succeeded','partial','failed')),
    fetched_count INTEGER NOT NULL DEFAULT 0,
    created_count INTEGER NOT NULL DEFAULT 0,
    updated_count INTEGER NOT NULL DEFAULT 0,
    expired_count INTEGER NOT NULL DEFAULT 0,
    error_message TEXT
);

CREATE TABLE IF NOT EXISTS hackathon_metadata (
    hackathon_id TEXT PRIMARY KEY REFERENCES hackathons(id) ON DELETE CASCADE,
    source_platform TEXT NOT NULL DEFAULT 'Cohertia',
    source_id TEXT REFERENCES challenge_sources(id) ON DELETE SET NULL,
    external_id TEXT,
    canonical_url TEXT,
    registration_url TEXT,
    category TEXT NOT NULL DEFAULT 'community_project' CHECK(category IN ('external_hackathon','partner_hackathon','open_practice','community_project','user_proposed')),
    event_format TEXT NOT NULL DEFAULT 'online' CHECK(event_format IN ('online','in_person','hybrid')),
    eligibility TEXT NOT NULL DEFAULT 'Open to all eligible builders',
    published_at TEXT,
    registration_deadline TEXT,
    submission_deadline TEXT,
    inferred_skills_json TEXT NOT NULL DEFAULT '[]',
    official_skills_json TEXT NOT NULL DEFAULT '[]',
    last_verified_at TEXT,
    freshness_warning TEXT,
    moderation_status TEXT NOT NULL DEFAULT 'approved' CHECK(moderation_status IN ('pending_review','approved','rejected','archived')),
    duplicate_of_id TEXT REFERENCES hackathons(id) ON DELETE SET NULL,
    org_id TEXT REFERENCES organisations(id) ON DELETE SET NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS hackathon_source_ext_idx ON hackathon_metadata(source_platform, external_id) WHERE external_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS saved_challenges (
    user_id TEXT NOT NULL REFERENCES accounts(user_id) ON DELETE CASCADE,
    hackathon_id TEXT NOT NULL REFERENCES hackathons(id) ON DELETE CASCADE,
    saved_at TEXT NOT NULL,
    PRIMARY KEY(user_id, hackathon_id)
);

CREATE TABLE IF NOT EXISTS content_reports (
    id TEXT PRIMARY KEY,
    reporter_id TEXT NOT NULL REFERENCES accounts(user_id) ON DELETE CASCADE,
    target_type TEXT NOT NULL CHECK(target_type IN ('challenge','opportunity','evidence','team')),
    target_id TEXT NOT NULL,
    reason TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open','resolved','dismissed')),
    reviewer_id TEXT REFERENCES accounts(user_id) ON DELETE SET NULL,
    resolution_notes TEXT,
    created_at TEXT NOT NULL,
    resolved_at TEXT
);

-- Challenge-first matching extensions
ALTER TABLE team_proposals ADD COLUMN hackathon_id TEXT REFERENCES hackathons(id) ON DELETE SET NULL;

CREATE TABLE IF NOT EXISTS challenge_matching_requests (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES accounts(user_id) ON DELETE CASCADE,
    hackathon_id TEXT NOT NULL REFERENCES hackathons(id) ON DELETE CASCADE,
    desired_team_size INTEGER NOT NULL CHECK(desired_team_size BETWEEN 2 AND 6),
    notes TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active','matched','cancelled')),
    created_at TEXT NOT NULL
);

-- Organiser portal: problem statements, registrations, judges, evaluations, announcements
CREATE TABLE IF NOT EXISTS event_problem_statements (
    id TEXT PRIMARY KEY,
    hackathon_id TEXT NOT NULL REFERENCES hackathons(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    summary TEXT NOT NULL,
    required_skills_json TEXT NOT NULL DEFAULT '[]',
    required_tracks_json TEXT NOT NULL DEFAULT '[]',
    sponsor TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS event_registrations (
    id TEXT PRIMARY KEY,
    hackathon_id TEXT NOT NULL REFERENCES hackathons(id) ON DELETE CASCADE,
    user_id TEXT REFERENCES accounts(user_id) ON DELETE CASCADE,
    team_id TEXT REFERENCES teams(id) ON DELETE CASCADE,
    problem_statement_id TEXT REFERENCES event_problem_statements(id) ON DELETE SET NULL,
    status TEXT NOT NULL DEFAULT 'registered' CHECK(status IN ('registered','withdrawn','completed')),
    achievement TEXT,
    registered_at TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS event_reg_user_idx ON event_registrations(hackathon_id, user_id) WHERE user_id IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS event_reg_team_idx ON event_registrations(hackathon_id, team_id) WHERE team_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS event_judges (
    hackathon_id TEXT NOT NULL REFERENCES hackathons(id) ON DELETE CASCADE,
    user_id TEXT NOT NULL REFERENCES accounts(user_id) ON DELETE CASCADE,
    assigned_by TEXT REFERENCES accounts(user_id) ON DELETE SET NULL,
    assigned_at TEXT NOT NULL,
    PRIMARY KEY(hackathon_id, user_id)
);

CREATE TABLE IF NOT EXISTS submission_evaluations (
    id TEXT PRIMARY KEY,
    submission_id TEXT NOT NULL REFERENCES project_submissions(id) ON DELETE CASCADE,
    hackathon_id TEXT NOT NULL REFERENCES hackathons(id) ON DELETE CASCADE,
    judge_id TEXT NOT NULL REFERENCES accounts(user_id) ON DELETE CASCADE,
    innovation_score INTEGER NOT NULL CHECK(innovation_score BETWEEN 1 AND 10),
    execution_score INTEGER NOT NULL CHECK(execution_score BETWEEN 1 AND 10),
    impact_score INTEGER NOT NULL CHECK(impact_score BETWEEN 1 AND 10),
    comments TEXT NOT NULL,
    award_label TEXT,
    evaluated_at TEXT NOT NULL,
    UNIQUE(submission_id, judge_id)
);

CREATE TABLE IF NOT EXISTS event_announcements (
    id TEXT PRIMARY KEY,
    hackathon_id TEXT NOT NULL REFERENCES hackathons(id) ON DELETE CASCADE,
    author_id TEXT NOT NULL REFERENCES accounts(user_id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    created_at TEXT NOT NULL
);

-- Recruiter shortlists, pipeline, individual proposals, and direct messages
CREATE TABLE IF NOT EXISTS recruiter_shortlists (
    id TEXT PRIMARY KEY,
    recruiter_id TEXT NOT NULL REFERENCES accounts(user_id) ON DELETE CASCADE,
    target_type TEXT NOT NULL CHECK(target_type IN ('candidate','team')),
    target_id TEXT NOT NULL,
    stage TEXT NOT NULL DEFAULT 'shortlisted' CHECK(stage IN ('shortlisted','contacted','interviewing','offer_extended','hired','archived')),
    notes TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(recruiter_id, target_type, target_id)
);

CREATE TABLE IF NOT EXISTS individual_offers (
    id TEXT PRIMARY KEY,
    publisher_id TEXT NOT NULL REFERENCES accounts(user_id) ON DELETE CASCADE,
    candidate_id TEXT NOT NULL REFERENCES accounts(user_id) ON DELETE CASCADE,
    opportunity_id TEXT REFERENCES opportunities(id) ON DELETE SET NULL,
    org_name TEXT NOT NULL,
    title TEXT NOT NULL,
    compensation TEXT NOT NULL DEFAULT '',
    message TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','accepted','declined','withdrawn')),
    created_at TEXT NOT NULL,
    responded_at TEXT
);

CREATE TABLE IF NOT EXISTS direct_messages (
    id TEXT PRIMARY KEY,
    sender_id TEXT NOT NULL REFERENCES accounts(user_id) ON DELETE CASCADE,
    recipient_id TEXT NOT NULL REFERENCES accounts(user_id) ON DELETE CASCADE,
    context_type TEXT NOT NULL DEFAULT 'general',
    context_id TEXT,
    content TEXT NOT NULL,
    read_at TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS dm_pair_idx ON direct_messages(sender_id, recipient_id, created_at);
CREATE INDEX IF NOT EXISTS dm_recipient_idx ON direct_messages(recipient_id, read_at);
