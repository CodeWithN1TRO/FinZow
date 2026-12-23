-- The loader sets search_path to finzow on PostgreSQL. Integer money is in paise.
CREATE TABLE IF NOT EXISTS accounts (
 account_id INTEGER PRIMARY KEY CHECK(account_id>0),
 segment TEXT NOT NULL, city TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS merchants (
 merchant_id INTEGER PRIMARY KEY CHECK(merchant_id>0),
 merchant TEXT NOT NULL UNIQUE, category TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS budgets (
 period TEXT NOT NULL, category TEXT NOT NULL,
 budget_paise BIGINT NOT NULL CHECK(budget_paise>0), PRIMARY KEY(period, category)
);
CREATE TABLE IF NOT EXISTS payments (
 payment_id INTEGER PRIMARY KEY CHECK(payment_id>0),
 paid_at TIMESTAMP NOT NULL,
 account_id INTEGER NOT NULL REFERENCES accounts(account_id),
 merchant_id INTEGER NOT NULL REFERENCES merchants(merchant_id),
 method TEXT NOT NULL,
 amount_paise BIGINT NOT NULL CHECK(amount_paise>0),
 status TEXT NOT NULL CHECK(status IN ('Approved','Declined')),
 refund_paise BIGINT NOT NULL CHECK(refund_paise BETWEEN 0 AND amount_paise),
 CHECK(status = 'Approved' OR refund_paise=0)
);
CREATE INDEX IF NOT EXISTS ix_paid_at ON payments(paid_at);
CREATE INDEX IF NOT EXISTS ix_account_time ON payments(account_id, paid_at, payment_id);
CREATE INDEX IF NOT EXISTS ix_merchant ON payments(merchant_id);
