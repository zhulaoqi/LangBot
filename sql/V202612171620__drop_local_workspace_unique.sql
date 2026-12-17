-- Allow more than one local workspace on one LangBot instance.
-- Run once against database langbot. Startup does not apply this file.
BEGIN;

DROP INDEX IF EXISTS uq_workspaces_local_instance;

COMMIT;
