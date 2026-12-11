#!/usr/bin/env node
'use strict';
/**
 * Aggregate-only CLTV dashboard generator. Node standard library; no import-time I/O.
 *
 * node generate-data.js <sink_database> [project_slug] [project_name] [options]
 * Run from the user's work directory. All customer settings are runtime CLI arguments.
 * Only `tdx describe` and SELECT-only `tdx query` calls use the active account.
 * --dry-run performs no TD calls or filesystem writes; --data-file is fully offline.
 * Output is not overwritten without --overwrite (including an optional --data-output).
 */
const fs = require('fs');
const path = require('path');
const { execFile } = require('child_process');

const VALUE_METRICS = Object.freeze(['rmse', 'mae', 'label_gini', 'model_gini', 'normalized_gini']);
const CHURN_METRICS = Object.freeze(['churn_auc', 'churn_precision', 'churn_recall', 'churn_f1', 'churn_brier_score', 'churn_ece']);
const DEFAULTS = Object.freeze({
  tables: Object.freeze({ transactions: 'cltv_transactions', metrics: 'cltv_metrics', predictions: 'cltv_predictions' }),
  columns: Object.freeze({ user: 'user_id', amount: 'amount', timestamp: 'timestamp' }),
  title: null, horizon_months: 6, model_type: 'bggg', model_name: null, currency: null,
  run_context: Object.freeze({}),
  thresholds: Object.freeze({ value_low_percentile: 20, value_high_percentile: 80, churn_low: 0.1, churn_high: 0.5, freshness_warning_days: 30 }),
  value_bin_edges: Object.freeze([0, 100, 500, 1000, 2500, 5000, 10000])
});
const IDENTIFIER = /^[A-Za-z_][A-Za-z0-9_]*$/;
const NUMBER = /^-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?$/;
const LABEL_FIELDS = new Set(['bin_label', 'purchase_day_band', 'risk_band', 'value_band']);
const isObject = value => value !== null && typeof value === 'object' && !Array.isArray(value);

function identifier(value) {
  if (typeof value !== 'string' || !IDENTIFIER.test(value)) throw new Error('Expected a simple SQL identifier');
  return `"${value}"`;
}
function finiteNumber(value, label) {
  if (typeof value !== 'number' || !Number.isFinite(value)) throw new Error(`${label} must be a finite number`);
  return value;
}
function normalizeConfig(raw) {
  if (!isObject(raw)) throw new Error('Config must be a JSON object');
  const allowed = new Set(['database', ...Object.keys(DEFAULTS)]);
  for (const key of Object.keys(raw)) if (!allowed.has(key)) throw new Error(`Unknown config field: ${key}`);
  const config = { ...JSON.parse(JSON.stringify(DEFAULTS)), ...raw };
  for (const group of ['tables', 'columns', 'thresholds']) {
    const supplied = raw[group] === undefined ? {} : raw[group];
    if (!isObject(supplied) || Object.keys(supplied).some(key => !Object.hasOwn(DEFAULTS[group], key))) {
      throw new Error(`Unexpected ${group} fields`);
    }
    config[group] = { ...DEFAULTS[group], ...supplied };
  }
  identifier(config.database);
  for (const group of ['tables', 'columns']) for (const value of Object.values(config[group])) identifier(value);
  if (new Set(Object.values(config.tables)).size !== 3) throw new Error('Transaction, metrics and prediction tables must be distinct');
  if (!Number.isInteger(config.horizon_months) || config.horizon_months < 1 || config.horizon_months > 120) {
    throw new Error('horizon_months must be an integer between 1 and 120');
  }
  if (!['bggg', 'flaml'].includes(config.model_type)) throw new Error('model_type must be bggg or flaml');
  for (const key of ['title', 'model_name', 'currency']) {
    if (config[key] !== null && (typeof config[key] !== 'string' || config[key].length > 200)) {
      throw new Error(`${key} must be null or a string of at most 200 characters`);
    }
  }
  if (!isObject(config.run_context)) throw new Error('run_context must be a JSON object of display-only metadata');
  const t = config.thresholds;
  for (const [key, value] of Object.entries(t)) finiteNumber(value, key);
  if (!(0 < t.value_low_percentile && t.value_low_percentile < t.value_high_percentile && t.value_high_percentile < 100)) {
    throw new Error('Value percentile thresholds must satisfy 0 < low < high < 100');
  }
  if (!(0 < t.churn_low && t.churn_low < t.churn_high && t.churn_high < 1)) throw new Error('Churn thresholds must satisfy 0 < low < high < 1');
  if (t.freshness_warning_days < 0) throw new Error('freshness_warning_days must be nonnegative');
  const edges = config.value_bin_edges;
  if (!Array.isArray(edges) || edges.length < 2 || edges.length > 20) throw new Error('value_bin_edges needs 2–20 increasing numbers starting at 0');
  for (const edge of edges) finiteNumber(edge, 'value_bin_edges');
  if (edges[0] !== 0 || edges.some((edge, i) => i > 0 && edge <= edges[i - 1])) throw new Error('value_bin_edges must start at 0 and strictly increase');
  return config;
}

