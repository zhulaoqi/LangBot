-- Local marketplace install counts. Run once against database langbot.
-- Startup does not apply this file.
BEGIN;

CREATE TABLE IF NOT EXISTS marketplace_extension_install (
    extension_type VARCHAR(32) NOT NULL,
    author VARCHAR(255) NOT NULL,
    name VARCHAR(255) NOT NULL,
    install_count INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (extension_type, author, name)
);

COMMIT;
