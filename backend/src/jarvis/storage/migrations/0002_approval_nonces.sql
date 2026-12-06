-- Single-use nonce storage for approval tokens.
-- A consumed nonce can never be inserted twice, which makes replay detectable at the database layer.

CREATE TABLE IF NOT EXISTS approval_nonces (
    nonce TEXT PRIMARY KEY,
    approval_id TEXT NOT NULL,
    token_id TEXT NOT NULL,
    used_at TEXT NOT NULL,
    expires_at INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_nonces_expiry ON approval_nonces(expires_at);
