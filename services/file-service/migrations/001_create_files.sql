
BEGIN;

CREATE TABLE IF NOT EXISTS files (
    file_id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    filename TEXT NOT NULL,

    purpose TEXT NOT NULL
        CHECK (purpose IN ('training', 'image')),

    media_type TEXT NOT NULL,

    size_bytes BIGINT NOT NULL
        CHECK (size_bytes > 0),

    storage_path TEXT NOT NULL UNIQUE,

    sha256 TEXT NOT NULL
        CHECK (sha256 ~ '^[0-9a-f]{64}$'),

    status TEXT NOT NULL DEFAULT 'ready'
        CHECK (status IN ('ready')),

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT valid_purpose_media_type CHECK (
        (purpose = 'training'
            AND media_type = 'application/json')
        OR
        (purpose = 'image'
            AND media_type = 'image/jpeg')
    )
);

CREATE INDEX IF NOT EXISTS idx_files_owner_id
    ON files (owner_id);

COMMIT;
