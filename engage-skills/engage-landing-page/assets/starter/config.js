/* ============================================================
 * Landing page → Treasure Data settings (the only file to edit per account)
 *
 * mode:
 *   "p13n"   — RT 2.0 Personalization API /public endpoint. Row is stored AND
 *              fires RT 2.0 journeys / triggers. Needs p13n_token.
 *   "ingest" — streaming Ingestion API (records.in). Row is stored only;
 *              it does NOT trigger RT journeys.
 *              (Live sends verified on us01 and ap01; other regions use the same
 *              <region>.p13n.in / <region>.records.in host pattern.)
 *
 * write_key: a WRITE-ONLY API key, key only (no "TD1 " prefix).
 * It is public to anyone who views the page source.
 * ============================================================ */
window.LP_CONFIG = {
  mode: "ingest",
  region: "us01",                       // us01 | eu01 | ap01 | ap02 | ap03
  database: "my_database",
  table: "form_responses",
  write_key: "REPLACE_WITH_WRITE_ONLY_API_KEY",
  p13n_token: "",                       // "ACCOUNT_ID/INSTANCE/TOKEN" for mode "p13n"
  form_id: "my_form",                   // stored in every row
  default_lang: "en"
};
