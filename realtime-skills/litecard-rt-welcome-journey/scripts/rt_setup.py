"""RT 2.0 setup for the Litecard welcome flow on an existing parent segment. Idempotent: re-running skips what exists.

Steps (pass names to run a subset; default = table setting keyevents redeploy p13n):
  table      create the Litecard event table (raw externalId -> column external_id) + litecard_link_log +
             litecard_pass_backfill if missing, and set their schemas (run BEFORE registering the webhook)
  setting    PATCH realtime_setting: stitching keys [<MASTER_KEY>, externalId], event table, imported attrs, extLookupKey
  keyevents  litecard_card_download / litecard_card_remove / wallet_link / rt_lookup_probe
  redeploy   re-PATCH the unchanged realtime_setting (creating key events does NOT redeploy RT), wait for status ok
  p13n       public p13n service with two tokens (link = workflow, probe = tests) + the probe personalization
  secret     set workflow secret p13n.token (<account>/<instance>/<link token>) on LINK_PROJECT (value never printed)
  retire     after testing: delete the probe personalization + probe token, REDEPLOY RT (deletions only take effect after a
             redeploy), and, if WK is set, verify that a PROBE_LOOKUP returns no profile data

Probe exposure: the probe personalization answers a PROBE_LOOKUP with PROBE_ATTRS of the matched profile. Default =
the member-id column only (no name, no address). Calling it needs a write-only API key AND a token of the service; tokens
are service-wide (the link token can read the probe too), so the control is the personalization itself: retire it after
testing. Verified: after `retire` (delete + redeploy) the service returns {"offers": {}} for any id.

Env (required): PS_ID, TD_ACCOUNT, DB, SITE (us01 | ap01)
Env (optional): TABLE (litecard_events), MASTER_KEY (email), MEMBER_ID_ATTR (member_id), IMPORTED_ATTRS (comma list of PS
  master columns; include MASTER_KEY, MEMBER_ID_ATTR, the name and the send-address columns), PROBE_ATTRS (default
  MEMBER_ID_ATTR), SERVICE_NAME (litecard_public), LINK_PROJECT (litecard_wallet_link)
Prints ids only. No secrets are written or printed.
"""
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tdapi import SetupError, check, request, site  # noqa: E402

E = os.environ
HOSTS = site(E.get("SITE", ""))
PS = check(E.get("PS_ID"), "numeric id", "PS_ID")
ACCOUNT = check(E.get("TD_ACCOUNT"), "account", "TD_ACCOUNT")
DB = check(E.get("DB"), "name", "DB")
TABLE = check(E.get("TABLE", "litecard_events"), "name", "TABLE")
MASTER_KEY = check(E.get("MASTER_KEY", "email"), "name", "MASTER_KEY")
MEMBER_ID_ATTR = check(E.get("MEMBER_ID_ATTR", "member_id"), "name", "MEMBER_ID_ATTR")
IMPORTED = [check(a.strip(), "name", "IMPORTED_ATTRS")
            for a in E.get("IMPORTED_ATTRS", f"{MASTER_KEY},{MEMBER_ID_ATTR},full_name").split(",") if a.strip()]
PROBE = [check(a.strip(), "name", "PROBE_ATTRS") for a in E.get("PROBE_ATTRS", MEMBER_ID_ATTR).split(",") if a.strip()]
SERVICE_NAME = E.get("SERVICE_NAME", "litecard_public")
LINK_TOKEN, PROBE_TOKEN = "litecard_link", "litecard_probe"
LINK_PROJECT = E.get("LINK_PROJECT", "litecard_wallet_link")
PROBE_NAME = "litecard_profile_probe"
if MEMBER_ID_ATTR not in IMPORTED or MASTER_KEY not in IMPORTED:
    raise SetupError("IMPORTED_ATTRS must include MASTER_KEY and MEMBER_ID_ATTR")
if set(PROBE) - set(IMPORTED):
    raise SetupError("PROBE_ATTRS must be a subset of IMPORTED_ATTRS")

# Litecard webhook keys (raw) -> TD column. RT reads the RAW keys; TD columns are lower case.
# The raw MASTER_KEY (sent only by the link workflow / tests) lands in <key>_link, so it never mixes with Litecard rows.
SCHEMA = [["event", "string", "event"], ["externalId", "string", "external_id"], ["cardId", "string", "card_id"],
          ["timestamp", "string", "timestamp"], ["deviceType", "string", "device_type"], ["status", "string", "status"],
          ["templateId", "string", "template_id"], ["templateName", "string", "template_name"], ["data", "string", "data"],
          ["eventId", "string", "eventid"], [MASTER_KEY, "string", f"{MASTER_KEY}_link"],
          ["forwarded_by", "string", "forwarded_by"]]
AUX = {  # created empty if missing; used by the link workflow
    "litecard_link_log": [["external_id", "string", "external_id"], ["member_key", "string", "member_key"],
                          ["session_id", "string", "session_id"]],
    "litecard_pass_backfill": [["external_id", "string", "external_id"]],  # passes that existed before the webhook
}


def td(method, path, form=None):
    return request(HOSTS["td"], path, method, form=form)[1]