// Ported from the aggregate-only collector SQL. No template directory dependency.
// $names below are internal SQL substitutions, not customer/build-time edit tokens.
const SQL_TEMPLATES = Object.freeze({
  overview: `WITH input_summary AS (
  SELECT COUNT(*) AS purchases,
         COUNT(DISTINCT $user) FILTER (WHERE $valid_id) AS customers_in_transactions,
         CAST(MIN(TRY_CAST($timestamp AS TIMESTAMP)) AS VARCHAR) AS first_purchase_utc,
         CAST(MAX(TRY_CAST($timestamp AS TIMESTAMP)) AS VARCHAR) AS last_purchase_utc,
         DATE_DIFF('month', MIN(TRY_CAST($timestamp AS TIMESTAMP)), MAX(TRY_CAST($timestamp AS TIMESTAMP))) AS history_months,
         DATE_DIFF('day', CAST(MAX(TRY_CAST($timestamp AS TIMESTAMP)) AS DATE), CURRENT_DATE) AS days_since_last_purchase,
         CAST(CURRENT_DATE AS VARCHAR) AS checked_date,
         COUNT_IF(NOT ($valid_id)) AS input_bad_ids,
         COUNT_IF($amount IS NULL OR NOT is_finite(CAST($amount AS DOUBLE)) OR $amount <= 0) AS input_bad_amounts,
         COUNT_IF(TRY_CAST($timestamp AS TIMESTAMP) IS NULL) AS input_bad_timestamps
  FROM $transactions_table
), prediction_summary AS (
  SELECT COUNT(*) AS prediction_rows,
         COUNT(DISTINCT $user) FILTER (WHERE $valid_id) AS scored_customers,
         COUNT_IF($valid_value) AS valid_value_rows,
         COUNT_IF(NOT ($valid_id)) AS missing_prediction_ids,
         COUNT_IF($valid_id) - COUNT(DISTINCT $user) FILTER (WHERE $valid_id) AS duplicate_prediction_rows,
         COUNT_IF($cltv IS NULL OR NOT is_finite($cltv)) AS invalid_cltv,
         COUNT_IF($cltv < 0) AS negative_cltv,
         COUNT_IF(NOT ($valid_percentile)) AS invalid_percentiles,
         $invalid_churn_count AS invalid_churn,
         SUM($cltv) FILTER (WHERE $valid_value) AS total_predicted_value,
         AVG($cltv) FILTER (WHERE $valid_value) AS mean_cltv,
         MIN($cltv) FILTER (WHERE $valid_value) AS min_cltv,
         MAX($cltv) FILTER (WHERE $valid_value) AS max_cltv,
         TD_TIME_FORMAT(MIN(time), 'yyyy-MM-dd HH:mm:ss', 'UTC') AS score_write_time_min_utc,
         TD_TIME_FORMAT(MAX(time), 'yyyy-MM-dd HH:mm:ss', 'UTC') AS score_write_time_max_utc
  FROM $predictions_table
), input_ids AS (
  SELECT DISTINCT CAST($user AS VARCHAR) AS join_id FROM $transactions_table WHERE $valid_id
), prediction_ids AS (
  SELECT DISTINCT CAST($user AS VARCHAR) AS join_id FROM $predictions_table WHERE $valid_id
), orphans AS (
  SELECT COUNT(*) AS orphan_prediction_customers
  FROM prediction_ids p LEFT JOIN input_ids i ON p.join_id = i.join_id
  WHERE i.join_id IS NULL
)
SELECT i.*, p.*, 100.0 * p.scored_customers / NULLIF(i.customers_in_transactions, 0) AS coverage_pct,
       o.orphan_prediction_customers
FROM input_summary i CROSS JOIN prediction_summary p CROSS JOIN orphans o`,
  quantiles: `SELECT APPROX_PERCENTILE($cltv, 0.01) AS p1,
       APPROX_PERCENTILE($cltv, 0.10) AS p10,
       APPROX_PERCENTILE($cltv, 0.25) AS p25,
       APPROX_PERCENTILE($cltv, 0.50) AS p50,
       APPROX_PERCENTILE($cltv, 0.75) AS p75,
       APPROX_PERCENTILE($cltv, 0.90) AS p90,
       APPROX_PERCENTILE($cltv, 0.95) AS p95,
       APPROX_PERCENTILE($cltv, 0.99) AS p99
FROM $predictions_table
WHERE $valid_value`,
  concentration: `WITH ranked AS (
  SELECT $cltv AS predicted_value,
         ROW_NUMBER() OVER (ORDER BY $cltv DESC, CAST($user AS VARCHAR) ASC) AS value_rank,
         COUNT(*) OVER () AS n,
         SUM($cltv) OVER () AS total_value
  FROM $predictions_table
  WHERE $valid_value
), cuts(top_pct) AS (VALUES (1), (5), (10), (20))
SELECT c.top_pct, COUNT(*) AS customers, SUM(r.predicted_value) AS predicted_value,
       100.0 * SUM(r.predicted_value) / NULLIF(MAX(r.total_value), 0) AS value_share_pct
FROM cuts c JOIN ranked r ON r.value_rank <= CAST(CEIL(r.n * c.top_pct / 100.0) AS BIGINT)
GROUP BY c.top_pct
ORDER BY c.top_pct`,
  deciles: `SELECT CAST(LEAST(FLOOR($percentile / 10.0), 9) AS INTEGER) + 1 AS decile,
       COUNT(*) AS customers, AVG($cltv) AS mean_cltv,
       SUM($cltv) AS total_predicted_value, $mean_churn AS mean_churn
FROM $predictions_table
WHERE $valid_value AND $valid_percentile
GROUP BY 1
ORDER BY 1`,
  value_distribution: `WITH binned AS (
  SELECT $bin_index AS bin_index, $cltv AS predicted_value
  FROM $predictions_table
  WHERE $valid_value
)
SELECT bin_index, $bin_label AS bin_label,
       COUNT(*) AS customers, SUM(predicted_value) AS total_predicted_value
FROM binned
GROUP BY 1, 2
ORDER BY 1`,
  coverage: `WITH base AS (
  SELECT CAST($user AS VARCHAR) AS join_id,
         COUNT(DISTINCT CAST(TRY_CAST($timestamp AS TIMESTAMP) AS DATE)) AS purchase_days
  FROM $transactions_table
  WHERE $valid_id
  GROUP BY 1
), scored AS (
  SELECT DISTINCT CAST($user AS VARCHAR) AS join_id
  FROM $predictions_table
  WHERE $valid_id
), grouped AS (
  SELECT CASE WHEN b.purchase_days = 0 THEN '0 / invalid dates'
              WHEN b.purchase_days = 1 THEN '1'
              WHEN b.purchase_days = 2 THEN '2'
              WHEN b.purchase_days = 3 THEN '3'
              WHEN b.purchase_days <= 5 THEN '4–5'
              WHEN b.purchase_days <= 10 THEN '6–10' ELSE '11+' END AS purchase_day_band,
         CASE WHEN b.purchase_days <= 3 THEN b.purchase_days
              WHEN b.purchase_days <= 5 THEN 4 WHEN b.purchase_days <= 10 THEN 5 ELSE 6 END AS band_order,
         COUNT(*) AS customers, COUNT(s.join_id) AS scored_customers
  FROM base b LEFT JOIN scored s ON b.join_id = s.join_id
  GROUP BY 1, 2
)
SELECT purchase_day_band, customers, scored_customers,
       100.0 * scored_customers / NULLIF(customers, 0) AS coverage_pct
FROM grouped
ORDER BY band_order`,
  metrics: `SELECT $metric_columns
FROM $metrics_table`,
  risk_distribution: `WITH bands(risk_band, band_order) AS (VALUES ('Low', 1), ('Medium', 2), ('High', 3)),
observed AS (
  SELECT $risk_band AS risk_band, COUNT(*) AS customers,
         SUM($cltv) AS total_predicted_value, AVG($churn) AS mean_churn
  FROM $predictions_table
  WHERE $valid_value AND $valid_churn
  GROUP BY 1
)
SELECT b.risk_band, COALESCE(o.customers, 0) AS customers,
       COALESCE(o.total_predicted_value, 0.0) AS total_predicted_value, o.mean_churn
FROM bands b LEFT JOIN observed o ON b.risk_band = o.risk_band
ORDER BY b.band_order`,
  value_risk: `WITH bands(band, band_order) AS (VALUES ('Low', 1), ('Medium', 2), ('High', 3)),
observed AS (
  SELECT $value_band AS value_band, $risk_band AS risk_band,
         COUNT(*) AS customers, SUM($cltv) AS total_predicted_value,
         AVG($cltv) AS mean_cltv, AVG($churn) AS mean_churn
  FROM $predictions_table
  WHERE $valid_value AND $valid_percentile AND $valid_churn
  GROUP BY 1, 2
)
SELECT v.band AS value_band, r.band AS risk_band, COALESCE(o.customers, 0) AS customers,
       COALESCE(o.total_predicted_value, 0.0) AS total_predicted_value, o.mean_cltv, o.mean_churn
FROM bands v CROSS JOIN bands r
LEFT JOIN observed o ON v.band = o.value_band AND r.band = o.risk_band
ORDER BY v.band_order, r.band_order`
});

