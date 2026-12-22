"""Build, check and launch the RT 2.0 welcome journey:
Litecard CARD_DOWNLOAD -> Engage welcome email -> Litecard wallet push -> End (exit on CARD_REMOVE + stale backup).

Usage:
  python3 -I scripts/build_welcome_journey.py journey.json build              # create a DRAFT, print its id
  python3 -I scripts/build_welcome_journey.py journey.json check  <journey id> # read the draft back, verify, exit 1 on any failure
  python3 -I scripts/build_welcome_journey.py journey.json launch <journey id> # runs check first; refuses unless it passes

SAFETY MODEL (sends happen as soon as a launched journey's activations are live; a later pause cannot undo a send):
- Entry filters come FIRST. The draft's entry must have profile criteria that contain every attribute in
  `required_entry_attrs` (e.g. the consent flag) and, while testing, every value in `test_population` (only those
  dedicated test members can enter). Set them via `entry_profile_criteria` in journey.json, or add them in the journey
  editor before `check`. `check` refuses a draft without them.
- Recipient / destination checks: the email recipient must be {{imported.<recipient_attr>}} (an imported RT attribute),
  the push URL an https Litecard Inbound Listener URL, the push body only externalId/memberId/$pn* keys with a unique
  {{meta.time}} suffix, and the exit must include the CARD_REMOVE key event.
- `launch` then pauses the activations right after the launch PATCH as an extra measure. This is NOT a guarantee (the
  pause can fail or come after an entry); the entry filters are the control. Resume only for the restricted test.
- Production: build a NEW journey without `test_population` (keep the consent filter), check it, launch it with the
  customer's sign-off, and pause/retire the test journey.

journey.json (see assets/journey.example.json): site, ps_id, journey_name, stage_name, stale_exit_minutes,
  required_entry_attrs[], test_population[], entry_profile_criteria{} (optional, raw RT profileCriteria object),
  engage: {auth_id, workspace_id, campaign_id, recipient_attr, profile_attrs[]},
  push:   {auth_id, listener_url, member_id_attr, title, message}
"""
import json
import os
import subprocess
import sys
import time
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tdapi import SetupError, check, listener_url, request, site  # noqa: E402

if len(sys.argv) < 3 or sys.argv[2] not in ("build", "check", "launch"):
    raise SetupError(__doc__)
CFG = json.load(open(sys.argv[1], encoding="utf-8"))
HOSTS = site(CFG.get("site"))
PS = check(CFG.get("ps_id"), "numeric id", "ps_id")
ENG, PUSH = CFG.get("engage") or {}, CFG.get("push") or {}
for k in ("auth_id", "workspace_id", "campaign_id"):
    check(ENG.get(k), "uuid", f"engage.{k}")
check(PUSH.get("auth_id"), "uuid", "push.auth_id")
listener_url(PUSH.get("listener_url"))
RECIPIENT = check(ENG.get("recipient_attr"), "attribute", "engage.recipient_attr")
MEMBER_ID = check(PUSH.get("member_id_attr"), "attribute", "push.member_id_attr")
PROFILE_ATTRS = [check(a, "attribute", "engage.profile_attrs") for a in ENG.get("profile_attrs") or []]
REQUIRED_ATTRS = [check(a, "attribute", "required_entry_attrs") for a in CFG.get("required_entry_attrs") or []]
TEST_POP = [str(v) for v in CFG.get("test_population") or []]
if not REQUIRED_ATTRS and not TEST_POP:
    raise SetupError("journey.json needs required_entry_attrs (e.g. the consent attribute) and/or test_population")
ALLOWED_PUSH_KEYS = {"externalId", "memberId", "$pnTitle", "$pnMessage", "$pnBatch"}


def cdp(method, path, body=None):
    return request(HOSTS["cdp"], path, method, body=body)[1]


def key_events():
    return {k["name"]: k["id"] for k in cdp("GET", f"/audiences/{PS}/realtime_key_events")["data"]}


