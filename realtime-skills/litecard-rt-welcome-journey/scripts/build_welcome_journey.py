"""Build the RT 2.0 welcome journey: Litecard CARD_DOWNLOAD -> Engage welcome email -> Litecard wallet push -> End.

Same shape as the journeys tested end to end on us01 and ap01: known members only, re-entry always,
exit on CARD_REMOVE (key event) + stale backup. Created as DRAFT. With --launch it launches and pauses the activations
1 s later (works only after launch, not on a draft), so nothing can send until you resume them.

Usage:
  python3 -I scripts/build_welcome_journey.py journey.json            # build (DRAFT), print ids
  python3 -I scripts/build_welcome_journey.py journey.json --launch <journey id>   # launch + pause activations

journey.json (see assets/journey.example.json): site, ps_id, journey_name, stage_name, stale_exit_minutes,
  engage: {auth_id, workspace_id, campaign_id, recipient_attr, profile_attrs[]},
  push:   {auth_id, listener_url, member_id_attr, title, message}
Key events are looked up by name (litecard_card_download / litecard_card_remove, created by rt_setup.py).
The push text gets a unique suffix "（No.{{meta.time}}）" unless it already contains meta.time: Litecard/Apple silently
drop a push whose text equals the previous push on that pass.
"""
import json, os, subprocess, sys, time, urllib.error, urllib.request, uuid

CFG = json.load(open(sys.argv[1], encoding="utf-8"))
CDP = {"us01": "https://api-cdp.treasuredata.com", "ap01": "https://api-cdp.treasuredata.co.jp"}[CFG["site"]]
TOKEN = open(os.environ["TDX_ACCESS_TOKEN_FILE"]).read().strip()
PS = str(CFG["ps_id"])


def call(method, path, body=None):
    req = urllib.request.Request(CDP + path, method=method,
                                 data=json.dumps(body, ensure_ascii=False).encode() if body is not None else None,
                                 headers={"Authorization": "Bearer " + TOKEN, "Content-Type": "application/vnd.treasuredata.v1+json"})
    try:
        with urllib.request.urlopen(req) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        raise SystemExit(f"{method} {path} -> {e.code} {e.read().decode()[:1500]}")


def launch(jid):
    j = call("GET", f"/entities/realtime_journeys/{jid}")["data"]["attributes"]
    body = {k: j[k] for k in ("audienceId", "name", "description", "reentryMode", "goal", "realtimeJourneyStages") if k in j}
    body["state"] = "launched"  # a {state} -only PATCH fails with "Realtime journey stages can't be blank"
    call("PATCH", f"/entities/realtime_journeys/{jid}", {"attributes": body})
    print("launched", time.strftime("%H:%M:%S", time.gmtime()))
    for _ in range(40):
        if subprocess.run(["tdx", "ps", "rt", "jn", "pause_activations", str(jid)], capture_output=True).returncode == 0:
            print("activations PAUSED", time.strftime("%H:%M:%S", time.gmtime()))
            break
        time.sleep(3)
    else:
        raise SystemExit(f"could not pause activations of {jid}: pause it NOW in the console")
    a = call("GET", f"/entities/realtime_journeys/{jid}")["data"]["attributes"]
    print({k: a.get(k) for k in ("state", "paused", "pausedAt")}, "- the RT redeploy takes ~2 min; resume with "
          f"`tdx ps rt jn resume_activations {jid}` when ready to test")


if "--launch" in sys.argv:
    launch(sys.argv[sys.argv.index("--launch") + 1])
    sys.exit()

