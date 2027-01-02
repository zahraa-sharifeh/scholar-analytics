CREATE TABLE IF NOT EXISTS write_rate_limits (
  bucket_key VARCHAR(128) PRIMARY KEY,
  window_start BIGINT NOT NULL,
  hit_count INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS ix_write_rate_limits_window_start ON write_rate_limits (window_start);
