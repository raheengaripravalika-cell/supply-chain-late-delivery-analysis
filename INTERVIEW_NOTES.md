# Interview Notes — Supply Chain Late-Delivery Analysis

## 2-minute walkthrough
"I analysed the DataCo supply-chain dataset — 180,519 order lines from 2015 to 2018. First I cleaned it: dropped personal-data columns like customer email and password, removed six duplicate columns, parsed dates, and created Delay Days and a Late Flag. I excluded 7,754 cancelled lines from the late rate because cancelled is not late, leaving 172,765 shipped lines. The headline is that 57.3% of lines arrive late, but the interesting part is where: First Class is late 100% of the time because it promises one day and always takes two, and Second Class is 79.8% late, while markets and categories barely differ — all around 57%. So my conclusion was that this is a delivery-promise problem, not a regional or product problem, and my first recommendation is to fix or re-promise the premium modes. Most delays are short — median one day — and there's no improvement over three years, so it's systemic."

## Numbers to memorise
- 180,519 order lines; 65,752 orders; 7,754 cancelled excluded; 172,765 analysed
- Late rate 57.29% (98,977 lines); on-time/early 42.71%
- First Class 100% late (1-day promise, always 2 days); Second 79.8%; Same Day 47.9%; Standard 39.8%
- Markets: 56.8–57.7% — almost no difference
- Median delay when late: 1 day; 58.6% of late lines exactly 1 day late
- Sales on late lines ≈ $20.1M

## Likely questions
**Why exclude cancelled shipments?** They never shipped, so counting them as late (or as on-time) distorts the rate. I report them separately: 7,754 lines.
**Order vs order line?** Each row is an item line; one order averages ~2.75 lines. My rates are per line. Order-level lateness would be higher because one late line makes the whole order late.
**Is 100% late for First Class a data error?** It is systematic in the data: scheduled is always 1 day, actual always 2. Whether it's an unrealistic promise or a recording convention, operationally the customer-facing promise is never met — that's the finding, and I flag the caveat.
**Why not compute OTIF?** OTIF needs "in-full" — quantity received vs ordered. The dataset doesn't have it, so I report on-time/early instead and say so.
**What would you do next with more data?** Add warehouse, carrier, and dispatch timestamps to move from where to why; then test a re-promised First Class ETA and measure complaints/conversion.
**How did you clean it?** Dates parsed, 0 duplicate rows, PII columns dropped, six identical duplicate column pairs verified and deduplicated, Delay Days and Late Flag as calculated columns — the same steps as Power Query custom columns in Excel.
**Excel or Python?** Both: Python/SQL for the analysis at 180k rows, and an Excel dashboard workbook with KPI tables and conditional formatting for stakeholders who live in Excel.