def cdp(method, path, body=None, ok_codes=None):
    return request(HOSTS["cdp"], path, method, body=body, ok_codes=ok_codes)[1]


def step_table():
    names = [t["name"] for t in td("GET", f"/v3/table/list/{DB}")["tables"]]
    for t, schema in [(TABLE, SCHEMA)] + list(AUX.items()):
        if t not in names:
            td("POST", f"/v3/table/create/{DB}/{t}/log", form={})
            print(f"table {DB}.{t}: created")
        td("POST", f"/v3/table/update-schema/{DB}/{t}", form={"schema": json.dumps(schema)})
    print(f"tables ok; {DB}.{TABLE} maps raw externalId -> external_id")


def get_setting():
    return cdp("GET", f"/audiences/{PS}/realtime_setting")


def wait_ok(label, timeout=900):
    t0 = time.time()
    while True:
        s = get_setting()
        st = (s.get("statusDetailed") or {}).get("status") or s.get("status")
        if st == "ok":
            print(f"{label}: status ok after {int(time.time() - t0)} s, instance {s.get('instanceId')}")
            return s
        if time.time() - t0 > timeout:
            raise SetupError(f"{label}: RT status still '{st}' after {timeout} s")
        time.sleep(15)


def step_setting():
    s = get_setting()
    print("before:", s.get("status"), "instance", repr(s.get("instanceId")))
    keys = [k["name"] for k in s.get("keyColumns", [])]
    if keys and set(keys) - {MASTER_KEY, "externalId"}:
        raise SetupError(f"PS already has stitching keys {keys}: merge by hand (keys can't be deleted after launch)")
    tables = {(t["database"], t["table"]) for t in s.get("eventTables", [])} | {(DB, TABLE)}
    attrs = {b["column"]: b for b in s.get("batchAttributes", [])}
    for c in IMPORTED:
        attrs.setdefault(c, {"column": c, "name": c})
    cdp("PATCH", f"/audiences/{PS}/realtime_setting", {
        "keyColumns": [{"name": n, "validRegexp": None, "invalidTexts": [], "internal": False} for n in (MASTER_KEY, "externalId")],
        "eventTables": [{"database": d, "table": t} for d, t in sorted(tables)],
        "batchAttributes": list(attrs.values()), "extLookupKey": MASTER_KEY})
    s = wait_ok("setting")
    if s.get("extLookupKey") != MASTER_KEY:
        raise SetupError(f"extLookupKey is {s.get('extLookupKey')!r}, expected {MASTER_KEY!r}: imported attributes won't load")


def col(column, value, kind="Equal", negate=False):
    return {"type": "Column", "column": column, "operator": {"not": negate, "rightValue": value, "type": kind}}


def with_ext_id(event):
    return {"type": "And", "conditions": [col("event", event), col("externalId", "", "IsNull", True),
                                          col("externalId", "", "Equal", True)]}


KEY_EVENTS = {"litecard_card_download": with_ext_id("CARD_DOWNLOAD"), "litecard_card_remove": with_ext_id("CARD_REMOVE"),
              "wallet_link": {"type": "And", "conditions": [col("event", "WALLET_LINK")]},
              "rt_lookup_probe": {"type": "And", "conditions": [col("event", "PROBE_LOOKUP")]}}


def key_events():
    return {k["name"]: k for k in cdp("GET", f"/audiences/{PS}/realtime_key_events").get("data", [])}


def step_keyevents():
    have = key_events()
    for name, rule in KEY_EVENTS.items():
        if name in have:
            print(f"key event {name}: exists {have[name]['id']}")
            continue
        r = cdp("POST", f"/audiences/{PS}/realtime_key_events",
                {"name": name, "databaseName": DB, "tableName": TABLE, "filterRule": rule})
        print(f"key event {name}: created {(r.get('data') or r).get('id')}")


def step_redeploy():
    s = get_setting()
    cdp("PATCH", f"/audiences/{PS}/realtime_setting", {k: s[k] for k in ("keyColumns", "eventTables", "batchAttributes", "extLookupKey")})
    time.sleep(5)
    wait_ok("redeploy")


def services():
    return {x["name"]: x for x in cdp("GET", f"/audiences/{PS}/realtime_personalization_services").get("data", [])}


def service():
    svc = services().get(SERVICE_NAME)
    if not svc:
        raise SetupError(f"p13n service {SERVICE_NAME} not found: run the p13n step first")
    return svc


def probes():
    return [p for p in cdp("GET", f"/entities/parent_segments/{PS}/realtime_personalizations").get("data", [])
            if p.get("attributes", {}).get("name") == PROBE_NAME]


