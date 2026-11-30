CREATE TABLE IF NOT EXISTS submission_participants (
    submission_id TEXT NOT NULL REFERENCES project_submissions(id) ON DELETE CASCADE,
    user_id TEXT NOT NULL REFERENCES accounts(user_id) ON DELETE CASCADE,
    PRIMARY KEY (submission_id,user_id)
);
CREATE INDEX IF NOT EXISTS submission_participants_user ON submission_participants(user_id);
CREATE TABLE IF NOT EXISTS evidence_provenance (
    evidence_id TEXT PRIMARY KEY REFERENCES evidence_records(id) ON DELETE CASCADE,
    record_id TEXT NOT NULL,
    record_date TEXT NOT NULL,
    summary TEXT NOT NULL
);
