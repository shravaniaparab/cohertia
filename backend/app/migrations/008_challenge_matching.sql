CREATE UNIQUE INDEX IF NOT EXISTS active_challenge_interest_idx ON challenge_matching_requests(user_id,hackathon_id) WHERE status='active';
