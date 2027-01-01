ALTER TABLE broadcast_catalog
    ADD COLUMN IF NOT EXISTS final_like_count INT UNSIGNED NOT NULL DEFAULT 0 AFTER ended_at;
