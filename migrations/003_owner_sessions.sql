CREATE TABLE IF NOT EXISTS owner_sessions (
  token_hash VARCHAR(64) PRIMARY KEY,
  expires_at BIGINT NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_owner_sessions_expires_at ON owner_sessions (expires_at);
