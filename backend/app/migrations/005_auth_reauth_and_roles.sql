ALTER TABLE oauth_states ADD COLUMN intent TEXT NOT NULL DEFAULT '';
ALTER TABLE accounts ADD COLUMN organiser_status TEXT NOT NULL DEFAULT 'none' CHECK(organiser_status IN ('none','pending','approved','declined'));
ALTER TABLE profile_details ADD COLUMN account_category TEXT NOT NULL DEFAULT 'builder' CHECK(account_category IN ('builder','recruiter','organiser'));
ALTER TABLE profile_details ADD COLUMN active_workspace TEXT NOT NULL DEFAULT 'builder' CHECK(active_workspace IN ('builder','recruiter','organiser','reviewer'));
