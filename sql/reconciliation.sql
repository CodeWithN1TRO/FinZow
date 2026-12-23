-- FinZow monthly reconciliation (read-only).
-- PostgreSQL: run SET search_path TO finzow; and SET datestyle TO ISO, YMD;
-- in the same session first.
-- SQLite: open the refreshed output/finzow.sqlite database.
-- Run after a successful refresh. Zero returned rows means these checks agree.
-- Amount differences are exact integer paise; no rounded INR comparisons.
-- This checks consistency of totals, not the accuracy of the source records.

WITH source_month AS (
    SELECT SUBSTR(CAST(paid_at AS TEXT), 1, 7) AS period,
           COUNT(*) AS attempts,
           SUM(CASE WHEN status = 'Approved' THEN 1 ELSE 0 END) AS approvals,
           SUM(CASE WHEN status = 'Approved' THEN amount_paise ELSE 0 END
               - refund_paise) AS net_paise
    FROM payments
    GROUP BY SUBSTR(CAST(paid_at AS TEXT), 1, 7)
), budget_month AS (
    SELECT period, SUM(net_paise) AS net_paise
    FROM budget_tracking
    GROUP BY period
), periods AS (
    SELECT period FROM source_month
    UNION
    SELECT period FROM monthly_performance
    UNION
    SELECT period FROM budget_month
)
SELECT p.period,
       s.attempts AS source_attempts, m.attempts AS report_attempts,
       s.approvals AS source_approvals, m.approvals AS report_approvals,
       s.net_paise AS source_net_paise, m.net_paise AS report_net_paise,
       b.net_paise AS budget_net_paise,
       m.net_paise - s.net_paise AS report_difference_paise,
       b.net_paise - s.net_paise AS budget_difference_paise
FROM periods p
LEFT JOIN source_month s ON s.period = p.period
LEFT JOIN monthly_performance m ON m.period = p.period
LEFT JOIN budget_month b ON b.period = p.period
WHERE s.period IS NULL OR m.period IS NULL OR b.period IS NULL
   OR s.attempts <> m.attempts
   OR s.approvals <> m.approvals
   OR s.net_paise <> m.net_paise
   OR s.net_paise <> b.net_paise
ORDER BY p.period;
