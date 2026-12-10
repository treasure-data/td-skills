"""RT 2.0 setup for the Litecard welcome flow on an existing parent segment. Idempotent: re-running skips what exists.

Steps (pass names to run a subset; default = all in order):
  table      create the Litecard event table (raw externalId -> column external_id) + litecard_link_log +
             litecard_pass_backfill if missing, and set their schemas (run BEFORE registering the webhook)
  setting    PATCH realtime_setting: stitching keys [<MASTER_KEY>, externalId], event table, imported attrs, extLookupKey
  keyevents  litecard_card_download / litecard_card_remove / wallet_link / rt_lookup_probe
  redeploy   re-PATCH the unchanged realtime_setting (creating key events does NOT redeploy RT), wait for status ok
  p13n       public p13n service + token + probe personalization (used by the link workflow and the reliability test)
  secret     set workflow secret p13n.token (<account>/<instance>/<token>) on LINK_PROJECT (value never printed)

Env (required): TDX_ACCESS_TOKEN_FILE, PS_ID, TD_ACCOUNT, DB, SITE (us01 | ap01)
Env (optional): TABLE (litecard_events), MASTER_KEY (email), IMPORTED_ATTRS (comma list of PS master columns; include
  MASTER_KEY, the member-id column, the name column and the send-address column), PROBE_ATTRS (comma list, default =
  IMPORTED_ATTRS), SERVICE_NAME (litecard_public), TOKEN_NAME (litecard_link), LINK_PROJECT (litecard_wallet_link)
Prints ids only. No secrets are written or printed.
"""
import json, os, subprocess, sys, time, urllib.error, urllib.parse, urllib.request

E = os.environ
HOSTS = {"us01": ("https://api.treasuredata.com", "https://api-cdp.treasuredata.com"),
         "ap01": ("https://api.treasuredata.co.jp", "https://api-cdp.treasuredata.co.jp")}
TD_API, CDP = HOSTS[E["SITE"]]
TOKEN = open(E["TDX_ACCESS_TOKEN_FILE"]).read().strip()
PS, ACCOUNT, DB = E["PS_ID"], E["TD_ACCOUNT"], E["DB"]
TABLE = E.get("TABLE", "litecard_events")
MASTER_KEY = E.get("MASTER_KEY", "email")
IMPORTED = [a.strip() for a in E.get("IMPORTED_ATTRS", f"{MASTER_KEY},member_id,full_name").split(",") if a.strip()]
PROBE = [a.strip() for a in E.get("PROBE_ATTRS", ",".join(IMPORTED)).split(",") if a.strip()]
SERVICE_NAME, TOKEN_NAME = E.get("SERVICE_NAME", "litecard_public"), E.get("TOKEN_NAME", "litecard_link")
LINK_PROJECT, PROBE_NAME = E.get("LINK_PROJECT", "litecard_wallet_link"), "litecard_profile_probe"

# Litecard webhook keys (raw) -> TD column. RT reads the RAW keys; TD columns are lower case.
# The raw MASTER_KEY (sent only by the link workflow / tests) lands in <key>_link, so it never mixes with Litecard rows.
SCHEMA = [["event", "string", "event"], ["externalId", "string", "external_id"], ["cardId", "string", "card_id"],
          ["timestamp", "string", "timestamp"], ["deviceType", "string", "device_type"], ["status", "string", "status"],
          ["templateId", "string", "template_id"], ["templateName", "string", "template_name"], ["data", "string", "data"],
          ["eventId", "string", "eventid"], [MASTER_KEY, "string", f"{MASTER_KEY.lower()}_link"],
          ["forwarded_by", "string", "forwarded_by"]]


def call(method, url, body=None, form=None):
    data = (json.dumps(body, ensure_ascii=False).encode() if body is not None
            else urllib.parse.urlencode(form).encode() if form is not None else None)
    headers = {"Authorization": "Bearer " + TOKEN}
    if body is not None:
        headers.update({"Content-Type": "application/vnd.treasuredata.v1+json", "Accept": "application/vnd.treasuredata.v1+json"})
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method=method, data=data, headers=headers)) as r:
            raw = r.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        raise SystemExit(f"{method} {url} -> {e.code} {e.read().decode()[:1500]}")


def cdp(method, path, body=None):
    return call(method, CDP + path, body)


AUX = {  # created empty if missing; used by the link workflow
    "litecard_link_log": [["external_id", "string", "external_id"], ["member_key", "string", "member_key"],
                          ["session_id", "string", "session_id"]],
    "litecard_pass_backfill": [["external_id", "string", "external_id"]],  # passes that existed before the webhook
}


