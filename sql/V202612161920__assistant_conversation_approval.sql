-- Assistant conversation columns added upstream after the baseline.
-- Run once against database langbot. Startup does not apply this file.
BEGIN;

ALTER TABLE assistant_conversations
    ADD COLUMN IF NOT EXISTS approval_mode VARCHAR(20) NOT NULL DEFAULT 'pre_approval';

ALTER TABLE assistant_conversations
    ADD COLUMN IF NOT EXISTS checkpoint_plan JSON;

ALTER TABLE assistant_conversations
    ADD COLUMN IF NOT EXISTS checkpoint_reason VARCHAR(40);

COMMIT;