function queryReplacements(raw, metricNames) {
  const config = normalizeConfig(raw);
  const db = identifier(config.database), h = config.horizon_months;
  const user = identifier(config.columns.user), cltv = identifier(`pcltv_${h}month`);
  const percentile = identifier(`pcltv_${h}month_pctile`), bggg = config.model_type === 'bggg';
  const churn = bggg ? identifier(`pchurn_${h}month`) : 'CAST(NULL AS DOUBLE)';
  const validId = `${user} IS NOT NULL AND TRIM(CAST(${user} AS VARCHAR)) <> ''`;
  const validValue = `${validId} AND ${cltv} IS NOT NULL AND is_finite(${cltv}) AND ${cltv} >= 0`;
  const validPercentile = `${percentile} IS NOT NULL AND is_finite(CAST(${percentile} AS DOUBLE)) AND ${percentile} BETWEEN 0 AND 100`;
  const validChurn = bggg ? `${churn} IS NOT NULL AND is_finite(${churn}) AND ${churn} BETWEEN 0 AND 1` : 'FALSE';
  const t = config.thresholds, edges = config.value_bin_edges;
  const allowedMetrics = [...VALUE_METRICS, ...(bggg ? CHURN_METRICS : [])];
  const names = metricNames === undefined ? allowedMetrics : metricNames;
  if (!Array.isArray(names) || !names.length || names.some(name => !allowedMetrics.includes(name))) throw new Error('Unexpected metric columns');
  return {
    ...Object.fromEntries(Object.entries(config.tables).map(([key, value]) => [`${key}_table`, `${db}.${identifier(value)}`])),
    user, amount: identifier(config.columns.amount), timestamp: identifier(config.columns.timestamp), cltv, percentile, churn,
    valid_id: validId, valid_value: validValue, valid_percentile: validPercentile, valid_churn: validChurn,
    invalid_churn_count: bggg ? `COUNT_IF(NOT (${validChurn}))` : 'CAST(NULL AS BIGINT)',
    mean_churn: bggg ? `AVG(${churn}) FILTER (WHERE ${validChurn})` : 'CAST(NULL AS DOUBLE)',
    value_band: `CASE WHEN ${percentile} < ${t.value_low_percentile} THEN 'Low' WHEN ${percentile} < ${t.value_high_percentile} THEN 'Medium' ELSE 'High' END`,
    risk_band: `CASE WHEN ${churn} < ${t.churn_low} THEN 'Low' WHEN ${churn} < ${t.churn_high} THEN 'Medium' ELSE 'High' END`,
    bin_index: 'CASE ' + edges.slice(1).map((edge, i) => `WHEN ${cltv} < ${edge} THEN ${i}`).join(' ') + ` ELSE ${edges.length - 1} END`,
    bin_label: 'CASE bin_index ' + edges.map((edge, i) => `WHEN ${i} THEN '${i + 1 < edges.length ? `${edge}–<${edges[i + 1]}` : `${edge}+`}'`).join(' ') + ' END',
    metric_columns: names.map(identifier).join(', ')
  };
}
function assertSelect(sql) {
  // Ignore quoted identifiers/literals when checking keywords (e.g. a column named "update").
  const code = sql.replace(/"(?:[^"]|"")*"|'(?:[^']|'')*'/g, ' ');
  if (!/^(SELECT|WITH)\b/i.test(code.trim()) || /;|--|\/\*/.test(code) || /\b(INSERT|UPDATE|DELETE|DROP|CREATE|ALTER|TRUNCATE|GRANT|REVOKE|CALL|MERGE|EXECUTE)\b/i.test(code)) {
    throw new Error('Queries must be single SELECT/WITH statements without writes');
  }
  return sql;
}
function buildQueries(raw, metricNames) {
  const config = normalizeConfig(raw), replacements = queryReplacements(config, metricNames);
  const names = ['overview', 'quantiles', 'concentration', 'deciles', 'value_distribution', 'coverage', 'metrics'];
  if (config.model_type === 'bggg') names.push('risk_distribution', 'value_risk');
  return Object.fromEntries(names.map(name => {
    const sql = SQL_TEMPLATES[name].replace(/\$([a-z_]+)/g, (_, key) => {
      if (!Object.hasOwn(replacements, key)) throw new Error(`Missing SQL substitution ${key}`);
      return replacements[key];
    });
    return [name, assertSelect(sql.trim()) + '\n'];
  }));
}

function normalizeNumbers(value, issues = [], at = '') {
  if (Array.isArray(value)) return value.map((item, i) => normalizeNumbers(item, issues, `${at}[${i}]`));
  if (isObject(value)) return Object.fromEntries(Object.entries(value).map(([key, item]) => [key, normalizeNumbers(item, issues, `${at}.${key}`)]));
  if (typeof value === 'string') {
    if (LABEL_FIELDS.has(at.split('.').pop())) return value;
    if (/^[+-]?(?:nan|infinity|inf)$/i.test(value.trim())) { issues.push(at); return null; }
    if (NUMBER.test(value)) {
      const converted = Number(value);
      if (!Number.isFinite(converted) || (Number.isInteger(converted) && !Number.isSafeInteger(converted))) {
        issues.push(at); return null;
      }
      return converted;
    }
  }
  if (typeof value === 'number' && (!Number.isFinite(value) || (Number.isInteger(value) && !Number.isSafeInteger(value)))) {
    issues.push(at); return null;
  }
  return value;
}
function parseResult(text, name = 'result') {
  if (!text.trim()) return { rows: [], issues: [] };
  let result;
  try { result = JSON.parse(text); } catch { throw new Error(`tdx ${name} returned non-JSON output`); }
  if (!Array.isArray(result) || result.some(row => !isObject(row))) throw new Error(`tdx ${name} must return a JSON row array`);
  const issues = [];
  return { rows: normalizeNumbers(result, issues, name), issues };
}
function requiredColumns(raw) {
  const config = normalizeConfig(raw), h = config.horizon_months;
  return {
    transactions: [...new Set(Object.values(config.columns))],
    predictions: [config.columns.user, `pcltv_${h}month`, `pcltv_${h}month_pctile`, 'time', ...(config.model_type === 'bggg' ? [`pchurn_${h}month`] : [])],
    metrics: [...VALUE_METRICS, ...(config.model_type === 'bggg' ? CHURN_METRICS : [])]
  };
}
function validateSchemas(raw, schemas) {
  const config = normalizeConfig(raw), required = requiredColumns(config);
  for (const key of ['transactions', 'predictions', 'metrics']) {
    const rows = schemas[key];
    if (!Array.isArray(rows) || rows.some(row => !isObject(row))) throw new Error(`Invalid ${key} schema`);
    const actual = new Map(rows.map(row => [row.column_name, row.data_type]));
    const missing = required[key].filter(name => !actual.has(name));
    const tableName = `${config.database}.${config.tables[key]}`;
    if (missing.length) throw new Error(`${tableName} is missing required columns: ${missing.sort().join(', ')}`);
    const numeric = key === 'transactions' ? [config.columns.amount]
      : required[key].filter(name => key === 'metrics' || name !== config.columns.user);
    for (const name of numeric) {
      if (typeof actual.get(name) !== 'string' || !/^(tinyint|smallint|integer|int|bigint|real|double|float|decimal)\b/i.test(actual.get(name))) {
        throw new Error(`${tableName}.${name} must be numeric; found ${actual.get(name)}`);
      }
    }
  }
  return required.metrics;
}
function runTdx(args) {
  // Safe argument array, active account only. Never use a shell or mutate auth/context.
  if (!['describe', 'query'].includes(args[0])) return Promise.reject(new Error('Only describe/query are allowed'));
  return new Promise((resolve, reject) => {
    execFile('tdx', args, { encoding: 'utf8', timeout: 1800000, maxBuffer: 50 * 1024 * 1024 }, (error, stdout, stderr) => {
      // Do not echo raw stderr: it can contain account details, local paths or credentials.
      if (error) return reject(new Error(`tdx ${args[0]} failed (${error.code || error.signal || 'unknown'}); check the active account and table permissions`));
      resolve({ stdout, stderr });
    });
  });
}
async function checkSchemas(raw, runner = runTdx) {
  const config = normalizeConfig(raw), schemas = {};
  for (const key of ['transactions', 'predictions', 'metrics']) {
    const result = await runner(['describe', `${config.database}.${config.tables[key]}`, '--json']);
    schemas[key] = parseResult(result.stdout, `${key} schema`).rows;
    // Fail immediately, before any query, if this table is missing required columns/types.
    const required = requiredColumns(config)[key];
    const present = new Set(schemas[key].map(row => row.column_name));
    const missing = required.filter(name => !present.has(name));
    if (missing.length) throw new Error(`${config.database}.${config.tables[key]} is missing required columns: ${missing.sort().join(', ')}`);
  }
  return { schemas, metricNames: validateSchemas(config, schemas) };
}

