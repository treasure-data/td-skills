# FDE AI Signals & Custom Agent Skills

Setup skills for Treasure AI Studio, maintained by the Treasure AI (TAI) FDE Team. One plugin, `fde-ai-signals-custom-agent-skills`, with ten setup skills in two folders:

| Folder | Skill | Sets up | Project agent |
|---|---|---|---|
| `ai-signals-skills/` | `fde-rfm` | RFM segmentation — ten customer segments from recency, frequency and monetary value | `rfm-agent` |
| | `fde-nbp` | Next Best Product — top product and category recommendations per customer | `nbp-agent` |
| | `fde-mta` | Multi-Touch Attribution — channel contribution with Markov, Shapley and standard models | `mta-agent` |
| | `fde-nba-ai-signal` | Next Best Action AI Signal — learned contextual-bandit policy picking the best channel, time, campaign or offer per customer | `nba-ai-signal-agent` |
| | `fde-classifier` | Propensity scoring — any yes/no outcome (lead scoring, churn, conversion, response) | `classifier-agent` |
| | `fde-prob-idu` | Probabilistic ID unification — fuzzy matching of duplicate profiles after deterministic IDU | `prob-idu-agent` |
| | `fde-cltv` | Customer lifetime value — predicted spend of each repeat customer over the next months, value percentiles and churn probability | `cltv-agent` |
| `custom-agent-skills/` | `fde-custom-audience-agent` | An audience and segment-analysis agent on any parent segment, evaluated with ten test prompts | `audience-agent` |
| | `fde-custom-dashboard-builder` | A custom HTML dashboard (new, or from a `.dash` export, HTML file or screenshot) | `<project>-dashboard` |
| | `fde-nba-scores` | Aggregate engagement scores — percentile, quartile or min-max scores from per-profile activity counts, plus engagement flags (no model) | `nba-scores-agent` |

```
/plugin install fde-ai-signals-custom-agent-skills@td-skills
```

Start a setup in a Work Folder — e.g. *"Set up RFM segmentation"* or *"Build a custom sales dashboard"*. Each setup skill copies its templates into the Work Folder, writes engagement files to `agent_outputs/<project>/` and installs the project's own agent in `.claude/skills/`, which then answers questions about the results. See `ai-signals-skills/README.md` for the AI Signals phase flow.

Uses `tdx-skills` and `sql-skills` from this marketplace. Treasure AI Studio documentation: https://docs.treasure.ai/products/ai-studio/overview