def step_table():
    names = [t["name"] for t in call("GET", f"{TD_API}/v3/table/list/{DB}")["tables"]]
    for t, schema in [(TABLE, SCHEMA)] + list(AUX.items()):
        if t not in names:
            call("POST", f"{TD_API}/v3/table/create/{DB}/{t}/log", form={})
            print(f"table {DB}.{t}: created")
        call("POST", f"{TD_API}/v3/table/update-schema/{DB}/{t}", form={"schema": json.dumps(schema)})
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
            raise SystemExit(f"{label}: still '{st}' after {timeout} s")
        time.sleep(15)


def step_setting():
    s = get_setting()
    print("before:", s.get("status"), "instance", repr(s.get("instanceId")))
    keys = [k["name"] for k in s.get("keyColumns", [])]
    if keys and set(keys) - {MASTER_KEY, "externalId"}:
        raise SystemExit(f"PS already has stitching keys {keys}: merge by hand (keys can't be deleted after launch)")
    tables = {(t["database"], t["table"]) for t in s.get("eventTables", [])} | {(DB, TABLE)}
    attrs = {b["column"]: b for b in s.get("batchAttributes", [])}
    for c in IMPORTED:
        attrs.setdefault(c, {"column": c, "name": c})
    cdp("PATCH", f"/audiences/{PS}/realtime_setting", {
        "keyColumns": [{"name": n, "validRegexp": None, "invalidTexts": [], "internal": False} for n in (MASTER_KEY, "externalId")],
        "eventTables": [{"database": d, "table": t} for d, t in sorted(tables)],
        "batchAttributes": list(attrs.values()), "extLookupKey": MASTER_KEY})
    s = wait_ok("setting")
    assert s.get("extLookupKey") == MASTER_KEY, s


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


def step_p13n():
    svc = services().get(SERVICE_NAME)
    if not svc:
        cdp("POST", f"/audiences/{PS}/realtime_personalization_services",
            {"name": SERVICE_NAME, "description": "Litecard wallet link + probe (public)", "public": True})
        svc = services()[SERVICE_NAME]
    if not svc.get("public"):
        raise SystemExit(f"service {SERVICE_NAME} exists but is private (can't be changed): pick another SERVICE_NAME")
    if not any(t["name"] == TOKEN_NAME for t in svc.get("tokens", [])):
        cdp("POST", f"/audiences/{PS}/realtime_personalization_services/{svc['id']}/tokens", {"name": TOKEN_NAME})
        svc = services()[SERVICE_NAME]
    print(f"p13n service {svc['id']} (public), tokens {[t['id'] for t in svc['tokens']]}")
    existing = [p for p in cdp("GET", f"/entities/parent_segments/{PS}/realtime_personalizations").get("data", [])
                if p.get("attributes", {}).get("name") == PROBE_NAME]
    if existing:
        print(f"personalization {PROBE_NAME}: exists {existing[0]['id']}")
        return
    attrs = {a.get("identifier"): a for a in cdp("GET", f"/audiences/{PS}/realtime_attributes").get("data", [])}
    root = cdp("GET", f"/audiences/{PS}")["rootFolderId"]
    payload = [{"realtimeAttributeId": attrs[n]["id"], "outputName": n} for n in PROBE]
    r = cdp("POST", "/entities/realtime_personalizations", {
        "attributes": {"audienceId": PS, "name": PROBE_NAME,
                       "description": "Probe only: imported attributes of the profile of a PROBE_LOOKUP event (stitching test).",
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
    print(f"personalization {PROBE_NAME}: created {r['data']['id']}")


def wp13n_token():
    """<account>/<instance>/<public token value>. Returned, never printed."""
    inst = get_setting()["instanceId"]
    tok = [t for t in services()[SERVICE_NAME]["tokens"] if t["name"] == TOKEN_NAME][0]["value"]
    return f"{ACCOUNT}/{inst}/{tok}"


def step_secret():
    r = subprocess.run(["tdx", "wf", "secrets", "set", LINK_PROJECT, f"p13n.token={wp13n_token()}"], capture_output=True, text=True)
    print(f"secret p13n.token on {LINK_PROJECT}:", "set" if r.returncode == 0 else f"FAILED {r.stderr[-300:]}")


STEPS = {"table": step_table, "setting": step_setting, "keyevents": step_keyevents, "redeploy": step_redeploy,
         "p13n": step_p13n, "secret": step_secret}
if __name__ == "__main__":
    for name in sys.argv[1:] or list(STEPS):
        print(f"--- {name}")
        STEPS[name]()
