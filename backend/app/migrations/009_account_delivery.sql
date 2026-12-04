ALTER TABLE auth_tokens ADD COLUMN email TEXT;
ALTER TABLE auth_sessions ADD COLUMN session_id TEXT;
ALTER TABLE auth_sessions ADD COLUMN created_at INTEGER;
UPDATE auth_sessions SET session_id=lower(hex(randomblob(16))),created_at=hard_expires_at-2592000;
CREATE UNIQUE INDEX auth_public_session_id ON auth_sessions(session_id);

CREATE TABLE notification_preferences (
    user_id TEXT PRIMARY KEY REFERENCES accounts(user_id) ON DELETE CASCADE,
    collaboration INTEGER NOT NULL DEFAULT 0 CHECK(collaboration IN (0,1)),
    recruitment INTEGER NOT NULL DEFAULT 0 CHECK(recruitment IN (0,1)),
    deadlines INTEGER NOT NULL DEFAULT 0 CHECK(deadlines IN (0,1))
);

CREATE TABLE mail_outbox (
    id TEXT PRIMARY KEY,
    user_id TEXT REFERENCES accounts(user_id) ON DELETE CASCADE,
    recipient TEXT,
    kind TEXT NOT NULL,
    message TEXT NOT NULL,
    destination TEXT NOT NULL,
    preference TEXT CHECK(preference IN ('collaboration','recruitment','deadlines')),
    available_at INTEGER NOT NULL,
    expires_at INTEGER NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    CHECK((user_id IS NULL) <> (recipient IS NULL))
);
CREATE INDEX mail_outbox_ready ON mail_outbox(available_at);
CREATE TABLE mail_attempts (
    id INTEGER PRIMARY KEY,
    kind TEXT NOT NULL,
    outcome TEXT NOT NULL CHECK(outcome IN ('accepted','temporary','rejected','unconfigured','unconfirmed')),
    attempted_at INTEGER NOT NULL
);
CREATE INDEX mail_attempts_retention ON mail_attempts(attempted_at);

CREATE TABLE challenge_deadline_mail (
    user_id TEXT NOT NULL REFERENCES accounts(user_id) ON DELETE CASCADE,
    hackathon_id TEXT NOT NULL REFERENCES hackathons(id) ON DELETE CASCADE,
    deadline TEXT NOT NULL,
    PRIMARY KEY(user_id,hackathon_id,deadline)
);