kes = {k["name"]: k["id"] for k in call("GET", f"/audiences/{PS}/realtime_key_events")["data"]}
root = call("GET", f"/audiences/{PS}")["rootFolderId"]
eng, push = CFG["engage"], CFG["push"]
engage_step, push_step, end = (uuid.uuid4().hex for _ in range(3))
stage = {
    "name": CFG.get("stage_name", "Welcome"), "description": "Wallet pass added -> welcome email (Engage) + wallet push (Litecard)",
    "steps": {engage_step: {"type": "TriggeredActivation", "journeyActivationStepId": None, "next": push_step, "name": None},
              push_step: {"type": "TriggeredActivation", "journeyActivationStepId": None, "next": end, "name": None},
              end: {"type": "End"}},
    "rootStep": engage_step,
    # CARD_REMOVE exit: the next add is a clean re-entry. While in the journey a duplicate add can't send twice.
    "exitCriterias": [{"name": "Pass removed (CARD_REMOVE)",
                       "keyEventCriteria": {"keyEventId": kes["litecard_card_remove"], "keyEventFilters": None},
                       "profileCriteria": None, "target": None},
                      {"name": "Stale profiles", "unit": "minute", "exitAfter": int(CFG.get("stale_exit_minutes", 30))}],
    "orderIndex": 0,
    "entryCriteria": {"name": "Pass added to wallet (CARD_DOWNLOAD)", "description": None,
                      "keyEventCriteria": {"keyEventId": kes["litecard_card_download"], "keyEventFilters": None},
                      "profileCriteria": None, "acceptUnknownProfiles": False},
    "milestone": None,
}
created = call("POST", "/entities/realtime_journeys", {
    "attributes": {"audienceId": PS, "segmentFolderId": root, "name": CFG["journey_name"],
                   "description": "Litecard CARD_DOWNLOAD (externalId = member ID) -> welcome email + wallet push. Known members only.",
                   "reentryMode": "reentry_always", "goal": None, "realtimeJourneyStages": [stage]},
    "relationships": {"parentFolder": {"data": {"id": root, "type": "folder-segment"}}}})
jid = created["data"]["id"]

# 1) Engage welcome (Treasure Engage Streaming + always-on campaign). {{meta.time}} = activation time in MILLISECONDS.
engage_json = {"campaign_type": "email", "workspace_id": eng["workspace_id"], "campaign_id": eng["campaign_id"],
               "custom_event_id": None, "recipient": "{{imported.%s}}" % eng["recipient_attr"],
               "profile": [{"key": k, "value": "{{imported.%s}}" % k} for k in eng["profile_attrs"]]
                          + [{"key": "added_at", "value": "{{meta.time}}"}]}
a1 = call("POST", f"/entities/realtime_journeys/{jid}/activations", {"attributes": {
    "name": "Welcome email (Engage)", "stepUuid": engage_step, "connectionId": eng["auth_id"], "connectorType": "engage_out",
    "connector": {"exportJson": json.dumps(engage_json, ensure_ascii=False),
                  "exportAdvancedJson": json.dumps({"max_retry_count": 3, "initial_retry_delay": 2, "retry_factor": 2})}}})

# 2) Litecard push via the Inbound Listener. memberId (current value, a mapped field) makes $pnBatch:false immediate.
msg = push["message"] if "meta.time" in push["message"] else push["message"] + "（No.{{meta.time}}）"
mid = "{{imported.%s}}" % push["member_id_attr"]
body = {"externalId": mid, "memberId": mid, "$pnTitle": push["title"], "$pnMessage": msg, "$pnBatch": False}
export_json = {"method": "post", "url": push["listener_url"],
               "headers": [{"header_key": "x-api-key", "header_value": "{{auth.api_key}}"},
                           {"header_key": "Content-Type", "header_value": "application/json"}],
               "body": json.dumps(body, ensure_ascii=False, indent=2)}
a2 = call("POST", f"/entities/realtime_journeys/{jid}/activations", {"attributes": {
    "name": "Wallet push (Litecard)", "stepUuid": push_step, "connectionId": push["auth_id"], "connectorType": "td_webhook_out",
    "connector": {"exportJson": json.dumps(export_json, ensure_ascii=False),
                  "exportAdvancedJson": json.dumps({"webhook_retry_count": 0, "webhook_connection_timeout": 30,
                                                    "webhook_read_timeout": 30, "webhook_write_timeout": 30})}}})

j = call("GET", f"/entities/realtime_journeys/{jid}")["data"]["attributes"]
steps = j["realtimeJourneyStages"][0]["steps"]
steps[engage_step]["journeyActivationStepId"] = a1["data"]["id"]
steps[push_step]["journeyActivationStepId"] = a2["data"]["id"]
call("PATCH", f"/entities/realtime_journeys/{jid}",
     {"attributes": {k: j[k] for k in ("audienceId", "name", "description", "reentryMode", "goal", "realtimeJourneyStages") if k in j}})
j = call("GET", f"/entities/realtime_journeys/{jid}")["data"]["attributes"]
steps = j["realtimeJourneyStages"][0]["steps"]
print(f"journey {jid} state {j['state']} | engage activation {steps[engage_step].get('journeyActivationStepId')} "
      f"| push activation {steps[push_step].get('journeyActivationStepId')} | entry key event {kes['litecard_card_download']} "
      f"| exit key event {kes['litecard_card_remove']}")