def step_p13n():
    svc = services().get(SERVICE_NAME)
    if not svc:
        cdp("POST", f"/audiences/{PS}/realtime_personalization_services",
            {"name": SERVICE_NAME, "description": "Litecard wallet link (workflow) + temporary probe (tests)", "public": True})
        svc = service()
    if not svc.get("public"):
        raise SetupError(f"service {SERVICE_NAME} exists but is private (can't be changed): pick another SERVICE_NAME")
    for tname in (LINK_TOKEN, PROBE_TOKEN):
        if not any(t["name"] == tname for t in svc.get("tokens", [])):
            cdp("POST", f"/audiences/{PS}/realtime_personalization_services/{svc['id']}/tokens", {"name": tname})
    svc = service()
    print(f"p13n service {svc['id']} (public), tokens {[(t['id'], t['name']) for t in svc['tokens']]}")
    if probes():
        print(f"personalization {PROBE_NAME}: exists {probes()[0]['id']}")
        return
    attrs = {a.get("identifier"): a for a in cdp("GET", f"/audiences/{PS}/realtime_attributes").get("data", [])}
    missing = [n for n in PROBE if n not in attrs]
    if missing:
        raise SetupError(f"RT attributes {missing} not found: run the setting step (and the PS) first")
    root = cdp("GET", f"/audiences/{PS}")["rootFolderId"]
    payload = [{"realtimeAttributeId": attrs[n]["id"], "outputName": n} for n in PROBE]
    r = cdp("POST", "/entities/realtime_personalizations", {
        "attributes": {"audienceId": PS, "name": PROBE_NAME,
                       "description": f"TEMPORARY test probe: returns {PROBE} of the profile of a PROBE_LOOKUP event. "
                                      "Delete after testing (rt_setup.py retire).",
                       "sections": [{"name": "profile",
                                     "entryCriteria": {"name": "entry", "description": None,
                                                       "keyEventCriteria": {"keyEventId": key_events()["rt_lookup_probe"]["id"],
                                                                            "keyEventFilters": None},
                                                       "profileCriteria": None, "acceptUnknownProfiles": True},
                                     "payload": {"p1": {"type": "ResponseNode", "name": "payload", "description": None,
                                                        "definition": {"attributePayload": payload, "segmentPayload": None,
                                                                       "stringBuilder": None}}},
                                     "includeSensitive": False}]},
        "relationships": {"parentFolder": {"data": {"id": root, "type": "folder-segment"}}}})
    print(f"personalization {PROBE_NAME}: created {r['data']['id']} (exposes {PROBE} only)")


def wp13n_token(name=LINK_TOKEN):
    """<account>/<instance>/<token value> for the named token. Returned, never printed."""
    inst = get_setting()["instanceId"]
    toks = [t for t in service()["tokens"] if t["name"] == name]
    if not toks:
        raise SetupError(f"token {name} not found on {SERVICE_NAME} (retired? re-run the p13n step)")
    return f"{ACCOUNT}/{inst}/{toks[0]['value']}"


def step_secret():
    r = subprocess.run(["tdx", "wf", "secrets", "set", LINK_PROJECT, f"p13n.token={wp13n_token(LINK_TOKEN)}"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise SetupError(f"setting p13n.token on {LINK_PROJECT} failed: {r.stderr[-300:]}")
    print(f"secret p13n.token on {LINK_PROJECT}: set")


def step_retire():
    for p in probes():
        cdp("DELETE", f"/entities/realtime_personalizations/{p['id']}")
        print(f"personalization {PROBE_NAME} {p['id']}: deleted")
    svc = services().get(SERVICE_NAME)
    for t in (svc or {}).get("tokens", []):
        if t["name"] == PROBE_TOKEN:
            cdp("DELETE", f"/audiences/{PS}/realtime_personalization_services/{svc['id']}/tokens/{t['id']}")
            print(f"token {PROBE_TOKEN} {t['id']}: deleted")
    left = [p["id"] for p in probes()]
    if left:
        raise SetupError(f"probe personalization still present: {left}")
    step_redeploy()  # deletions of personalizations/tokens only take effect after an RT redeploy
    wk = E.get("WK", "")
    if wk:
        for _ in range(8):
            _, d = request(HOSTS["p13n"], f"/public/{DB}/{TABLE}", "POST", auth=False, timeout=30, ok_codes={400, 401, 403, 404},
                           body={"event": "PROBE_LOOKUP", "externalId": "LC-RETIRE-CHECK"},
                           headers={"Authorization": "TD1 " + wk, "WP13n-Token": wp13n_token(LINK_TOKEN),
                                    "Content-Type": "application/vnd.treasuredata.v1+json"})
            if not (isinstance(d, dict) and d.get("offers")):
                print("verified: PROBE_LOOKUP returns no profile data")
                break
            time.sleep(30)
        else:
            raise SetupError("probe still answers after retire + redeploy: check the personalizations of the PS")
    else:
        print("set WK to verify that PROBE_LOOKUP returns nothing (recommended)")
    print("probe retired; the link token remains for the link workflow")


STEPS = {"table": step_table, "setting": step_setting, "keyevents": step_keyevents, "redeploy": step_redeploy,
         "p13n": step_p13n, "secret": step_secret, "retire": step_retire}
DEFAULT = ["table", "setting", "keyevents", "redeploy", "p13n"]
if __name__ == "__main__":
    for name in sys.argv[1:] or DEFAULT:
        if name not in STEPS:
            raise SetupError(f"unknown step {name!r}; steps: {list(STEPS)}")
        print(f"--- {name}")
        STEPS[name]()