function numberValue(value) {
  if (typeof value === 'boolean' || value === null || value === undefined || value === '' || typeof value === 'object') return null;
  const number = typeof value === 'number' ? value : (typeof value === 'string' && NUMBER.test(value) ? Number(value) : NaN);
  return Number.isFinite(number) ? number : null;
}
function deriveWarnings(raw, queries, numericIssues = []) {
  const config = normalizeConfig(raw), warnings = [];
  const warn = (code, message, severity = 'warning') => warnings.push({ code, severity, message });
  const overview = (queries.overview || [])[0] || {};
  const checks = ['input_bad_ids', 'input_bad_amounts', 'input_bad_timestamps', 'missing_prediction_ids', 'duplicate_prediction_rows', 'invalid_cltv', 'negative_cltv', 'invalid_percentiles', 'orphan_prediction_customers'];
  if (config.model_type === 'bggg') checks.push('invalid_churn');
  for (const key of checks) {
    if (numberValue(overview[key])) warn(`quality_${key}`, `${key}: ${overview[key]}. Value analyses exclude invalid/negative CLTV and missing IDs; duplicate IDs are not silently deduplicated.`, 'error');
  }
  const age = numberValue(overview.days_since_last_purchase);
  if (age !== null && age > config.thresholds.freshness_warning_days) warn('stale_input', `Latest purchase is ${age} days before the query date; this is historical/stale input, not automatically a current forecast.`);
  if (!numberValue(overview.purchases)) warn('empty_input', 'No transaction rows.', 'error');
  if (!numberValue(overview.prediction_rows)) warn('empty_predictions', 'No prediction rows.', 'error');
  if ((numberValue(overview.total_predicted_value) || 0) <= 0) warn('zero_predicted_total', 'Total valid nonnegative predicted value is zero; value-share percentages are null.');
  const metrics = queries.metrics || [], required = requiredColumns(config).metrics;
  if (metrics.length !== 1) warn('metrics_row_count', `Expected one metrics row; found ${metrics.length}. No run selection was inferred.`, 'error');
  if (metrics.some(row => required.some(key => numberValue(row[key]) === null))) warn('invalid_metrics', 'A required metrics field is missing, null or non-finite.', 'error');
  if (config.model_type === 'bggg' && metrics.some(row => numberValue(row.churn_recall) !== null && numberValue(row.churn_recall) < 0.05)) {
    warn('low_churn_recall', "Holdout churn recall is below 5% at the service's operating threshold; do not treat this as a production-ready churn classifier.");
  }
  if (numericIssues.length) warn('non_finite_values', 'Non-finite or unsafe numeric values converted to null at: ' + numericIssues.slice(0, 20).join(', '), 'error');
  if (!config.currency) warn('unknown_currency', 'Currency is unspecified; monetary values use source amount units, with no currency symbol.', 'info');
  warn('forecast_anchor_unverified', "TD time is output write time, not a verified forecast start date. The service's forecast anchor is not inferred.", 'info');
  warn('thresholds_are_configured', 'Value/risk bands are descriptive defaults or configured thresholds, not validated campaign policies.', 'info');
  warn('eligibility_empirical', 'Coverage by distinct purchase days is descriptive. Four purchase days matched one BGGG test; it is not a universal eligibility rule.', 'info');
  warn('snapshot_not_atomic', 'Tables are read by separate queries, not an atomic snapshot. A concurrent workflow replacement can mix runs; table-to-model lineage and forecast anchor are not verified.', 'info');
  if (config.model_name || Object.keys(config.run_context).length) warn('labels_not_identity', 'Model name and run context are supplied labels, not verified table-to-model lineage.', 'info');
  return warnings;
}
async function collect(raw, options = {}) {
  const config = normalizeConfig(raw), runner = options.runner || runTdx;
  const { schemas, metricNames } = await checkSchemas(config, runner);
  const sqlQueries = buildQueries(config, metricNames);
  const queries = { risk_distribution: [], value_risk: [] }, queryLog = [], issues = [];
  // Sequential calls keep account load bounded and make query provenance unambiguous.
  // This is still NOT a transactional snapshot across queries/tables.
  for (const [name, sql] of Object.entries(sqlQueries)) {
    const started = Date.now(), startedAt = new Date().toISOString();
    const result = await runner(['query', '-d', config.database, '--limit', '200', '--json', sql]);
    const parsed = parseResult(result.stdout, name);
    queries[name] = parsed.rows;
    issues.push(...parsed.issues);
    const job = /Job ID:\s*([A-Za-z0-9_-]+)/i.exec(result.stderr || '');
    queryLog.push({ name, job_id: job ? job[1] : null, started_at: startedAt, duration_ms: Date.now() - started, row_count: parsed.rows.length, sql });
    if (options.verbose) console.error(`${name}: ${parsed.rows.length} rows (${Date.now() - started}ms)`);
  }
  return { schema_version: 1, generated_at: new Date().toISOString(), config, queries, schema: schemas, query_log: queryLog, warnings: deriveWarnings(config, queries, issues) };
}

function escapeHtml(value) {
  return String(value === null || value === undefined ? 'Not available' : value)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}
function formatNumber(value, decimals = 0, suffix = '') {
  const number = numberValue(value);
  return number === null ? 'Not available' : number.toLocaleString('en-US', { minimumFractionDigits: decimals, maximumFractionDigits: decimals }) + suffix;
}
function compact(value) {
  const number = numberValue(value);
  if (number === null) return 'N/A';
  for (const [divisor, suffix] of [[1e9, 'B'], [1e6, 'M'], [1e3, 'K']]) if (Math.abs(number) >= divisor) return formatNumber(number / divisor, 2) + suffix;
  return formatNumber(number, 2);
}
function rows(bundle, key) { return bundle.queries[key] || []; }
function first(bundle, key) { return rows(bundle, key)[0] || {}; }
function table(headers, values, caption = '') {
  const heading = headers.map(value => `<th scope='col'>${escapeHtml(value)}</th>`).join('');
  const body = values.map(row => '<tr>' + row.map(value => `<td>${escapeHtml(value)}</td>`).join('') + '</tr>').join('') || `<tr><td colspan='${headers.length}'>No observations available.</td></tr>`;
  return `<div class='table-wrap'><table>${caption ? `<caption>${escapeHtml(caption)}</caption>` : ''}<thead><tr>${heading}</tr></thead><tbody>${body}</tbody></table></div>`;
}
function barChart(labels, values, title, suffix = '') {
  const valid = labels.map((label, i) => [String(label), numberValue(values[i])]).filter(([, value]) => value !== null);
  if (!valid.length) return '<p>No valid observations available.</p>';
  const width = 800, left = 185, right = 120, height = valid.length * 38 + 22;
  const maximum = Math.max(...valid.map(([, value]) => Math.max(value, 0))) || 1;
  const parts = [`<svg viewBox='0 0 ${width} ${height}' role='img' aria-label='${escapeHtml(title)}'><title>${escapeHtml(title)}</title>`];
  valid.forEach(([label, value], i) => {
    const y = i * 38 + 8, barWidth = Math.max(value, 0) / maximum * (width - left - right);
    parts.push(`<text x='${left - 12}' y='${y + 18}' text-anchor='end' class='svg-label'>${escapeHtml(label)}</text>`,
      `<rect x='${left}' y='${y}' width='${width - left - right}' height='25' rx='4' fill='#e7efeb'/>`,
      `<rect x='${left}' y='${y}' width='${barWidth.toFixed(2)}' height='25' rx='4' fill='#197c83'/>`,
      `<text x='${width - right + 12}' y='${y + 18}' class='svg-label'>${escapeHtml(formatNumber(value, suffix ? 2 : 0, suffix))}</text>`);
  });
  return parts.join('') + '</svg>';
}
function findings(bundle) {
  const overview = first(bundle, 'overview'), quantiles = first(bundle, 'quantiles'), metrics = first(bundle, 'metrics');
  const config = bundle.config, t = config.thresholds, fmt = formatNumber;
  const facts = [
    `${fmt(overview.scored_customers)} customers scored out of ${fmt(overview.customers_in_transactions)} in the purchase base (${fmt(overview.coverage_pct, 2)}%). Unscored does not mean zero CLTV.`,
    `Total predicted ${config.horizon_months}-month value is ${fmt(overview.total_predicted_value, 2)} ${config.currency || 'source amount units (currency unconfirmed)'}. This is model output for scored customers, not observed sales or an all-customer revenue forecast.`,
    `Median predicted CLTV is ${fmt(quantiles.p50, 2)}, compared with mean ${fmt(overview.mean_cltv, 2)}; the 99th percentile is ${fmt(quantiles.p99, 2)}.`
  ];
  const base = numberValue(overview.customers_in_transactions), scored = numberValue(overview.scored_customers);
  if (base !== null && scored !== null) facts.push(`${fmt(Math.max(base - scored, 0))} input customers have no prediction (base minus all scored IDs; inspect orphan IDs before interpreting this difference). Dashboard totals cover only scored customers; excluded customers need a separate strategy, not a zero-value label.`);
  const coverage = rows(bundle, 'coverage');
  const belowFour = coverage.filter(row => ['1', '2', '3'].includes(row.purchase_day_band));
  const fourPlus = coverage.filter(row => ['4–5', '6–10', '11+'].includes(row.purchase_day_band));
  if (belowFour.length && fourPlus.length && belowFour.every(row => numberValue(row.scored_customers) === 0) && fourPlus.every(row => numberValue(row.customers) !== null && numberValue(row.customers) === numberValue(row.scored_customers))) {
    facts.push('In this snapshot, observed customers with one to three distinct purchase days are unscored and all observed customers with at least four purchase days are scored. This empirical cohort match does not prove a universal service eligibility rule.');
  }
  for (const group of rows(bundle, 'concentration')) if (numberValue(group.top_pct) === 10) facts.push(`The top 10% by predicted value contain ${fmt(group.customers)} customers and ${fmt(group.value_share_pct, 2)}% of total predicted value. This is concentration, not measured lift.`);
  const age = numberValue(overview.days_since_last_purchase);
  if (age !== null && age > t.freshness_warning_days) facts.push(`STALE INPUT: the last purchase is ${overview.last_purchase_utc || 'not available'} (${fmt(age)} days before the query date; warning threshold ${t.freshness_warning_days} days). A recent score-table write does not refresh transaction history or establish the forecast anchor.`);
  if (config.model_type === 'bggg') {
    const recall = numberValue(metrics.churn_recall);
    if (recall !== null) facts.push(`Holdout churn recall is ${fmt(100 * recall, 4)}% at the service-reported operating point. Do not equate value ranking performance with reliable churn classification.`);
    const high = rows(bundle, 'risk_distribution').find(row => row.risk_band === 'High');
    if (high) facts.push(`${fmt(high.customers)} scored customers fall in the configured high-risk band (churn probability at least ${fmt(100 * t.churn_high)}%). Risk bands are configured rules, not calibrated guarantees.`);
    const low = rows(bundle, 'risk_distribution').find(row => row.risk_band === 'Low');
    if (low && scored > 0 && numberValue(low.customers) !== null) facts.push(`${fmt(100 * numberValue(low.customers) / scored, 3)}% of scored customers fall below the low-risk cutoff (${fmt(100 * t.churn_low)}%). Such compressed probabilities do not demonstrate genuinely low business risk, especially with weak holdout recall.`);
    const retention = rows(bundle, 'value_risk').find(row => row.value_band === 'High' && row.risk_band === 'High');
    if (retention) facts.push(`The high-value/high-risk review cohort has ${fmt(retention.customers)} customers and ${fmt(retention.total_predicted_value, 2)} total predicted value. This sum is not expected loss or causal retention ROI.`);
  } else facts.push('Churn diagnostics are not applicable to FLAML. No churn probability is inferred or substituted.');
  if (rows(bundle, 'metrics').length !== 1) facts.push('The metrics table does not contain exactly one row. Every returned row is shown below; no latest run, best row, or metrics-to-predictions lineage was inferred.');
  return facts;
}

