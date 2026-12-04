ALTER TABLE hackathon_metadata ADD COLUMN registration_opens_at TEXT;
ALTER TABLE hackathon_metadata ADD COLUMN event_ends_at TEXT;
ALTER TABLE hackathon_metadata ADD COLUMN format_known INTEGER NOT NULL DEFAULT 1 CHECK(format_known IN (0,1));
CREATE UNIQUE INDEX IF NOT EXISTS external_challenge_canonical_idx ON hackathon_metadata(canonical_url) WHERE canonical_url IS NOT NULL AND category='external_hackathon';

CREATE TABLE IF NOT EXISTS challenge_submissions (
    id TEXT PRIMARY KEY,
    submitter_id TEXT REFERENCES accounts(user_id) ON DELETE SET NULL,
    canonical_url TEXT NOT NULL,
    record_json TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','approved','declined')),
    submitted_at TEXT NOT NULL,
    reviewed_at TEXT,
    reviewed_by TEXT REFERENCES accounts(user_id) ON DELETE SET NULL,
    review_notes TEXT,
    hackathon_id TEXT REFERENCES hackathons(id) ON DELETE SET NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS pending_challenge_url_idx ON challenge_submissions(canonical_url) WHERE status='pending';
