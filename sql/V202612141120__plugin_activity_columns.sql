-- Columns added upstream after the baseline. Run once against database langbot.
-- Startup does not apply this file.
BEGIN;

ALTER TABLE workspaces
	ADD COLUMN IF NOT EXISTS plugin_activity_observed_since TIMESTAMP WITHOUT TIME ZONE;

UPDATE workspaces
SET plugin_activity_observed_since = created_at
WHERE plugin_activity_observed_since IS NULL;

ALTER TABLE plugin_settings
	ADD COLUMN IF NOT EXISTS tombstoned_at TIMESTAMP WITHOUT TIME ZONE;

ALTER TABLE plugin_settings
	ADD COLUMN IF NOT EXISTS tombstone_reason VARCHAR(64);

ALTER TABLE plugin_settings
	ADD COLUMN IF NOT EXISTS tombstone_idle_days INTEGER;

ALTER TABLE workspace_operation_logs DROP CONSTRAINT IF EXISTS ck_workspace_operation_logs_outcome;

ALTER TABLE workspace_operation_logs
	ADD CONSTRAINT ck_workspace_operation_logs_outcome
	CHECK (outcome IN ('ok', 'denied', 'error', 'unknown'));

COMMIT;
