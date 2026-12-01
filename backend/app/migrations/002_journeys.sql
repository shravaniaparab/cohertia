CREATE TABLE IF NOT EXISTS matching_pool (
    user_id TEXT PRIMARY KEY REFERENCES accounts(user_id) ON DELETE CASCADE,
    team_size INTEGER NOT NULL CHECK(team_size BETWEEN 2 AND 6),
    joined_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS team_proposals (
    id TEXT PRIMARY KEY,
    creator_id TEXT REFERENCES accounts(user_id) ON DELETE SET NULL,
    existing_team_id TEXT REFERENCES teams(id) ON DELETE CASCADE,
    team_id TEXT REFERENCES teams(id) ON DELETE SET NULL,
    rationale_json TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('pending','formed','declined','cancelled','expired')),
    created_at TEXT NOT NULL,
    expires_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS proposal_members (
    proposal_id TEXT NOT NULL REFERENCES team_proposals(id) ON DELETE CASCADE,
    user_id TEXT NOT NULL REFERENCES accounts(user_id) ON DELETE CASCADE,
    role TEXT NOT NULL,
    decision TEXT NOT NULL CHECK(decision IN ('pending','accepted','declined')),
    PRIMARY KEY (proposal_id,user_id)
);
CREATE INDEX IF NOT EXISTS proposal_member_user ON proposal_members(user_id);
CREATE INDEX IF NOT EXISTS team_member_user ON team_members(user_id);
CREATE TABLE IF NOT EXISTS notifications (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES accounts(user_id) ON DELETE CASCADE,
    kind TEXT NOT NULL,
    message TEXT NOT NULL,
    created_at TEXT NOT NULL,
    read_at TEXT
);
CREATE INDEX IF NOT EXISTS notifications_user ON notifications(user_id,created_at);
CREATE TABLE IF NOT EXISTS recruiter_requests (
    user_id TEXT PRIMARY KEY REFERENCES accounts(user_id) ON DELETE CASCADE,
    organisation TEXT NOT NULL,
    website TEXT NOT NULL,
    justification TEXT NOT NULL,
    requested_at TEXT NOT NULL,
    reviewed_at TEXT,
    reviewed_by TEXT REFERENCES accounts(user_id) ON DELETE SET NULL
);
CREATE TABLE IF NOT EXISTS published_opportunities (
    opportunity_id TEXT PRIMARY KEY REFERENCES opportunities(id) ON DELETE CASCADE,
    publisher_id TEXT NOT NULL REFERENCES accounts(user_id) ON DELETE CASCADE,
    application_url TEXT NOT NULL,
    eligibility TEXT NOT NULL,
    source TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS published_challenges (
    hackathon_id TEXT PRIMARY KEY REFERENCES hackathons(id) ON DELETE CASCADE,
    publisher_id TEXT REFERENCES accounts(user_id) ON DELETE SET NULL,
    source TEXT NOT NULL CHECK(source IN ('community','platform','organisation','external','ai_generated'))
);
CREATE TABLE IF NOT EXISTS project_activity (
    id TEXT PRIMARY KEY,
    team_id TEXT NOT NULL REFERENCES teams(id) ON DELETE CASCADE,
    user_id TEXT REFERENCES accounts(user_id) ON DELETE SET NULL,
    kind TEXT NOT NULL,
    title TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS project_uploads (
    id TEXT PRIMARY KEY,
    team_id TEXT NOT NULL REFERENCES teams(id) ON DELETE CASCADE,
    user_id TEXT REFERENCES accounts(user_id) ON DELETE SET NULL,
    filename TEXT NOT NULL,
    content BLOB NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS evidence_records (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES accounts(user_id) ON DELETE CASCADE,
    skill_name TEXT NOT NULL,
    source TEXT NOT NULL CHECK(source IN ('artifact','assessment','project','peer_review','github')),
    title TEXT NOT NULL,
    reference TEXT,
    limitations TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('submitted','supported','assessment_verified','project_demonstrated','withdrawn')),
    created_at TEXT NOT NULL,
    reviewed_at TEXT,
    reviewed_by TEXT REFERENCES accounts(user_id) ON DELETE SET NULL,
    review_notes TEXT
);
CREATE TABLE IF NOT EXISTS evidence_disputes (
    id TEXT PRIMARY KEY,
    evidence_id TEXT NOT NULL REFERENCES evidence_records(id) ON DELETE CASCADE,
    user_id TEXT NOT NULL REFERENCES accounts(user_id) ON DELETE CASCADE,
    reason TEXT NOT NULL,
    created_at TEXT NOT NULL,
    resolved_at TEXT,
    resolution TEXT,
    reviewer_id TEXT REFERENCES accounts(user_id) ON DELETE SET NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS open_evidence_dispute ON evidence_disputes(evidence_id) WHERE resolved_at IS NULL;
