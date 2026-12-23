# What changed in November?

The figures below describe the included synthetic sample. The seven queries in `sql/analysis_queries.sql` reproduce the analysis.

## Payment volume drove growth

Net spend rose 5.45% to ₹2.35 crore. Approvals increased from 3,209 in October to 3,370 in November. The mean net amount per approval changed from ₹6,930.73 to ₹6,959.58. The extra approvals explain most of the increase. Active accounts fell from 432 to 407, which means the average active account paid more often.

## Travel and advertising exceeded plan

Travel ended ₹12.61 lakh above its November budget. Advertising ended ₹11.34 lakh above plan. Travel had the largest rupee overrun, while advertising used the highest share of its budget at 128.60%. A finance analyst could check the largest merchants in both categories and compare repeat activity with one-time orders.

## Merchant and payment method performance

Across all 24 months, Jetway Go represented 7.01% of net spend. The five largest merchants accounted for 29.35%. UPI had a 6.88% decline rate compared with 2.74% for corporate cards. The generator deliberately varies decline probabilities by method. This is useful for practicing comparisons, and it does not support conclusions about actual payment providers.

## Review workload

| Primary reason | Payments |
|---|---:|
| Possible duplicate | 299 |
| Unusual amount | 186 |
| Rapid attempts | 70 |
| **Total** | **555** |

An analyst should compare the flagged payment against orders, invoices and authorisation records before escalating. A repeated order with the same price could be legitimate.
