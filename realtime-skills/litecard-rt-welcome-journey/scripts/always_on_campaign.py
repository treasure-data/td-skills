"""Create (or update) the Engage always-on campaign for the RT welcome email and set its content. Leaves it DRAFT.

Why: `tdx engage always-on-campaign push` sends an empty sourceEmailTemplateId (422). So: `tdx ... create`, then PATCH
emailContent via the Engage API. The PATCH also needs audienceId AND audienceName (else 422 "audienceName can't be blank").

Usage: python3 -I scripts/always_on_campaign.py campaign.json
campaign.json: {site, workspace_name, workspace_id, name, description, ps_id, ps_name, sender_id,
                template_id, template_name, subject, preheader, html_file}
  template_id/name = the Engage email template pushed with `tdx engage template push <yaml> -y` (source template).
Content reads {{ profile.<key> }} = the "profile" keys of the journey's Engage activation (build_welcome_journey.py).
Launch later, with the user's go: tdx engage always-on-campaign launch <id> --workspace "<workspace_name>"
"""
import json, os, subprocess, sys, urllib.error, urllib.request

C = json.load(open(sys.argv[1], encoding="utf-8"))
missing = [k for k in ("workspace_id", "ps_id", "ps_name", "sender_id", "template_id", "template_name", "subject", "html_file")
           if not str(C.get(k, "")).strip() or str(C.get(k)).startswith("<")]
if missing:
    raise SystemExit(f"campaign.json: fill {missing} first")
HOST = {"us01": "https://engage-api.us01.treasuredata.com", "ap01": "https://engage-api.treasuredata.co.jp"}[C["site"]]
TOK = open(os.environ["TDX_ACCESS_TOKEN_FILE"]).read().strip()
BASE = f"{HOST}/api/workspaces/{C['workspace_id']}/always_on_campaigns"


def api(method, url, body=None):
    req = urllib.request.Request(url, method=method, data=json.dumps(body, ensure_ascii=False).encode() if body else None,
                                 headers={"Authorization": "Bearer " + TOK, "Content-Type": "application/vnd.api+json",
                                          "Accept": "application/vnd.api+json"})
    try:
        with urllib.request.urlopen(req) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        raise SystemExit(f"{method} {url} -> {e.code} {e.read().decode()[:800]}")


def existing():
    return {x["attributes"]["name"]: x for x in api("GET", BASE)["data"]}


if C["name"] not in existing():
    subprocess.run(["tdx", "engage", "always-on-campaign", "create", "--name", C["name"], "--type", "email",
                    "--workspace", C["workspace_name"], "--description", C.get("description", "")], check=True, capture_output=True)
camp = existing()[C["name"]]
if camp["attributes"]["status"] != "DRAFT":
    print(f"campaign {camp['id']} is {camp['attributes']['status']}: content not changed (edit a LIVE campaign in the UI)")
    sys.exit()
r = api("PATCH", f"{BASE}/{camp['id']}", {"data": {"type": "alwaysOnCampaigns", "id": camp["id"], "attributes": {
    "audienceId": str(C["ps_id"]), "audienceName": C["ps_name"],
    "emailContent": {"subjectTemplate": C["subject"], "preheaderTemplate": C.get("preheader", ""),
                     "htmlTemplate": open(C["html_file"], encoding="utf-8").read(), "plaintextTemplate": None,
                     "sourceEmailTemplateId": C["template_id"], "sourceEmailTemplateName": C["template_name"],
                     "editorType": "grapesjs", "emailSenderId": C["sender_id"], "templateVariables": []}}}})
a = r["data"]["attributes"]
print(f"campaign {camp['id']} {a['status']} audience {a.get('audienceId')} subject: {a['emailContent']['subjectTemplate'][:80]}")