function buildSections(bundle) {
  const config = bundle.config, t = config.thresholds, fmt = formatNumber;
  const overview = first(bundle, 'overview'), quantiles = first(bundle, 'quantiles'), metrics = first(bundle, 'metrics');
  const currency = config.currency || 'source amount units; currency unconfirmed', h = config.horizon_months;
  const cards = [
    ['Scored customers', fmt(overview.scored_customers), `${fmt(overview.coverage_pct, 2)}% of input customers`],
    [`Predicted ${h}-month value`, compact(overview.total_predicted_value), currency],
    ['Median predicted CLTV', fmt(quantiles.p50, 2), currency],
    ['Normalized Gini', fmt(metrics.normalized_gini, 3), 'Holdout ranking metric; not accuracy %']
  ];
  let content = "<div class='kpis'>" + cards.map(([label, value, note]) => `<article class='card'><span>${escapeHtml(label)}</span><strong>${escapeHtml(value)}</strong><small>${escapeHtml(note)}</small></article>`).join('') + '</div>';
  content += "<article class='panel'><h3>What the outputs say</h3><ul>" + findings(bundle).map(fact => `<li>${escapeHtml(fact)}</li>`).join('') + '</ul></article>';
  const source = [
    ['Purchase history (configured timestamp; timezone unverified)', `${overview.first_purchase_utc || 'N/A'} → ${overview.last_purchase_utc || 'N/A'}`],
    ['History / input purchases', `${fmt(overview.history_months)} whole months / ${fmt(overview.purchases)}`],
    ['Predicted CLTV min / mean / max', `${fmt(overview.min_cltv, 2)} / ${fmt(overview.mean_cltv, 2)} / ${fmt(overview.max_cltv, 2)}`],
    ['Valid scored-value rows', fmt(overview.valid_value_rows)],
    ['Score-table write time UTC (not forecast anchor)', `${overview.score_write_time_min_utc || 'N/A'} → ${overview.score_write_time_max_utc || 'N/A'}`],
    ['Analysis query date', overview.checked_date],
    ['Database / model label (lineage unverified)', `${config.database} / ${config.model_name || 'not specified'}`],
    ['Transactions / metrics / predictions', `${config.tables.transactions} / ${config.tables.metrics} / ${config.tables.predictions}`],
    ['User / amount / timestamp columns', `${config.columns.user} / ${config.columns.amount} / ${config.columns.timestamp}`],
    ['Run context (user-supplied label)', JSON.stringify(config.run_context)]
  ];
  content += "<article class='panel'><h3>Scope and provenance</h3>" + table(['Setting', 'Value'], source) + '<p>Scored IDs include any orphan predictions; coverage can exceed 100% if source/output tables are inconsistent. Value aggregates count valid rows, not deduplicated customers. Snapshot reads are not atomic.</p></article>';
  const sections = [{ id: 'overview', title: 'Overview', content }];

  const concentration = rows(bundle, 'concentration');
  content = "<div class='two'><article class='panel'><h3>Value concentration</h3>" + barChart(concentration.map(row => `Top ${row.top_pct}%`), concentration.map(row => row.value_share_pct), 'Share of total predicted CLTV', '%') + '<p>Nested cohorts use ROW_NUMBER ranked by CLTV with ID tie-breaking. Cutoffs round up. These bars overlap; do not add them. Duplicate IDs remain rows and invalidate a unique-customer interpretation.</p></article>';
  content += "<article class='panel'><h3>Value quantiles</h3>" + table(['Percentile', 'Predicted CLTV'], ['p1', 'p10', 'p25', 'p50', 'p75', 'p90', 'p95', 'p99'].map(key => [key.toUpperCase(), fmt(quantiles[key], 2)])) + '<p>Approximate quantiles among valid scored values; not percentile-tier boundaries.</p></article></div>';
  content += "<article class='panel'><h3>Exact-rank concentration cohorts</h3>" + table(['Ranked cohort', 'Customers / valid rows', 'Total predicted value', 'Share of predicted value'], concentration.map(row => [`Top ${row.top_pct}%`, fmt(row.customers), fmt(row.predicted_value, 2), fmt(row.value_share_pct, 2, '%')])) + '<p>Exact-rank cohorts differ from rounded service-percentile tiers. For example, percentile ≥ 80 need not contain exactly 20% of customers.</p></article>';
  const distribution = rows(bundle, 'value_distribution');
  content += "<article class='panel'><h3>Predicted-value distribution</h3>" + barChart(distribution.map(row => row.bin_label), distribution.map(row => row.customers), 'Customers by predicted CLTV band') + table(['Amount band', 'Customers / valid rows', 'Total predicted value'], distribution.map(row => [row.bin_label, fmt(row.customers), fmt(row.total_predicted_value, 2)])) + `<p>Amount bands in ${escapeHtml(currency)}. Descriptive default edges: 0, 100, 500, 1,000, 2,500, 5,000, 10,000; snapshot edges: ${escapeHtml(config.value_bin_edges.join(', '))}. No currency conversion or guessing.</p></article>`;
  const deciles = rows(bundle, 'deciles'), bggg = config.model_type === 'bggg';
  content += "<article class='panel'><h3>Score percentile deciles</h3>" + table(['Decile (low → high)', 'Customers / valid rows', 'Mean CLTV', 'Total predicted value', ...(bggg ? ['Mean churn probability'] : [])], deciles.map(row => [row.decile, fmt(row.customers), fmt(row.mean_cltv, 2), fmt(row.total_predicted_value, 2), ...(bggg ? [fmt(row.mean_churn, 6)] : [])])) + '<p>Service percentile bands [0,10), …, [90,100]. These are not an observed-outcome lift chart; bucket sizes may differ because of percentile rounding/ties. Invalid values, IDs or percentiles are excluded.</p></article>';
  sections.push({ id: 'value', title: 'Value & concentration', content });

  if (bggg) {
    content = `<p class='callout'>Risk bands: Low &lt; ${escapeHtml(t.churn_low)}; Medium from ${escapeHtml(t.churn_low)} to below ${escapeHtml(t.churn_high)}; High ≥ ${escapeHtml(t.churn_high)}. Low value is below percentile ${escapeHtml(t.value_low_percentile)}; High value is at or above percentile ${escapeHtml(t.value_high_percentile)}. Descriptive defaults are 0.1 / 0.5 and percentiles 20 / 80, not trained thresholds or validated campaign policies.</p>`;
    content += "<article class='panel'><h3>Churn probability distribution</h3>" + table(['Risk band', 'Customers / valid rows', 'Total predicted value', 'Mean churn probability'], rows(bundle, 'risk_distribution').map(row => [row.risk_band, fmt(row.customers), fmt(row.total_predicted_value, 2), numberValue(row.mean_churn) === null ? 'N/A' : fmt(100 * numberValue(row.mean_churn), 4, '%')])) + '<p>Requires valid IDs, nonnegative finite CLTV and churn in [0,1]. Missing risk is not low risk.</p></article>';
    const matrix = rows(bundle, 'value_risk'), matrixRows = [];
    for (const value of ['Low', 'Medium', 'High']) {
      const row = [value];
      for (const risk of ['Low', 'Medium', 'High']) {
        const group = matrix.find(item => item.value_band === value && item.risk_band === risk);
        row.push(group ? `${fmt(group.customers)} customers · ${fmt(group.total_predicted_value, 2)} predicted value` : 'Not available');
      }
      matrixRows.push(row);
    }
    content += "<article class='panel'><h3>Value × churn review matrix</h3>" + table(['Value tier', 'Low risk', 'Medium risk', 'High risk'], matrixRows) + '<p>High value / high risk is a review cohort only. Predicted spend and churn probability are not independent; multiplying them is not validated lost revenue or retention benefit. Valid service percentiles and valid churn are both required.</p></article>';
    content += "<article class='panel'><h3>Value × churn cohort detail</h3>" + table(['Value tier', 'Risk band', 'Customers / valid rows', 'Total predicted value', 'Mean CLTV', 'Mean churn'], matrix.map(row => [row.value_band, row.risk_band, fmt(row.customers), fmt(row.total_predicted_value, 2), fmt(row.mean_cltv, 2), fmt(row.mean_churn, 6)])) + '</article>';
    content += "<article class='panel'><h3>Holdout churn diagnostics</h3>" + table(['Metric', 'Value (first returned metrics row)'], CHURN_METRICS.map(key => [key.replace(/_/g, ' '), fmt(metrics[key], 6)])) + '<p>Precision/recall depend on the service evaluation threshold. AUC reflects ranking, not calibration. Low predicted churn is not proof customers are safe. Check the all-metrics table and row-count warning before interpretation.</p></article>';
  } else content = "<article class='panel'><h3>Not applicable</h3><p>FLAML does not provide churn probabilities in this template. Churn charts and value/risk cohorts are intentionally omitted.</p></article>";
  sections.push({ id: 'risk', title: 'Churn & review cohorts', content });

  content = "<article class='panel'><h3>Coverage by distinct purchase days</h3>" + table(['Purchase days', 'Input customers', 'Scored customers', 'Coverage'], rows(bundle, 'coverage').map(row => [row.purchase_day_band, fmt(row.customers), fmt(row.scored_customers), fmt(row.coverage_pct, 2, '%')])) + '<p>Coverage is empirical for this model and input. Do not assume min_transactions counts raw rows or that unscored customers have zero value. Four purchase days matched one BGGG test, not a global eligibility rule. Distinct dates use TRY_CAST of the configured timestamp; timezone assumptions must be confirmed.</p></article>';
  const qualityKeys = ['input_bad_ids', 'input_bad_amounts', 'input_bad_timestamps', 'missing_prediction_ids', 'duplicate_prediction_rows', 'invalid_cltv', 'negative_cltv', 'invalid_percentiles', 'orphan_prediction_customers', ...(bggg ? ['invalid_churn'] : [])];
  content += "<div class='two'><article class='panel'><h3>Data and output checks</h3>" + table(['Check', 'Rows / customers'], qualityKeys.map(key => [key.replace(/_/g, ' '), fmt(overview[key])])) + '<p>Use these checks before interpreting value. Input amount checks include zero, negative and non-finite amounts. Negative predictions are reported, not silently clamped. Duplicate IDs are not silently deduplicated.</p></article>';
  const metricNames = [...VALUE_METRICS, ...(bggg ? CHURN_METRICS : [])];
  const metricRows = rows(bundle, 'metrics').flatMap((row, i) => metricNames.map(key => [i + 1, key.replace(/_/g, ' '), fmt(row[key], 6)]));
  content += "<article class='panel'><h3>All holdout metrics</h3>" + table(['Returned row', 'Metric', 'Value'], metricRows) + '<p>All returned rows are shown; no run selection is inferred. RMSE and MAE retain the amount unit. Normalized Gini is a ranking metric, not an accuracy percentage. Holdout metrics and full-history predictions represent different evaluation contexts.</p></article></div>';
  content += "<article class='panel'><h3>Collector warnings</h3>" + table(['Severity', 'Code', 'Message'], bundle.warnings.map(warning => [warning.severity, warning.code, warning.message])) + '</article>';
  content += "<article class='panel'><h3>Audit trail</h3>" + table(['Query', 'TD job'], bundle.query_log.map(record => [record.name, record.job_id || 'not returned'])) + '<p>Aggregate results only. Optional JSON snapshot contains config, schemas, rendered SQL and query provenance; no raw stderr, local file paths or credentials are included by the live collector. Tables are not an atomic snapshot. No outcome trend, prior-run delta, confidence interval, model lineage, or forecast anchor is invented from table write timestamps.</p></article>';
  sections.push({ id: 'quality', title: 'Coverage, quality & provenance', content });
  return sections;
}