def build():
    kes = key_events()
    for k in ("litecard_card_download", "litecard_card_remove"):
        if k not in kes:
            raise SetupError(f"key event {k} missing: run rt_setup.py keyevents redeploy first")
    root = cdp("GET", f"/audiences/{PS}")["rootFolderId"]
    engage_step, push_step, end = (uuid.uuid4().hex for _ in range(3))
    stage = {
        "name": CFG.get("stage_name", "Welcome"),
        "description": "Wallet pass added -> welcome email (Engage) + wallet push (Litecard)",
        "steps": {engage_step: {"type": "TriggeredActivation", "journeyActivationStepId": None, "next": push_step, "name": None},
                  push_step: {"type": "TriggeredActivation", "journeyActivationStepId": None, "next": end, "name": None},
                  end: {"type": "End"}},
        "rootStep": engage_step,
        "exitCriterias": [{"name": "Pass removed (CARD_REMOVE)",
                           "keyEventCriteria": {"keyEventId": kes["litecard_card_remove"], "keyEventFilters": None},
                           "profileCriteria": None, "target": None},
                          {"name": "Stale profiles", "unit": "minute", "exitAfter": int(CFG.get("stale_exit_minutes", 30))}],
        "orderIndex": 0,
        "entryCriteria": {"name": "Pass added to wallet (CARD_DOWNLOAD)", "description": None,
                          "keyEventCriteria": {"keyEventId": kes["litecard_card_download"], "keyEventFilters": None},
                          "profileCriteria": CFG.get("entry_profile_criteria") or None, "acceptUnknownProfiles": False},
        "milestone": None,
    }
    jid = cdp("POST", "/entities/realtime_journeys", {
        "attributes": {"audienceId": PS, "segmentFolderId": root, "name": CFG["journey_name"],
                       "description": "Litecard CARD_DOWNLOAD (externalId = member ID) -> welcome email + wallet push.",
                       "reentryMode": "reentry_always", "goal": None, "realtimeJourneyStages": [stage]},
        "relationships": {"parentFolder": {"data": {"id": root, "type": "folder-segment"}}}})["data"]["id"]

    engage_json = {"campaign_type": "email", "workspace_id": ENG["workspace_id"], "campaign_id": ENG["campaign_id"],
                   "custom_event_id": None, "recipient": "{{imported.%s}}" % RECIPIENT,
                   "profile": [{"key": k, "value": "{{imported.%s}}" % k} for k in PROFILE_ATTRS]
                              + [{"key": "added_at", "value": "{{meta.time}}"}]}
    a1 = cdp("POST", f"/entities/realtime_journeys/{jid}/activations", {"attributes": {
        "name": "Welcome email (Engage)", "stepUuid": engage_step, "connectionId": ENG["auth_id"], "connectorType": "engage_out",
        "connector": {"exportJson": json.dumps(engage_json, ensure_ascii=False),
                      "exportAdvancedJson": json.dumps({"max_retry_count": 3, "initial_retry_delay": 2, "retry_factor": 2})}}})
    # memberId (current value, a mapped field) makes $pnBatch:false immediate; the {{meta.time}} suffix keeps each text unique.
    msg = PUSH["message"] if "meta.time" in PUSH["message"] else PUSH["message"] + "（No.{{meta.time}}）"
    mid = "{{imported.%s}}" % MEMBER_ID
    body = {"externalId": mid, "memberId": mid, "$pnTitle": PUSH["title"], "$pnMessage": msg, "$pnBatch": False}
    export_json = {"method": "post", "url": PUSH["listener_url"],
                   "headers": [{"header_key": "x-api-key", "header_value": "{{auth.api_key}}"},
                               {"header_key": "Content-Type", "header_value": "application/json"}],
                   "body": json.dumps(body, ensure_ascii=False, indent=2)}
    a2 = cdp("POST", f"/entities/realtime_journeys/{jid}/activations", {"attributes": {
        "name": "Wallet push (Litecard)", "stepUuid": push_step, "connectionId": PUSH["auth_id"], "connectorType": "td_webhook_out",
        "connector": {"exportJson": json.dumps(export_json, ensure_ascii=False),
                      "exportAdvancedJson": json.dumps({"webhook_retry_count": 0, "webhook_connection_timeout": 30,
                                                        "webhook_read_timeout": 30, "webhook_write_timeout": 30})}}})
    j = cdp("GET", f"/entities/realtime_journeys/{jid}")["data"]["attributes"]
    steps = j["realtimeJourneyStages"][0]["steps"]
    steps[engage_step]["journeyActivationStepId"] = a1["data"]["id"]
    steps[push_step]["journeyActivationStepId"] = a2["data"]["id"]
    cdp("PATCH", f"/entities/realtime_journeys/{jid}",
        {"attributes": {k: j[k] for k in ("audienceId", "name", "description", "reentryMode", "goal", "realtimeJourneyStages") if k in j}})
    print(f"journey {jid} DRAFT (engage activation {a1['data']['id']}, push activation {a2['data']['id']})")
    if not CFG.get("entry_profile_criteria"):
        print("NEXT: add the entry profile condition (consent attribute"
              f"{' + test population' if TEST_POP else ''}) in the journey editor, then run: check {jid}")


