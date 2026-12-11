-- Feishu login identities. Run once against database langbot after the baseline.
-- Startup does not apply this file.
BEGIN;

CREATE TABLE feishu_identities (
	open_id VARCHAR(128) NOT NULL,
	union_id VARCHAR(128),
	tenant_key VARCHAR(64),
	account_uuid VARCHAR(36) NOT NULL,
	display_name VARCHAR(255),
	created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL,
	PRIMARY KEY (open_id),
	CONSTRAINT uq_feishu_identities_account UNIQUE (account_uuid),
	FOREIGN KEY(account_uuid) REFERENCES users (uuid) ON DELETE CASCADE
);

COMMIT;
