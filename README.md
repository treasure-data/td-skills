# TD Skills for Claude Code

Treasure Data skills for [Claude Code](https://claude.com/claude-code) to enhance productivity with TD-specific tools and workflows.

## What Are Skills?

Skills are folders of instructions and resources that Claude loads dynamically to improve performance on specialized tasks. These TD skills teach Claude how to use our tools and follow our best practices.

## Available Skills

### SQL Skills

- **[sql-skills/trino](./sql-skills/trino)** - Write and optimize SQL queries for Trino with TD best practices
- **[sql-skills/hive](./sql-skills/hive)** - Create efficient Hive queries following TD conventions
- **[sql-skills/time-filtering](./sql-skills/time-filtering)** - Time-based filtering with td_interval() and td_time_range() for partition pruning and query performance
- **[sql-skills/trino-optimizer](./sql-skills/trino-optimizer)** - Optimize slow Trino queries, fix timeouts and memory errors, reduce costs
- **[sql-skills/trino-to-hive-migration](./sql-skills/trino-to-hive-migration)** - Convert Trino queries to Hive to resolve memory errors and handle large datasets
- **[sql-skills/td-mcp](./sql-skills/td-mcp)** - Connect Claude Code to TD via MCP server for natural language data exploration and queries

### Realtime Skills

#### End-to-End Orchestrators (Recommended for New Setups)
- **[realtime-skills/rt-setup-personalization](./realtime-skills/rt-setup-personalization)** - Complete personalization setup workflow: validates parent segment RT status, discovers events/attributes, configures RT infrastructure (events, attributes, ID stitching), creates personalization service AND entity with payload. Implements full 9-step workflow from discovery to deployment.
- **[realtime-skills/rt-setup-triggers](./realtime-skills/rt-setup-triggers)** - Complete RT triggers/journey setup workflow: same RT configuration as personalization, then creates RT journey with activations (webhook, Salesforce, email) and launches for event processing.
- **[realtime-skills/litecard-rt-welcome-journey](./realtime-skills/litecard-rt-welcome-journey)** - Litecard Apple/Google Wallet pass welcome flow: Litecard webhook → Postback API → RT 2.0 ID stitching (externalId = member ID) → RT journey sending a welcome email via Engage and a wallet push via the Litecard Inbound Listener. Includes setup scripts, a Postback → RT reliability test and partner gotchas.

#### RT 2.0 Setup & Configuration
- **[realtime-skills/rt-config](./realtime-skills/rt-config)** - RT 2.0 configuration overview (entry point)
- **[realtime-skills/rt-config-setup](./realtime-skills/rt-config-setup)** - Initial RT setup: check enablement, initialize configuration, verify prerequisites
- **[realtime-skills/rt-config-events](./realtime-skills/rt-config-events)** - Configure event tables and key events with filters
- **[realtime-skills/rt-config-attributes](./realtime-skills/rt-config-attributes)** - Configure RT attributes: single, list, counter, and batch attributes
- **[realtime-skills/rt-config-id-stitching](./realtime-skills/rt-config-id-stitching)** - Configure ID stitching and profile merging

#### RT Personalization
- **[realtime-skills/rt-personalization](./realtime-skills/rt-personalization)** - Create RT personalization service AND entity (both required). Creates service configuration via YAML and Personalization entity via API with payload definition, making it visible in Console UI. Handles proper subAttributeIdentifier for list attributes.

#### RT Journeys (Triggers)
- **[realtime-skills/rt-triggers](./realtime-skills/rt-triggers)** - RT journeys overview (entry point)
- **[realtime-skills/rt-journey-create](./realtime-skills/rt-journey-create)** - Create RT journeys with event triggers
- **[realtime-skills/rt-journey-activations](./realtime-skills/rt-journey-activations)** - Configure activations: webhook, Salesforce, email
- **[realtime-skills/rt-journey-monitor](./realtime-skills/rt-journey-monitor)** - Monitor journeys, debug failures, query activation logs

#### Activation & Identity Monitoring
- **[realtime-skills/activations](./realtime-skills/activations)** - Query activation logs to check for errors and view volume for digital marketing activations
- **[realtime-skills/identity](./realtime-skills/identity)** - Query id change logs to get information about new, updated and merged realtime profiles

#### RT ID Analysis & Debugging
- **[realtime-skills/identify-top-key-values](./realtime-skills/identify-top-key-values)** - Analyze RT event tables to identify most common stitching key values, debug data quality and distribution issues
- **[realtime-skills/id-graph-canonical-id-size](./realtime-skills/id-graph-canonical-id-size)** - Query ID graph to analyze canonical ID group sizes and identify over-stitching patterns
- **[realtime-skills/id-graph-ids-to-canonical-id](./realtime-skills/id-graph-ids-to-canonical-id)** - Detect individual IDs mapping to multiple canonical IDs (over-stitching detection)

### Workflow Skills

- **[workflow-skills/digdag](./workflow-skills/digdag)** - Design and implement Treasure Workflow with proper error handling
- **[workflow-skills/dbt](./workflow-skills/dbt)** - Use dbt (data build tool) with TD Trino, includes setup, TD-specific macros, and incremental models

### SDK Skills

- **[sdk-skills/javascript](./sdk-skills/javascript)** - Import data to TD using the JavaScript SDK for browser-based event tracking and page analytics
- **[sdk-skills/python](./sdk-skills/python)** - Query and import data using pytd (Python SDK) for analytical workflows, pandas integration, and ETL pipelines

### TDX CLI Skills

- **[tdx-skills/tdx-basic](./tdx-skills/tdx-basic)** - Core [tdx](https://tdx.treasuredata.com) CLI operations for managing TD from command line: databases, tables, queries, and context management
- **[tdx-skills/ai-decision](./tdx-skills/ai-decision)** - Classify and score text, images, or query result rows with structured questions using `tdx ai decision`
- **[tdx-skills/parent-segment](./tdx-skills/parent-segment)** - Manage CDP parent segments with YAML-based configuration for master tables, attributes, and behaviors
- **[tdx-skills/segment](./tdx-skills/segment)** - Manage CDP child segments with rules, activations, and folder organization
- **[tdx-skills/validate-segment](./tdx-skills/validate-segment)** - Validate segment YAML configurations against CDP API spec for correct operators, time units, and field names
- **[tdx-skills/journey](./tdx-skills/journey)** - Create CDP journey definitions in YAML with stages, steps (wait, activation, decision_point, ab_test, merge, jump, end), and simulation workflow
- **[tdx-skills/validate-journey](./tdx-skills/validate-journey)** - Validate journey YAML configurations for correct step types, parameters, and segment references
- **[tdx-skills/connector-config](./tdx-skills/connector-config)** - Configure connector_config for segment/journey activations using `tdx connection schema` to discover fields
- **[tdx-skills/foundry-agent](./tdx-skills/foundry-agent)** - Build Treasure AI Foundry agents using `tdx agent pull/push` with YAML/Markdown config, tools, and knowledge bases
- **[tdx-skills/foundry-agent-test](./tdx-skills/foundry-agent-test)** - Run automated tests for Treasure AI Foundry agents using `tdx agent test` with test.yml format and judge evaluation
- **[tdx-skills/foundry-agent-prompt](./tdx-skills/foundry-agent-prompt)** - Write effective system prompts for Treasure AI Foundry agents with role definition, constraints, and output formatting
- **[tdx-skills/workflow](./tdx-skills/workflow)** - Manage TD workflows via `tdx wf` commands: project sync, run, sessions, timeline, attempts, retry, and secrets
- **[tdx-skills/parent-segment-analysis](./tdx-skills/parent-segment-analysis)** - Query and analyze CDP parent segment output databases: customers table, behavior tables, and attribute exploration
- **[tdx-skills/engage](./tdx-skills/engage)** - Manage Treasure Engage email templates and campaigns using `tdx engage` with YAML+HTML configs, preview, and deployment

### Field Agent Skills

- **[field-agent-skills/deployment](./field-agent-skills/deployment)** - Best practices for developing, testing, and deploying production-ready Field Agents including R&D workflows and release management
- **[field-agent-skills/documentation](./field-agent-skills/documentation)** - Comprehensive templates and guidelines for documenting Field Agents with standardized structure, system prompts, and tool specifications
- **[field-agent-skills/visualization](./field-agent-skills/visualization)** - Professional Plotly visualization best practices with TD color palette, chart specifications, and formatting standards for executive-ready visualizations

### Analysis Skills

- **[analysis-skills/grid-dashboard](./analysis-skills/grid-dashboard)** - YAML format reference for grid dashboards rendered via `preview_grid_dashboard`: page structure, cell types, layout rules
- **[analysis-skills/action-report](./analysis-skills/action-report)** - YAML format reference for action reports rendered via `preview_action_report`: prioritized recommendations with as-is/to-be diffs
- **[analysis-skills/seo-analysis](./analysis-skills/seo-analysis)** - SEO and AEO (Answer Engine Optimization) audit producing data dashboards and action reports with before/after recommendations

### Creative Skills

- **[creative-skills/multi-channel-ad-ideation](./creative-skills/multi-channel-ad-ideation)** - Orchestrate multi-channel ad ideation for email, SMS, and Instagram with structured creative direction workflows, text concepts, and HTML previews
- **[creative-skills/brand-compliance](./creative-skills/brand-compliance)** - Review creative content for brand guideline compliance with 8-dimension scoring and visual dashboards
- **[creative-skills/brand-onboarding](./creative-skills/brand-onboarding)** - Create comprehensive brand guidelines through an interactive wizard (~15 min setup)

### Studio Skills

- **[studio-skills/work](./studio-skills/work)** - Manage workspace documents (items, goals, notes, guides, references) using file operations with YAML frontmatter, wiki-links, and status lifecycles
- **[studio-skills/skill-creator](./studio-skills/skill-creator)** - Create, write, and optimize custom skills (SKILL.md files) in Treasure Studio with description optimization and writing patterns
- **[studio-skills/react-dashboard](./studio-skills/react-dashboard)** - Build interactive React dashboards in Treasure Studio using `render_react` for custom components beyond `render_chart`
- **[studio-skills/schedule-task](./studio-skills/schedule-task)** - Create and configure scheduled tasks in Treasure Studio: TASK.md authoring, schedule.yaml, and cron setup
- **[studio-skills/schedule-review](./studio-skills/schedule-review)** - Review and validate scheduled tasks before enabling, with structural and quality checks via parallel sub-agents
- **[studio-skills/web-search](./studio-skills/web-search)** - Web search and URL content extraction using `web_search` with query optimization, search operators, and structured research patterns

### Treasure Work Skills

Mirror of `studio-skills` updated for the renamed `mcp__work__*` MCP namespace (formerly `mcp__tdx-studio__*`). Use this plugin with builds that ship the `work` MCP server name.

- **[treasure-work-skills/work](./treasure-work-skills/work)** - Manage workspace documents (items, goals, notes, guides, references) using file operations with YAML frontmatter, wiki-links, and status lifecycles
- **[treasure-work-skills/skill-creator](./treasure-work-skills/skill-creator)** - Create, write, and optimize custom skills (SKILL.md files) in Treasure Work with description optimization and writing patterns
- **[treasure-work-skills/react-dashboard](./treasure-work-skills/react-dashboard)** - Build interactive React dashboards in Treasure Work using `render_react` for custom components beyond `render_chart`
- **[treasure-work-skills/work-agent](./treasure-work-skills/work-agent)** - Create and configure agents in Treasure Work: AGENTS.md authoring, `agent_*` MCP tools, on-demand vs scheduled (cron) lifecycle (draft → active → paused), and chat-based result inspection
- **[treasure-work-skills/agent-review](./treasure-work-skills/agent-review)** - Review and validate agents before activating, with structural (AGENTS.md schema) and quality checks via parallel sub-agents
- **[treasure-work-skills/web-search](./treasure-work-skills/web-search)** - Web search and URL content extraction using `web_search` with query optimization, search operators, and structured research patterns

### FDE AI Signals & Custom Agent Skills

Setup skills for Treasure AI Studio, maintained by the Treasure AI FDE Team. Each one walks through a setup in a Work Folder and installs the project's own agent. See [fde-ai-signals-custom-agent-skills](./fde-ai-signals-custom-agent-skills).

- **[fde-ai-signals-custom-agent-skills/ai-signals-skills/rfm](./fde-ai-signals-custom-agent-skills/ai-signals-skills/rfm)** (`fde-rfm`) - RFM customer segmentation with the AI Signals RFM model: workflow, Parent Segment attributes, project agent and dashboard
- **[fde-ai-signals-custom-agent-skills/ai-signals-skills/nbp](./fde-ai-signals-custom-agent-skills/ai-signals-skills/nbp)** (`fde-nbp`) - Next Best Product recommendations per customer with the AI Signals NBP model
- **[fde-ai-signals-custom-agent-skills/ai-signals-skills/mta](./fde-ai-signals-custom-agent-skills/ai-signals-skills/mta)** (`fde-mta`) - Multi-Touch Attribution with standard, Markov and Shapley models
- **[fde-ai-signals-custom-agent-skills/ai-signals-skills/nba-ai-signal](./fde-ai-signals-custom-agent-skills/ai-signals-skills/nba-ai-signal)** (`fde-nba-ai-signal`) - Next Best Action AI Signal: a contextual-bandit policy that learns the best channel, send time, campaign or offer per customer from past touches and outcomes
- **[fde-ai-signals-custom-agent-skills/ai-signals-skills/classifier](./fde-ai-signals-custom-agent-skills/ai-signals-skills/classifier)** (`fde-classifier`) - Propensity scoring for any yes/no outcome (churn, lead scoring, conversion, response) with the AI Signals classifier
- **[fde-ai-signals-custom-agent-skills/ai-signals-skills/prob-idu](./fde-ai-signals-custom-agent-skills/ai-signals-skills/prob-idu)** (`fde-prob-idu`) - Probabilistic ID unification: find duplicate profiles missed by deterministic IDU, with a project agent for match-quality analysis
- **[fde-ai-signals-custom-agent-skills/ai-signals-skills/cltv](./fde-ai-signals-custom-agent-skills/ai-signals-skills/cltv)** (`fde-cltv`) - Customer lifetime value with the AI Signals CLTV model (`bggg` or `flaml`): predicted spend per repeat customer, value percentiles and churn probability, with a project agent and dashboard
- **[fde-ai-signals-custom-agent-skills/custom-agent-skills/custom-audience-agent](./fde-ai-signals-custom-agent-skills/custom-agent-skills/custom-audience-agent)** (`fde-custom-audience-agent`) - A customer-specific audience and segment-analysis agent on any parent segment, evaluated with ten test prompts
- **[fde-ai-signals-custom-agent-skills/custom-agent-skills/custom-dashboard-builder](./fde-ai-signals-custom-agent-skills/custom-agent-skills/custom-dashboard-builder)** (`fde-custom-dashboard-builder`) - A custom HTML dashboard on TD data (new, or from a `.dash` export, HTML file or screenshot) with its own dashboard agent
- **[fde-ai-signals-custom-agent-skills/custom-agent-skills/nba-scores](./fde-ai-signals-custom-agent-skills/custom-agent-skills/nba-scores)** (`fde-nba-scores`) - Aggregate engagement scores (no model): percentile, quartile or min-max scores from per-profile activity counts, plus engagement flags

### Monitoring Skills

Monitor your Treasure AI account's operational health — job health, CDP activity, workflow health, Insights usage — by deploying and querying pre-built monitoring workflow projects. See [monitoring-skills](./monitoring-skills).

- **[monitoring-skills/setup-monitoring-workflows](./monitoring-skills/setup-monitoring-workflows)** - Deploys any combination of the four monitoring workflow projects (`basic_monitoring`, `cdp_monitoring`, `workflow_monitoring`, `insights_monitoring`) via `tdx`
- **[monitoring-skills/analyze-monitoring-data](./monitoring-skills/analyze-monitoring-data)** - Queries a deployed project's data and answers in a dashboard or a quick reply, from natural language

### Treasure AI Voice Skills

Skills for Treasure AI Voice recordings. The connector skills read recordings through the Treasure AI Voice connector. The CDP skills read the tables that AI Voice exports to Treasure Data CDP. See [treasure-ai-voice](./treasure-ai-voice).

- **[treasure-ai-voice/ai-voice-analysis](./treasure-ai-voice/ai-voice-analysis)** (`ai-voice-analysis`) - Default connector skill for questions and reports across recordings, with evidence
- **[treasure-ai-voice/ai-voice-meeting-minutes](./treasure-ai-voice/ai-voice-meeting-minutes)** (`ai-voice-meeting-minutes`) - Shareable minutes of one recorded meeting: decisions, action items, open issues
- **[treasure-ai-voice/ai-voice-sales-call-notes](./treasure-ai-voice/ai-voice-sales-call-notes)** (`ai-voice-sales-call-notes`) - CRM-ready notes for a recorded sales call or a customer service visit
- **[treasure-ai-voice/ai-voice-followup-email](./treasure-ai-voice/ai-voice-followup-email)** (`ai-voice-followup-email`) - Thank-you and follow-up email drafts after a meeting, based on the recording (never sent)
- **[treasure-ai-voice/ai-voice-daily-report](./treasure-ai-voice/ai-voice-daily-report)** (`ai-voice-daily-report`) - Daily or weekly activity report from the user's own recordings
- **[treasure-ai-voice/ai-voice-talk-analysis](./treasure-ai-voice/ai-voice-talk-analysis)** (`ai-voice-talk-analysis`) - One HTML page showing talk share, silences, overlaps, and back-and-forth turns of a call
- **[treasure-ai-voice/ai-voice-cdp-table-guide](./treasure-ai-voice/ai-voice-cdp-table-guide)** (`ai-voice-cdp-table-guide`) - Guide to the four AI Voice tables in CDP, with queries for the user's question
- **[treasure-ai-voice/ai-voice-cdp-meeting-digest](./treasure-ai-voice/ai-voice-cdp-meeting-digest)** (`ai-voice-cdp-meeting-digest`) - Digest of the meetings in a period, with action items that are still open
- **[treasure-ai-voice/ai-voice-cdp-usage-report](./treasure-ai-voice/ai-voice-cdp-usage-report)** (`ai-voice-cdp-usage-report`) - Usage report by person and device, with unused devices and failed recordings
- **[treasure-ai-voice/ai-voice-cdp-harassment-dashboard](./treasure-ai-voice/ai-voice-cdp-harassment-dashboard)** (`ai-voice-cdp-harassment-dashboard`) - Review of suspected customer harassment in an authorized, scoped set of CDP-exported recordings, with a one-page report

### Reference

- **[template-skill](./template-skill)** - Template for creating new TD-specific skills

## Using These Skills

### In Claude Code

1. **Register the TD skills marketplace:**
   ```
   /plugin marketplace add https://github.com/treasure-data/td-skills
   ```

2. **Browse and install plugins:**

   Select "Browse and install plugins" from the menu, then choose from:
   - `sql-skills` - Trino and Hive query assistance, Trino CLI, and TD MCP server
   - `realtime-skills` - RT 2.0 end-to-end orchestrators, configuration, personalization services, real-time journeys, and activation/identity log monitoring
   - `workflow-skills` - Treasure Workflow creation, management, and dbt transformations
   - `sdk-skills` - TD JavaScript SDK and pytd Python SDK
   - `tdx-skills` - tdx CLI for managing TD from command line
   - `field-agent-skills` - Field Agent deployment, documentation, and visualization best practices
   - `studio-skills` - Treasure Studio skills: workspace management, skill creation, React dashboards, scheduled tasks, and web search
   - `treasure-work-skills` - Treasure Work skills (same set as `studio-skills`, but updated for the renamed `mcp__work__*` MCP namespace)
   - `creative-skills` - Multi-channel ad ideation, brand compliance, and brand onboarding
   - `fde-ai-signals-custom-agent-skills` - AI Signals setups (RFM, NBP, MTA, NBA AI Signal, CLTV, Classifier, probabilistic IDU) and custom agents (audience agent, dashboard builder, aggregate engagement scores)
   - `monitoring-skills` - Deploy monitoring workflow projects and build dashboards from the ingested data
   - `template-skill` - Template for creating new skills

3. **Or install directly:**
   ```
   /plugin install sql-skills@td-skills
   /plugin install realtime-skills@td-skills
   /plugin install workflow-skills@td-skills
   /plugin install sdk-skills@td-skills
   /plugin install tdx-skills@td-skills
   /plugin install field-agent-skills@td-skills
   /plugin install studio-skills@td-skills
   /plugin install treasure-work-skills@td-skills
   /plugin install creative-skills@td-skills
   /plugin install fde-ai-signals-custom-agent-skills@td-skills
   /plugin install monitoring-skills@td-skills
   ```

### Invoking Skills

Once installed, explicitly reference skills using the `skill` keyword to trigger them:

```
"Use the Trino skill to extract data from sample_datasets.nasdaq table"
"Use the Hive skill to write a query for daily user aggregation"
"Use the time-filtering skill to add partition pruning to my query"
"Use the Trino CLI skill to help me connect to TD from the terminal"
"Use the TD MCP skill to set up Claude Code to access my TD databases"
"Use the rt-setup-personalization skill to create realtime personalization for product recommendations"
"Use the rt-setup-triggers skill to set up a welcome email trigger when users sign up"
"Use the rt-config-setup skill to check RT enablement status"
"Use the rt-config-events skill to configure event tables for parent segment 394649"
"Use the rt-config-attributes skill to add RT attributes"
"Use the rt-config-id-stitching skill to configure profile merging"
"Use the rt-personalization skill to create a product recommendation service"
"Use the rt-personalization skill to build a cart recovery service"
"Use the rt-personalization skill to integrate personalization API with my web app"
"Use the rt-journey-create skill to create a welcome email journey"
"Use the rt-journey-activations skill to configure webhook activations"
"Use the rt-journey-monitor skill to debug activation failures"
"Use the activations skill to query activation logs for parent segment 394649"
"Use the identity skill to check recent profile merges for parent segment 394649"
"Use the identify-top-key-values skill to debug stitching key distributions for parent segment 394649"
"Use the id-graph-canonical-id-size skill to analyze canonical ID group sizes for parent segment 394649"
"Use the id-graph-ids-to-canonical-id skill to detect over-stitching issues for parent segment 394649"
"Use the digdag skill to create a workflow that runs every morning"
"Use the dbt skill to create an incremental model for user events"
"Use the JavaScript SDK skill to implement event tracking on my website"
"Use the pytd skill to query TD from Python and load results into pandas"
"Use the tdx-basic skill to list all databases in the Tokyo region"
"Use the parent-segment skill to configure a CDP parent segment"
"Use the segment skill to create child segments with activation rules"
"Use the validate-segment skill to check my segment YAML for errors"
"Use the journey skill to create a customer onboarding journey"
"Use the validate-journey skill to check my journey YAML for errors"
"Use the connector-config skill to configure an SFMC activation"
"Use the agent skill to create an LLM agent with knowledge base tools"
"Use the foundry-agent-test skill to run automated tests for my agent"
"Use the foundry-agent-prompt skill to write an effective system prompt for my agent"
"Use the workflow skill to debug a failing workflow session"
"Use the deployment skill to set up a production publishing workflow"
"Use the documentation skill to create comprehensive Field Agent documentation"
"Use the visualization skill to create a Plotly chart with TD colors"
"Use the multi-channel-ad-ideation skill to brainstorm ad concepts for our product launch"
"Use the brand-compliance skill to review this email for brand guideline compliance"
"Use the brand-onboarding skill to set up brand guidelines for my company"
```

Tips for triggering skills:
- Include the skill name (Trino, Hive, time-filtering, Trino CLI, TD MCP, rt-setup-personalization, rt-setup-triggers, rt-config-setup, rt-config-events, rt-config-attributes, rt-config-id-stitching, rt-personalization, rt-journey-create, rt-journey-activations, rt-journey-monitor, activations, identity, identify-top-key-values, id-graph-canonical-id-size, id-graph-ids-to-canonical-id, digdag, workflow, dbt, JavaScript SDK, pytd, tdx, tdx-basic, validate-segment, journey, validate-journey, connector-config, foundry-agent, foundry-agent-test, foundry-agent-prompt, deployment, documentation, visualization, multi-channel-ad-ideation, brand-compliance, brand-onboarding)
- Use the word "skill" in your request
- Be specific about what you want to accomplish

## Creating Your Own TD Skills

To add a new TD-specific skill:

1. Create a new directory under the appropriate category:
   ```bash
   mkdir sql-skills/your-skill-name
   # or
   mkdir workflow-skills/your-skill-name
   # or
   mkdir field-agent-skills/your-skill-name
   ```

2. Create a `SKILL.md` file with YAML frontmatter (see [template-skill](./template-skill/SKILL.md))

3. Update `.claude-plugin/marketplace.json` to register the new skill:
   ```json
   {
     "name": "sql-skills",
     "skills": [
       "./sql-skills/trino",
       "./sql-skills/hive",
       "./sql-skills/your-skill-name"  // Add your skill path here (must start with ./)
     ]
   }
   ```

4. Add trigger tests to `tests/trigger-tests.yml`:
   ```yaml
   - prompt: "A realistic prompt that should trigger your skill"
     expected: your-skill-name
   ```

5. Run `./tests/run-tests.sh` to verify your skill triggers correctly

## Release Channels

Skills are published through two release channels:

| Channel | Source | Consumer |
|---------|--------|----------|
| **next** | Prerelease tags on `main` (`vYYYY.M.patch`) | Early testing |
| **stable** | Promoted GitHub releases | tdx, Treasure Studio |

### Workflow

1. **Tag a prerelease** — maintainer runs `./scripts/release.sh` on `main`, which tags and pushes. A GitHub Action auto-creates a prerelease.
2. **Promote to stable** — maintainer runs `./scripts/release.sh promote`, which creates a PR targeting the `release` branch (an orphan branch containing only `.stable-version`).
3. **Approve and merge** — an engineer reviews and merges the PR. A GitHub Action removes the prerelease flag, making it the latest stable release.

```bash
./scripts/release.sh            # Tag a next prerelease
./scripts/release.sh promote    # Create PR to promote next -> stable
./scripts/release.sh status     # Show channel info
```

Only maintainers listed in `.github/maintainers.yml` can run these commands.

## Testing

### Trigger Tests

Every skill must have trigger tests to verify it activates for realistic user prompts.

```bash
# Run all trigger tests
./tests/run-tests.sh

# Run with verbose output
./tests/run-tests.sh --verbose
```

Tests are defined in `tests/trigger-tests.yml`:

```yaml
tests:
  - prompt: "Write a Trino query to count users"
    expected: trino
  - prompt: "Create a segment for recent purchasers"
    expected: segment
```

**Philosophy**: Test prompts should be realistic. If a test fails, consider improving the skill description rather than making the prompt artificially specific.

## Contributing

To contribute a new skill or improve an existing one:

1. Create or update the skill in a feature branch
2. Add trigger tests to `tests/trigger-tests.yml`
3. Run `./tests/run-tests.sh` to verify triggers work
4. Test the skill manually with Claude Code
5. Submit a pull request with clear documentation

## Support

For questions or issues:
- Open an issue in this repository
- Contact the Data Engineering team

## License

Except where [separately licensed](./LICENSING.md#existing-license-exceptions), original content in this repository—including skill instructions, documentation, examples, and scripts—is licensed under the [Apache License 2.0](./LICENSE).

Apache-2.0 permits commercial use, modification, and redistribution subject to its terms. It does not grant access to Treasure Data services or customer data, or general rights to use Treasure Data trademarks.

The Apache-licensed content is provided **as is**, without warranties or conditions, subject to applicable law and written agreements. See sections 7–9 of [LICENSE](./LICENSE) for warranty, liability, and additional-obligation terms, and [LICENSING.md](./LICENSING.md) for redistribution guidance.
