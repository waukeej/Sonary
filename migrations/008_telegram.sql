BEGIN;

ALTER TABLE security_challenges DROP CONSTRAINT security_challenges_method_check;
ALTER TABLE security_challenges ADD CONSTRAINT security_challenges_method_check
    CHECK (method IN ('email', 'totp', 'telegram'));

-- A pending link and a connected account occupy the same per-user slot.
CREATE TABLE telegram_connections (
    user_id integer PRIMARY KEY REFERENCES user_security(user_id) ON DELETE CASCADE,
    telegram_id bigint UNIQUE CHECK (telegram_id > 0),
    telegram_username text,
    telegram_first_name text,
    linked_at timestamptz,
    token_hash text UNIQUE,
    issued_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    expires_at timestamptz,
    language text CHECK (language IN ('ru', 'en')),
    security_notifications_enabled boolean NOT NULL DEFAULT true,
    notifications_enabled boolean NOT NULL DEFAULT true,
    two_factor_enabled boolean NOT NULL DEFAULT false,
    last_sent_at timestamptz,
    CHECK ((telegram_id IS NULL AND linked_at IS NULL AND NOT two_factor_enabled
            AND token_hash IS NOT NULL AND expires_at IS NOT NULL)
        OR (telegram_id IS NOT NULL AND linked_at IS NOT NULL
            AND token_hash IS NULL AND expires_at IS NULL))
);

COMMIT;
