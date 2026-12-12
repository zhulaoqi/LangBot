-- PostgreSQL helper used when reading stored resource URLs.
-- The baseline script creates tables only. Run once against database langbot.
-- Startup does not apply this file.
BEGIN;

CREATE OR REPLACE FUNCTION public.langbot_expand_resource_urls(payload text)
RETURNS text
LANGUAGE plpgsql
STABLE
SECURITY INVOKER
SET search_path = public, pg_temp
AS $$
DECLARE
    token text;
    identity text;
    target text;
    parent text;
    result text := payload;
    visited text[];
BEGIN
    IF payload IS NULL OR position('langbot-resource://' in payload) = 0 THEN
        RETURN payload;
    END IF;
    FOR token IN
        SELECT DISTINCT m[1]
        FROM regexp_matches(payload, 'langbot-resource://([a-f0-9-]{36})', 'g') AS m
    LOOP
        identity := token;
        visited := ARRAY[]::text[];
        LOOP
            IF identity = ANY(visited) THEN
                RAISE EXCEPTION 'Cyclic resource URL reference';
            END IF;
            visited := array_append(visited, identity);
            SELECT url, canonical_id INTO target, parent
            FROM resource_urls
            WHERE id = identity;
            IF NOT FOUND THEN
                RAISE EXCEPTION 'Missing resource URL';
            END IF;
            EXIT WHEN parent IS NULL;
            identity := parent;
        END LOOP;
        result := replace(
            result,
            'langbot-resource://' || token,
            substr(to_json(target)::text, 2, length(to_json(target)::text) - 2)
        );
    END LOOP;
    RETURN result;
END $$;

COMMIT;
