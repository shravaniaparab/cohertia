CREATE TABLE IF NOT EXISTS organisation_team_offers (
    id TEXT PRIMARY KEY REFERENCES team_recruitment_offers(id) ON DELETE CASCADE,
    publisher_id TEXT NOT NULL REFERENCES accounts(user_id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS team_offer_decisions (
    offer_id TEXT NOT NULL REFERENCES organisation_team_offers(id) ON DELETE CASCADE,
    user_id TEXT NOT NULL REFERENCES accounts(user_id) ON DELETE CASCADE,
    decision TEXT NOT NULL DEFAULT 'pending' CHECK(decision IN ('pending','accepted','declined')),
    PRIMARY KEY(offer_id,user_id)
);