def flatten(criteria):
    """Value conditions of an RT entry profileCriteria. Shape (read back from a journey-editor draft, Dec 2026):
    {"type": "And", "conditions": [{"type": "And", "conditionType": "BatchProfile", "conditions": [
        {"type": "Value", "leftValue": {"name": "<attr>"}, "operator": {"type": "Equal", "rightValue": 1, "not": false}}]}]}
    Only conditions reachable through And groups count: an Or branch can't guarantee a filter applies."""
    out = []
    for c in (criteria or {}).get("conditions") or []:
        if c.get("type") == "Value":
            op = c.get("operator") or {}
            values = op.get("rightValues") if op.get("rightValues") is not None else [op.get("rightValue")]
            out.append({"name": (c.get("leftValue") or {}).get("name"), "type": op.get("type"),
                        "not": bool(op.get("not")) or bool(c.get("exclude")), "values": values})
        elif c.get("type") == "And":
            out.extend(flatten(c))
    return out


def is_consent(values):
    return any(str(v).strip().lower() in ("1", "true", "yes", "y") for v in values)


def run_check(jid):
    jid = check(jid, "numeric id", "journey id")
    a = cdp("GET", f"/entities/realtime_journeys/{jid}")["data"]["attributes"]
    fails, notes = [], []
    if str(a.get("audienceId")) != PS:
        fails.append(f"journey belongs to PS {a.get('audienceId')}, not {PS}")
    stage = a["realtimeJourneyStages"][0]
    entry = stage.get("entryCriteria") or {}
    criteria = entry.get("profileCriteria") or {}
    if not criteria:
        fails.append("entry has NO profile criteria (consent / test population filter missing)")
    if criteria.get("type") not in (None, "And"):
        fails.append(f"top-level entry criteria type is {criteria.get('type')!r}: use And so every filter must match")
    conds = flatten(criteria)
    for attr in REQUIRED_ATTRS:
        ok = [c for c in conds if c["name"] == attr and not c["not"] and c["type"] == "Equal" and is_consent(c["values"])]
        if not ok:
            fails.append(f"entry criteria have no {attr} = consent (Equal 1 / true / yes) condition")
    if TEST_POP:
        pop = {str(v) for c in conds if not c["not"] and c["type"] in ("Equal", "In") for v in c["values"]}
        for v in TEST_POP:
            if v not in pop:
                fails.append(f"test population value {v!r} not in an Equal / In entry condition")
    if entry.get("acceptUnknownProfiles") is not False:
        fails.append("acceptUnknownProfiles must be false (unknown profiles have no consent / recipient)")
    kes = key_events()
    if (entry.get("keyEventCriteria") or {}).get("keyEventId") != kes.get("litecard_card_download"):
        fails.append("entry key event is not litecard_card_download")
    if not any((e.get("keyEventCriteria") or {}).get("keyEventId") == kes.get("litecard_card_remove")
               for e in stage.get("exitCriterias") or []):
        fails.append("no exit on litecard_card_remove")
    rt_attrs = {x.get("identifier") for x in cdp("GET", f"/audiences/{PS}/realtime_attributes")["data"]}
    for attr in [RECIPIENT, MEMBER_ID] + PROFILE_ATTRS:
        if attr not in rt_attrs:
            fails.append(f"imported RT attribute {attr!r} missing")
    acts = cdp("GET", f"/entities/realtime_journeys/{jid}/activations")["data"]
    by_type = {x["attributes"]["connectorType"]: x["attributes"] for x in acts}
    eng = by_type.get("engage_out")
    if not eng:
        fails.append("no Engage (engage_out) activation")
    else:
        ej = json.loads(eng["connector"]["exportJson"])
        if ej.get("recipient") != "{{imported.%s}}" % RECIPIENT:
            fails.append(f"email recipient is {ej.get('recipient')!r}, expected {{{{imported.{RECIPIENT}}}}}")
        if ej.get("campaign_id") != ENG["campaign_id"] or ej.get("workspace_id") != ENG["workspace_id"]:
            fails.append("Engage activation points at a different campaign / workspace than journey.json")
        if str(eng.get("connectionId")) != ENG["auth_id"]:
            fails.append("Engage activation uses a different authentication than journey.json")
    push = by_type.get("td_webhook_out")
    if not push:
        fails.append("no Litecard push (td_webhook_out) activation")
    else:
        pj = json.loads(push["connector"]["exportJson"])
        try:
            listener_url(pj.get("url"))
        except SetupError as e:
            fails.append(f"push URL: {e}")
        pb = json.loads(pj.get("body") or "{}")
        if set(pb) - ALLOWED_PUSH_KEYS:
            fails.append(f"push body has extra keys {sorted(set(pb) - ALLOWED_PUSH_KEYS)} (data fields can create passes)")
        if "meta.time" not in str(pb.get("$pnMessage", "")):
            fails.append("push message has no unique {{meta.time}} part (identical texts are silently dropped)")
        if str(push.get("connectionId")) != PUSH["auth_id"]:
            fails.append("push activation uses a different authentication than journey.json")
    try:
        _, c = request(HOSTS["engage"], f"/api/workspaces/{ENG['workspace_id']}/always_on_campaigns/{ENG['campaign_id']}",
                       headers={"Accept": "application/vnd.api+json"})
        notes.append(f"campaign status: {c['data']['attributes']['status']} (must be LIVE before activations are resumed)")
    except SetupError as e:
        fails.append(f"Engage campaign not readable: {e}")
    notes.append(f"journey state: {a.get('state')}, activations paused: {a.get('paused')}")
    if TEST_POP:
        notes.append(f"TEST MODE: entry restricted to {len(TEST_POP)} test member(s); production needs a new journey")
    for n in notes:
        print("  note:", n)
    for f in fails:
        print("  FAIL:", f)
    print(f"check {jid}: {'PASS' if not fails else f'FAIL ({len(fails)})'}")
    return not fails


