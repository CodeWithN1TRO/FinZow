-- Expand once per refresh. All windows are ordered by time, then payment ID.
DROP VIEW IF EXISTS account_cohorts;
DROP VIEW IF EXISTS budget_tracking;
DROP VIEW IF EXISTS merchant_performance;
DROP VIEW IF EXISTS monthly_performance;
DROP VIEW IF EXISTS account_performance;
DROP TABLE IF EXISTS ledger;
CREATE TABLE ledger AS
WITH enriched AS (
  SELECT p.*, a.city, a.segment, m.category, m.merchant,
    substr(CAST(p.paid_at AS TEXT),1,7) AS period,
    CASE WHEN status='Approved' THEN 1 ELSE 0 END AS approved,
    CASE WHEN status='Approved' THEN amount_paise ELSE 0 END AS gross_paise,
    CAST(EXTRACT(EPOCH FROM p.paid_at) AS BIGINT) AS event_sec
  FROM payments p JOIN accounts a USING(account_id) JOIN merchants m USING(merchant_id)
), activity AS (
  SELECT *, event_sec - LAG(event_sec,3) OVER
    (PARTITION BY account_id ORDER BY paid_at,payment_id) AS fourth_gap_sec
  FROM enriched
), captured AS (
  SELECT payment_id, event_sec - LAG(event_sec) OVER
    (PARTITION BY account_id,merchant_id,amount_paise ORDER BY paid_at,payment_id) AS repeat_gap_sec,
    COUNT(*) OVER history AS prior_count, SUM(amount_paise) OVER history AS prior_total
  FROM enriched WHERE approved=1
  WINDOW history AS (PARTITION BY account_id,category ORDER BY paid_at,payment_id
                     ROWS BETWEEN 15 PRECEDING AND 1 PRECEDING)
), signals AS (
  SELECT a.*, gross_paise-refund_paise AS net_paise,
    prior_count, CAST(ROUND(1.0*prior_total/NULLIF(prior_count,0)) AS BIGINT) AS typical_paise,
    repeat_gap_sec,
    CASE WHEN repeat_gap_sec<=300 THEN 1 ELSE 0 END AS duplicate_flag,
    CASE WHEN prior_count>=5 AND amount_paise>=2500000
           AND amount_paise*prior_count>=4*prior_total THEN 1 ELSE 0 END AS spike_flag,
    CASE WHEN approved=1 AND fourth_gap_sec<=600 THEN 1 ELSE 0 END AS burst_flag
  FROM activity a LEFT JOIN captured c USING(payment_id)
)
SELECT *, CASE WHEN duplicate_flag+spike_flag+burst_flag>0 THEN 1 ELSE 0 END AS flagged,
       CASE WHEN duplicate_flag=1 THEN 'Possible duplicate'
            WHEN spike_flag=1 THEN 'Unusual amount'
            WHEN burst_flag=1 THEN 'Rapid attempts' ELSE 'None' END AS primary_reason
FROM signals;

CREATE UNIQUE INDEX ix_ledger_id ON ledger(payment_id);
CREATE INDEX ix_ledger_period ON ledger(period,category);
CREATE INDEX ix_ledger_account ON ledger(account_id,period);

CREATE VIEW monthly_performance AS
WITH base AS (
  SELECT period, COUNT(*) AS attempts, SUM(approved) AS approvals,
    COUNT(DISTINCT CASE WHEN approved=1 THEN account_id END) AS active_accounts,
    SUM(gross_paise) AS gross_paise, SUM(refund_paise) AS refund_paise,
    SUM(net_paise) AS net_paise, SUM(flagged) AS flagged,
    ROUND(100.0*SUM(approved)/COUNT(*),2) AS approval_pct
  FROM ledger GROUP BY period
), prior AS (
  SELECT *, LAG(net_paise) OVER(ORDER BY period) AS previous_paise
  FROM base
)
SELECT *, ROUND(100.0*(net_paise-previous_paise)/NULLIF(previous_paise,0),2) AS growth_pct
FROM prior;

CREATE VIEW merchant_performance AS
SELECT merchant_id, merchant, category, COUNT(*) AS attempts, SUM(approved) AS approvals,
  COUNT(DISTINCT CASE WHEN approved=1 THEN account_id END) AS customers,
  SUM(net_paise) AS net_paise, SUM(refund_paise) AS refund_paise, SUM(flagged) AS flagged,
  ROUND(100.0*SUM(approved)/COUNT(*),2) AS approval_pct,
  ROUND(100.0*SUM(refund_paise)/NULLIF(SUM(gross_paise),0),2) AS refund_pct,
  DENSE_RANK() OVER(ORDER BY SUM(net_paise) DESC) AS spend_rank
FROM ledger GROUP BY merchant_id,merchant,category;

CREATE VIEW account_performance AS
SELECT account_id,segment,city,MIN(period) AS cohort, MAX(paid_at) AS last_approval,
  COUNT(*) AS approvals,COUNT(DISTINCT period) AS active_months,
  SUM(net_paise) AS net_paise, SUM(flagged) AS flagged
FROM ledger WHERE approved=1 GROUP BY account_id,segment,city;

CREATE VIEW account_cohorts AS
WITH cohort_size AS (
  SELECT cohort,COUNT(*) AS cohort_accounts FROM account_performance GROUP BY cohort
)
SELECT a.cohort,l.period,c.cohort_accounts,COUNT(DISTINCT l.account_id) AS active_accounts,
 ROUND(100.0*COUNT(DISTINCT l.account_id)/c.cohort_accounts,2) AS retention_pct
FROM ledger l JOIN account_performance a USING(account_id) JOIN cohort_size c USING(cohort)
WHERE l.approved=1 GROUP BY a.cohort,l.period,c.cohort_accounts;

CREATE VIEW budget_tracking AS
SELECT b.period, b.category,b.budget_paise,COALESCE(SUM(l.net_paise),0) AS net_paise,
 COALESCE(SUM(l.net_paise),0)-b.budget_paise AS variance_paise,
 ROUND(100.0*COALESCE(SUM(l.net_paise),0)/b.budget_paise,2) AS used_pct
FROM budgets b LEFT JOIN ledger l ON l.period=b.period AND l.category=b.category
GROUP BY b.period,b.category,b.budget_paise;
