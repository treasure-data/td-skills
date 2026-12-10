<!--
PURPOSE OF THIS FILE
The customer's business knowledge that the CLTV agent cannot learn from the data: what counts as a
purchase and as value, how refunds are treated, the customers and the groups the business uses,
the goals and exclusion rules. The agent reads it every session and applies its definitions over
generic ones.
How the CLTV model works does NOT belong here — it is in ai-signals-guide.md, data-dictionary.md
and the workflow guide.

HOW TO USE
Skeleton — never filled in place, never installed. Copied in Phase 1 to
  agent_outputs/<project_slug>/business-context.md
(shared/playbook.md, Phase 1 business context). Open questions go to the customer through the
requirements doc; answers are merged in Phase 4 Part B; the file is confirmed in Phase 5. Every
agent build copies the engagement file into the agent's references/.

AUTHORING RULES (for the engagement copy)
- Replace each question with a terse answer bullet once known. Reader is the agent: concrete and
  imperative ("A purchase = a row in `<table>` with `status = 'paid'`", "Net out refunds in the same
  month"). Use real table, column and value names in backticks.
- Mark answers inferred from the data `[INFERRED — please confirm]`; keep unanswered questions as
  `- [NEEDS YOUR INPUT] <question>`. Remove a marker once the customer has answered or confirmed. Use only these
  two markers — no others.
- Business knowledge only: no notes on how this setup is run (test scope, resources to leave alone,
  approvals) — those belong in project_state.md.
- Aggregates only — never raw customer records, names, emails or other PII.
- Keep every section to a few bullets. Delete this comment and the line under the title in the copy.
-->

# {{project_name}} — Business Context

*Questions to consider are listed under each heading; answer the ones that apply.*

## Business Overview
- What does the company sell, and to whom (B2C, B2B, both)?
- Which sales channels and touchpoints create purchases (online, stores, app, sales reps, marketplaces)?
- Which regions, brands or business units does the data cover, and do they behave differently?
- Which team uses the value forecast and for what (marketing, CRM, finance budgets, loyalty)?

## Customers and Identity
- What is one customer in this model: a person, an account, a household, a business buyer?
- Can one customer have several IDs (guest and logged-in purchases, several accounts, B2B contacts)?
- Which accounts are test, internal, employee or reseller accounts, and how are they identified?

## Key Terms and Definitions
- What exactly counts as a purchase (paid orders, statuses included, channels, marketplace sales)?
- What counts as the value of a purchase: gross, net of discounts, net of refunds? Which currency?
- Which terms does the business use for customer groups (VIP, loyal, high value, at risk, lapsed)?
- What does a "repeat customer" mean here, and how is it different from a one-time buyer?

## Buying Cycle and Seasonality
- How often does a typical customer buy (weeks, months, years between purchases)?
- Which seasons, promotions, launches or renewal dates create peaks or quiet periods?
- Are there one-off events (pricing changes, migrations, a closed store, a large B2B deal) that distort the history?
- How long after a purchase is it visible in the data (late-arriving orders, monthly settlements)?

## Data Intricacies and Edge Cases
- How are refunds, cancellations, returns and vouchers recorded, and how should they be netted out?
- Are there bulk, gift-card, subscription or marketplace purchases to treat differently?
- Do statuses, prices or channels change meaning over time, or were they renamed?
- Are there known gaps, duplicates, time-zone problems or tracking changes in the purchase data?

## Goals and Use Cases
- What decision does the value forecast support (acquisition or retention budget, VIP treatment, suppression, win-back)?
- Which KPIs will judge the work (revenue from top customers, retention rate, reactivation rate, campaign return)?
- Who will use the agent and the scores, and what will they decide with them?
- Is the forecast used for ranking customers, for planning revenue, or both?

## Rules and Exclusions
- Who must never be targeted with offers based on value (opted-out customers, minors, regulated groups, employees)?
- Which attributes must not be used or shown for compliance or fairness reasons?
- Which values are sensitive and may only appear as aggregates?
- Are there contact-frequency or consent rules for the audiences built from the value segments?

## CLTV Definitions
- Over which horizon does the business plan (3, 6 or 12 months), and why?
- Which customers belong in the scored population (all repeat customers, one brand or region)?
- What does a churned customer mean in business terms (no purchase for how long, which products), if the churn probability will be used?
- How should value tiers be named for the business (for example, "VIP" for the top 1 %, "very high value" for the top 20 %)?