def launch(jid):
    if not run_check(jid):
        raise SetupError("launch refused: fix the FAIL items above first")
    a = cdp("GET", f"/entities/realtime_journeys/{jid}")["data"]["attributes"]
    if a.get("state") == "launched":
        raise SetupError(f"journey {jid} is already launched")
    body = {k: a[k] for k in ("audienceId", "name", "description", "reentryMode", "goal", "realtimeJourneyStages") if k in a}
    body["state"] = "launched"  # a {state}-only PATCH fails with "Realtime journey stages can't be blank"
    cdp("PATCH", f"/entities/realtime_journeys/{jid}", {"attributes": body})
    print("launched", time.strftime("%H:%M:%S", time.gmtime()))
    for _ in range(20):  # extra measure only, see SAFETY MODEL
        if subprocess.run(["tdx", "ps", "rt", "jn", "pause_activations", jid], capture_output=True).returncode == 0:
            print("activations paused", time.strftime("%H:%M:%S", time.gmtime()))
            break
        time.sleep(3)
    else:
        print(f"WARNING: could not pause activations of {jid}: pause it in the console now")
    a = cdp("GET", f"/entities/realtime_journeys/{jid}")["data"]["attributes"]
    print({k: a.get(k) for k in ("state", "paused", "pausedAt")},
          f"- resume with `tdx ps rt jn resume_activations {jid}` only for the restricted test")


cmd = sys.argv[2]
if cmd == "build":
    build()
elif cmd == "check":
    sys.exit(0 if run_check(sys.argv[3] if len(sys.argv) > 3 else "") else 1)
else:
    launch(sys.argv[3] if len(sys.argv) > 3 else "")