// Only known aggregate aliases enter a rendered/exported snapshot, including in
// offline mode. Accidentally supplied customer-level columns are never exported.
const QUERY_FIELDS = {
  overview: ['purchases', 'customers_in_transactions', 'first_purchase_utc', 'last_purchase_utc', 'history_months', 'days_since_last_purchase', 'checked_date', 'input_bad_ids', 'input_bad_amounts', 'input_bad_timestamps', 'prediction_rows', 'scored_customers', 'valid_value_rows', 'missing_prediction_ids', 'duplicate_prediction_rows', 'invalid_cltv', 'negative_cltv', 'invalid_percentiles', 'invalid_churn', 'total_predicted_value', 'mean_cltv', 'min_cltv', 'max_cltv', 'score_write_time_min_utc', 'score_write_time_max_utc', 'coverage_pct', 'orphan_prediction_customers'],
  quantiles: ['p1', 'p10', 'p25', 'p50', 'p75', 'p90', 'p95', 'p99'],
  concentration: ['top_pct', 'customers', 'predicted_value', 'value_share_pct'],
  deciles: ['decile', 'customers', 'mean_cltv', 'total_predicted_value', 'mean_churn'],
  value_distribution: ['bin_index', 'bin_label', 'customers', 'total_predicted_value'],
  coverage: ['purchase_day_band', 'customers', 'scored_customers', 'coverage_pct'],
  risk_distribution: ['risk_band', 'customers', 'total_predicted_value', 'mean_churn'],
  value_risk: ['value_band', 'risk_band', 'customers', 'total_predicted_value', 'mean_cltv', 'mean_churn']
};
function prepareBundle(raw) {
  if (!isObject(raw) || raw.schema_version !== 1) throw new Error('Unsupported analysis bundle schema_version; expected 1');
  const config = normalizeConfig(raw.config);
  if (!isObject(raw.queries)) throw new Error('Analysis bundle queries must be an object of aggregate row arrays');
  const issues = [], queries = { risk_distribution: [], value_risk: [] };
  let omittedFields = false;
  for (const key of Object.keys(buildQueries(config))) {
    const values = raw.queries[key] === undefined ? [] : raw.queries[key];
    if (!Array.isArray(values) || values.some(row => !isObject(row))) throw new Error(`Analysis ${key} must be a JSON row array`);
    const allowed = key === 'metrics' ? requiredColumns(config).metrics : QUERY_FIELDS[key];
    const aggregateRows = values.map(row => Object.fromEntries(Object.entries(row).filter(([field, value]) => {
      const keep = allowed.includes(field);
      if (!keep) omittedFields = true;
      if (keep && value !== null && typeof value === 'object') throw new Error(`Analysis ${key}.${field} must be a scalar aggregate`);
      return keep;
    })));
    queries[key] = normalizeNumbers(aggregateRows, issues, key);
  }
  const suppliedWarnings = Array.isArray(raw.warnings) ? raw.warnings.filter(isObject).map(warning => ({ code: String(warning.code || 'supplied_warning'), severity: String(warning.severity || 'warning'), message: String(warning.message || '') })) : [];
  const derived = deriveWarnings(config, queries, issues);
  if (omittedFields) derived.push({ code: 'unexpected_result_fields', severity: 'warning', message: 'Unrecognized result columns were omitted. Only the known aggregate dashboard fields are rendered or included in its data snapshot.' });
  const codes = new Set(derived.map(warning => warning.code));
  return {
    schema_version: 1, generated_at: raw.generated_at || null, config, queries,
    schema: isObject(raw.schema) ? raw.schema : {},
    query_log: Array.isArray(raw.query_log) ? raw.query_log.filter(isObject).map(record => ({
      name: String(record.name || 'unknown'), job_id: record.job_id || null,
      ...(typeof record.sql === 'string' ? { sql: record.sql } : {}),
      ...(typeof record.started_at === 'string' ? { started_at: record.started_at } : {}),
      ...(numberValue(record.duration_ms) !== null ? { duration_ms: numberValue(record.duration_ms) } : {}),
      ...(numberValue(record.row_count) !== null ? { row_count: numberValue(record.row_count) } : {})
    })) : [],
    warnings: [...derived, ...suppliedWarnings.filter(warning => !codes.has(warning.code))]
  };
}
function renderHtml(raw, template) {
  const bundle = prepareBundle(raw), sections = buildSections(bundle), config = bundle.config;
  if (typeof template !== 'string' || !template.includes('{{DASHBOARD_CONTENT}}')) throw new Error('HTML shell must contain DASHBOARD_CONTENT runtime token');
  const title = config.title || 'CLTV · Value & customer health';
  const tokens = {
    DASHBOARD_TITLE: escapeHtml(title),
    DASHBOARD_MODEL: escapeHtml(config.model_type.toUpperCase()),
    DASHBOARD_SUBTITLE: escapeHtml(`${config.horizon_months}-month model output · snapshot generated ${bundle.generated_at || 'not available'}. Aggregate analysis only. No activation or customer-level exports.`),
    DASHBOARD_NAV: sections.map(section => `<a href='#${section.id}'>${escapeHtml(section.title)}</a>`).join(''),
    DASHBOARD_CONTENT: sections.map(section => `<section id='${section.id}'><h2>${escapeHtml(section.title)}</h2>${section.content}</section>`).join('')
  };
  // One pass: user labels cannot inject new template substitutions. Escape braces in
  // data so even a literal token-looking label cannot leave unresolved runtime tokens.
  const output = template.replace(/\{\{([^{}]+)\}\}/g, (_, key) => {
    if (!Object.hasOwn(tokens, key)) throw new Error(`Unknown HTML runtime token: ${key}`);
    return tokens[key].replace(/\{/g, '&#123;').replace(/\}/g, '&#125;');
  });
  if (/\{\{[^{}]*\}\}/.test(output)) throw new Error('Unresolved HTML runtime tokens');
  return output;
}

