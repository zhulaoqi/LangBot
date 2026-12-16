-- Knowledge-base vectors in the business database. Run once against database langbot.
-- Startup does not apply this file. PostgreSQL must already provide the vector extension.
BEGIN;

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS langbot_vectors (
    workspace_uuid VARCHAR(36) NOT NULL,
    knowledge_base_uuid VARCHAR(255) NOT NULL,
    vector_id VARCHAR(255) NOT NULL,
    embedding_dimension INTEGER NOT NULL,
    embedding vector NOT NULL,
    text TEXT,
    file_id VARCHAR(255),
    chunk_uuid VARCHAR(255),
    CONSTRAINT pk_langbot_vectors PRIMARY KEY (workspace_uuid, knowledge_base_uuid, vector_id),
    CONSTRAINT fk_langbot_vectors_workspace_kb
        FOREIGN KEY (workspace_uuid, knowledge_base_uuid)
        REFERENCES knowledge_bases (workspace_uuid, uuid)
        ON DELETE CASCADE,
    CONSTRAINT ck_langbot_vectors_embedding_dimension
        CHECK (vector_dims(embedding) = embedding_dimension),
    CONSTRAINT ck_langbot_vectors_embedding_dimension_enabled
        CHECK (embedding_dimension IN (384, 512, 768, 1024, 1536, 2048, 3072))
);

CREATE INDEX IF NOT EXISTS ix_langbot_vectors_workspace_kb_file
    ON langbot_vectors (workspace_uuid, knowledge_base_uuid, file_id);
CREATE INDEX IF NOT EXISTS ix_langbot_vectors_workspace_kb_chunk
    ON langbot_vectors (workspace_uuid, knowledge_base_uuid, chunk_uuid);

CREATE INDEX IF NOT EXISTS ix_langbot_vectors_hnsw_cosine_384
    ON langbot_vectors USING hnsw ((embedding::vector(384)) vector_cosine_ops)
    WHERE embedding_dimension = 384;
CREATE INDEX IF NOT EXISTS ix_langbot_vectors_hnsw_cosine_512
    ON langbot_vectors USING hnsw ((embedding::vector(512)) vector_cosine_ops)
    WHERE embedding_dimension = 512;
CREATE INDEX IF NOT EXISTS ix_langbot_vectors_hnsw_cosine_768
    ON langbot_vectors USING hnsw ((embedding::vector(768)) vector_cosine_ops)
    WHERE embedding_dimension = 768;
CREATE INDEX IF NOT EXISTS ix_langbot_vectors_hnsw_cosine_1024
    ON langbot_vectors USING hnsw ((embedding::vector(1024)) vector_cosine_ops)
    WHERE embedding_dimension = 1024;
CREATE INDEX IF NOT EXISTS ix_langbot_vectors_hnsw_cosine_1536
    ON langbot_vectors USING hnsw ((embedding::vector(1536)) vector_cosine_ops)
    WHERE embedding_dimension = 1536;
CREATE INDEX IF NOT EXISTS ix_langbot_vectors_hnsw_cosine_2048
    ON langbot_vectors USING hnsw ((embedding::halfvec(2048)) halfvec_cosine_ops)
    WHERE embedding_dimension = 2048;
CREATE INDEX IF NOT EXISTS ix_langbot_vectors_hnsw_cosine_3072
    ON langbot_vectors USING hnsw ((embedding::halfvec(3072)) halfvec_cosine_ops)
    WHERE embedding_dimension = 3072;

ALTER TABLE langbot_vectors ENABLE ROW LEVEL SECURITY;
ALTER TABLE langbot_vectors FORCE ROW LEVEL SECURITY;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_policy
        WHERE polrelid = 'langbot_vectors'::regclass
          AND polname = 'langbot_workspace_isolation'
    ) THEN
        CREATE POLICY langbot_workspace_isolation
            ON langbot_vectors
            AS PERMISSIVE
            FOR ALL
            TO PUBLIC
            USING (workspace_uuid::text = NULLIF(current_setting('langbot.workspace_uuid', true), ''))
            WITH CHECK (workspace_uuid::text = NULLIF(current_setting('langbot.workspace_uuid', true), ''));
    END IF;
END $$;

COMMIT;
