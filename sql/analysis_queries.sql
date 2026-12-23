-- On PostgreSQL, run SET search_path TO finzow first.
-- Run the statements independently or together on a refreshed snapshot.

-- 1. Did spending increase because of more approvals or larger tickets?
SELECT period, attempts, approvals, active_accounts, approval_pct,
       ROUND(net_paise / 100.0,2) AS net_inr,
       ROUND(net_paise / NULLIF(100.0 * approvals,0),2) AS mean_net_ticket_inr,
       growth_pct
FROM monthly_performance ORDER BY period;

-- 2. Which merchants account for most of the portfolio?
SELECT spend_rank, merchant, category, attempts, approval_pct, refund_pct,
       ROUND(net_paise / 100.0,2) AS net_inr,
       ROUND(100.0 * SUM(net_paise) OVER (ORDER BY net_paise DESC,merchant
          ROWS UNBOUNDED PRECEDING) / NULLIF(SUM(net_paise) OVER (),0),2) AS cumulative_share_pct
FROM merchant_performance ORDER BY net_paise DESC, merchant LIMIT 10;

-- 3. Identify where the latest month's plan is exceeded.
SELECT category, ROUND(budget_paise / 100.0,2) AS plan_inr,
       ROUND(net_paise / 100.0,2) AS actual_inr,
       ROUND(variance_paise / 100.0,2) AS over_budget_inr, used_pct
FROM budget_tracking
WHERE period=(SELECT MAX(period) FROM monthly_performance) AND variance_paise>0
ORDER BY variance_paise DESC;

-- 4. Which payment methods see the most declines?
SELECT method,COUNT(*) AS attempts, COUNT(*)-SUM(approved) AS declines,
       ROUND(100.0*(COUNT(*)-SUM(approved))/COUNT(*),2) AS decline_pct
FROM ledger GROUP BY method ORDER BY decline_pct DESC;

-- 5. Cohort retention for the most recent observation month, including zero returns.
WITH cohorts AS (
 SELECT cohort,COUNT(*) AS members FROM account_performance GROUP BY cohort
)
SELECT c.cohort,c.members,COALESCE(r.active_accounts,0) AS active_accounts,
       COALESCE(r.retention_pct,0) AS retained_pct
FROM cohorts c LEFT JOIN account_cohorts r ON c.cohort=r.cohort
 AND r.period=(SELECT MAX(period) FROM monthly_performance)
ORDER BY c.cohort;

-- 6. Every flagged payment is counted once even if multiple signals fired.
SELECT primary_reason,COUNT(*) AS flagged_attempts,
       ROUND(SUM(gross_paise)/100.0,2) AS flagged_gross_inr
FROM ledger WHERE flagged=1 GROUP BY primary_reason ORDER BY flagged_attempts DESC;

-- 7. Rank customers within each segment using a window function.
WITH ranked AS (
  SELECT segment,account_id,city,active_months,approvals,net_paise,
         ROW_NUMBER() OVER(PARTITION BY segment ORDER BY net_paise DESC,account_id) AS position_in_segment
  FROM account_performance
)
SELECT segment,position_in_segment,account_id,city,active_months,approvals,
       ROUND(net_paise/100.0,2) AS net_inr
FROM ranked WHERE position_in_segment<=5 ORDER BY segment,position_in_segment;

