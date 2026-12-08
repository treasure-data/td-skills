# External metadata availability

## Studio connector

The current Treasure AI Studio connector does not expose `externalMetadata`. A missing field in the connector response does not mean that the source recording has no external metadata.

- Do not send an unsupported metadata filter, claim client-side metadata matching, or fetch unrelated transcripts to discover a key.
- For a request such as `opportunityId=00042`, explain the limitation and ask for a recording ID, title, or date. These alternatives identify candidates, not a verified metadata match.
- A connector change is needed before this skill can inspect metadata keys or verify an exact key/value match through the connector. Recheck the action's current schema when support changes; do not assume support from the underlying API or CDP schema.

## CDP export

The exported `recordings.external_metadata` column is separate from the Studio connector. If the user explicitly chooses CDP, follow `ai-voice-cdp-table-guide` and its database access, organization, preview, and selected-recording scope checks before reading metadata. Do not silently change sources.

Keys are user-defined. Preserve exact identifier strings, including leading zeros and case, and parse JSON without evaluation. Missing or malformed metadata is not proof of an entity match. An identifier alone does not establish authorization, CRM status, or external-system outcomes.

Scoped SQL is in [the table guide's query examples](../../ai-voice-cdp-table-guide/references/queries.md#11-inspect-external-metadata-on-selected-recordings).