function resolveWorkRoot(cwd) {
  const resolved = path.resolve(cwd), parts = resolved.split(path.sep), index = parts.lastIndexOf('agent_outputs');
  return index > 0 ? (parts.slice(0, index).join(path.sep) || path.sep) : resolved;
}
function usage() {
  return `CLTV Summary Dashboard (Node standard library, active TD account)

Usage:
  node generate-data.js <sink_database> [project_slug] [project_name] [options]

Defaults: slug cltv; display name title-cased slug; horizon 6; model bggg;
  tables cltv_transactions / cltv_metrics / cltv_predictions;
  columns user_id / amount / timestamp. Model label and currency are unspecified.

Options:
  --horizon N                Integer months, 1..120; must match trained output
  --model-type bggg|flaml     FLAML never queries a churn column
  --model-name LABEL         Display label only, not verified model lineage
  --transactions-table NAME  Simple table identifier in sink_database
  --metrics-table NAME       Simple table identifier in sink_database
  --predictions-table NAME   Simple table identifier in sink_database
  --user-column NAME         Simple column identifier
  --amount-column NAME       Simple numeric column identifier
  --timestamp-column NAME    Simple column identifier (TRY_CAST to TIMESTAMP)
  --currency LABEL           Optional confirmed source amount unit, no conversion
  -o, --output FILE          HTML output; default:
                            agent_outputs/<project_slug>/dashboards/cltv_summary_dashboard.html
  -t, --template HTML        HTML shell; default beside this script
  --data-file JSON           Existing schema_version 1 aggregate bundle, fully offline
                            Bundle source/model settings must match explicit CLI settings
  --data-output JSON         Optional aggregate audit snapshot (config, SQL, job IDs)
  --dry-run                  Print config + rendered SQL JSON; no TD calls or writes
  --overwrite                Explicitly allow replacing HTML / data-output files
  -v, --verbose              Print query row counts and timings to stderr
  -h, --help                 Show help

Bands are descriptive defaults: churn .1/.5, value percentiles 20/80;
  amount edges [0,100,500,1000,2500,5000,10000]. No activation or customer export.
  Run from the work directory (inside agent_outputs, its parent work root is used).
`;
}
function parseArgs(argv, cwd = process.cwd()) {
  const valueOptions = {
    '--horizon': 'horizon_months', '--model-type': 'model_type', '--model-name': 'model_name', '--currency': 'currency',
    '--transactions-table': 'tables.transactions', '--metrics-table': 'tables.metrics', '--predictions-table': 'tables.predictions',
    '--user-column': 'columns.user', '--amount-column': 'columns.amount', '--timestamp-column': 'columns.timestamp',
    '-o': 'output', '--output': 'output', '-t': 'template', '--template': 'template', '--data-file': 'dataFile', '--data-output': 'dataOutput'
  };
  const flags = { '--dry-run': 'dryRun', '--overwrite': 'overwrite', '--verbose': 'verbose', '-v': 'verbose' };
  const positional = [], options = { dryRun: false, overwrite: false, verbose: false }, overrides = {};
  let help = false, literal = false;
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (!literal && arg === '--') { literal = true; continue; }
    if (!literal && (arg === '-h' || arg === '--help')) { help = true; continue; }
    if (!literal && Object.hasOwn(flags, arg)) { options[flags[arg]] = true; continue; }
    if (!literal && Object.hasOwn(valueOptions, arg)) {
      const value = argv[++i], key = valueOptions[arg];
      if (value === undefined || value === '' || value.startsWith('-')) throw new Error(`Missing value for ${arg}`);
      if (['output', 'template', 'dataFile', 'dataOutput'].includes(key)) options[key] = path.resolve(cwd, value);
      else if (key.includes('.')) {
        const [group, name] = key.split('.');
        overrides[group] = { ...overrides[group], [name]: value };
      } else if (key === 'horizon_months') {
        if (!/^[1-9]\d*$/.test(value)) throw new Error('--horizon must be an integer between 1 and 120');
        overrides[key] = Number(value);
      } else overrides[key] = value;
      continue;
    }
    if (!literal && arg.startsWith('-')) throw new Error(`Unknown option: ${arg}`);
    positional.push(arg);
  }
  if (help) return { help: true };
  if (positional.length < 1 || positional.length > 3) throw new Error('Expected <sink_database> [project_slug] [project_name]; use --help');
  const [database, projectSlug = 'cltv', suppliedName] = positional;
  if (!/^[A-Za-z0-9][A-Za-z0-9_-]{0,99}$/.test(projectSlug)) throw new Error('project_slug must be 1–100 letters, numbers, underscores or hyphens (no paths)');
  const projectName = suppliedName || projectSlug.split(/[-_]/).filter(Boolean).map(word => word[0].toUpperCase() + word.slice(1)).join(' ');
  if (projectName.length > 160) throw new Error('project_name must be at most 160 characters');
  overrides.database = database;
  const config = normalizeConfig({ ...overrides, title: `${projectName} · CLTV value & customer health` });
  const outputPath = options.output || path.join(resolveWorkRoot(cwd), 'agent_outputs', projectSlug, 'dashboards', 'cltv_summary_dashboard.html');
  return { ...options, help: false, config, overrides, projectSlug, projectName, suppliedName: suppliedName !== undefined,
    outputPath, templatePath: options.template || path.join(__dirname, 'dashboard_template.html') };
}
function offlineBundle(raw, options) {
  const bundle = prepareBundle(raw), overrides = options.overrides;
  // An offline bundle is evidence, not a re-labelable source. Fail on explicit
  // source/model identity mismatches rather than silently changing the analysis.
  for (const key of ['database', 'horizon_months', 'model_type']) {
    if (Object.hasOwn(overrides, key) && overrides[key] !== bundle.config[key]) throw new Error(`--data-file config mismatch: ${key}`);
  }
  for (const group of ['tables', 'columns']) for (const [key, value] of Object.entries(overrides[group] || {})) {
    if (value !== bundle.config[group][key]) throw new Error(`--data-file config mismatch: ${group}.${key}`);
  }
  for (const key of ['model_name', 'currency']) if (Object.hasOwn(overrides, key)) bundle.config[key] = overrides[key];
  if (options.suppliedName) bundle.config.title = options.config.title;
  bundle.warnings.push({ code: 'offline_bundle', severity: 'info', message: 'Offline aggregate bundle: no TD access or live schema verification was performed. Snapshot dates, labels, results and supplied warnings come from the file.' });
  return prepareBundle(bundle);
}
function assertOutputPaths(options) {
  const targets = [options.outputPath, ...(options.dataOutput ? [options.dataOutput] : [])];
  const inputs = [options.templatePath, ...(options.dataFile ? [options.dataFile] : []), __filename];
  const canonical = filename => {
    let existing = path.resolve(filename), suffix = [];
    while (!fs.existsSync(existing)) {
      const parent = path.dirname(existing);
      if (parent === existing) break;
      suffix.unshift(path.basename(existing)); existing = parent;
    }
    return path.join(fs.realpathSync(existing), ...suffix);
  };
  const normalized = targets.map(canonical);
  if (new Set(normalized).size !== normalized.length) throw new Error('HTML and data-output must be distinct files');
  if (normalized.some(target => inputs.map(canonical).includes(target))) throw new Error('Output must not overwrite the script, template or input bundle');
  for (const target of targets) {
    // lstat also catches a dangling symlink. Never follow output symlinks.
    let info;
    try { info = fs.lstatSync(target); } catch (error) { if (error.code !== 'ENOENT') throw error; }
    if (info && (!info.isFile() || info.isSymbolicLink())) throw new Error('Output must be a regular file, not a directory or symlink');
    if (info && !options.overwrite) throw new Error('Output exists and is not overwritten without --overwrite');
  }
}
async function main(argv = process.argv.slice(2), dependencies = {}) {
  const options = parseArgs(argv, dependencies.cwd || process.cwd());
  if (options.help) { console.log(usage()); return 0; }
  // Dry-run intentionally does not read even --data-file or the HTML template.
  if (options.dryRun) {
    console.log(JSON.stringify({ schema_version: 1, config: options.config, queries: buildQueries(options.config), note: 'No TD calls or filesystem writes. Schema checks deferred; data-file not read.' }, null, 2));
    return 0;
  }
  assertOutputPaths(options); // Refuse existing output BEFORE any TD calls.
  const template = fs.readFileSync(options.templatePath, 'utf8');
  // Validate shell tokens before spending time on queries (still no writes).
  const shellTokens = [...template.matchAll(/\{\{([^{}]+)\}\}/g)].map(match => match[1]);
  if (!shellTokens.includes('DASHBOARD_CONTENT') || shellTokens.some(key => !['DASHBOARD_TITLE', 'DASHBOARD_MODEL', 'DASHBOARD_SUBTITLE', 'DASHBOARD_NAV', 'DASHBOARD_CONTENT'].includes(key))) throw new Error('Unsupported HTML shell runtime tokens');
  const bundle = options.dataFile
    ? offlineBundle(JSON.parse(fs.readFileSync(options.dataFile, 'utf8')), options)
    : await collect(options.config, { runner: dependencies.runner || runTdx, verbose: options.verbose });
  const prepared = prepareBundle(bundle), html = renderHtml(prepared, template);
  assertOutputPaths(options);
  // Exclusive creation by default closes the common accidental-overwrite race.
  const outputs = [[options.outputPath, html]];
  if (options.dataOutput) outputs.push([options.dataOutput, JSON.stringify(prepared, null, 2) + '\n']);
  for (const [filename, contents] of outputs) {
    fs.mkdirSync(path.dirname(filename), { recursive: true });
    fs.writeFileSync(filename, contents, { encoding: 'utf8', flag: options.overwrite ? 'w' : 'wx', mode: 0o600 });
  }
  console.log(`Dashboard generated: ${options.outputPath}`);
  if (options.dataOutput) console.log(`Aggregate snapshot generated: ${options.dataOutput}`);
  return 0;
}

module.exports = {
  DEFAULTS, VALUE_METRICS, CHURN_METRICS, SQL_TEMPLATES,
  identifier, normalizeConfig, queryReplacements, assertSelect, buildQueries,
  normalizeNumbers, parseResult, requiredColumns, validateSchemas, runTdx, checkSchemas,
  numberValue, deriveWarnings, collect, escapeHtml, formatNumber, compact, table, barChart,
  findings, buildSections, prepareBundle, renderHtml, resolveWorkRoot, usage, parseArgs,
  offlineBundle, assertOutputPaths, main
};
if (require.main === module) {
  main().catch(error => { console.error(`Error: ${error.message}`); process.exitCode = 1; });
}
