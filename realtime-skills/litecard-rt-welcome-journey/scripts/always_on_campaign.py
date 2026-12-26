"""Create (or update) the Engage always-on campaign for the RT welcome email and set its content. Leaves it DRAFT.

Why: `tdx engage always-on-campaign push` sends an empty sourceEmailTemplateId (422). So: `tdx ... create`, then PATCH
emailContent via the Engage API. The PATCH also needs audienceId AND audienceName (else 422 "audienceName can't be blank").
A campaign that isn't LIVE doesn't send; launching it is a separate step that needs the user's go:
  tdx engage always-on-campaign launch <id> --workspace "<workspace_name>"

Usage: python3 -I scripts/always_on_campaign.py campaign.json
campaign.json: {site, workspace_name, workspace_id, name, description, ps_id, ps_name, sender_id,
                template_id, template_name, subject, preheader, html_file}
  template_id/name = the Engage email template pushed with `tdx engage template push <yaml> --workspace "<ws>" -y`.
Content reads {{ profile.<key> }} = the "profile" keys of the journey's Engage activation (build_welcome_journey.py).
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tdapi import SetupError, check, request, site  # noqa: E402

if len(sys.argv) != 2:
    raise SetupError(__doc__)
C = json.load(open(sys.argv[1], encoding="utf-8"))
HOSTS = site(C.get("site"))
WS = check(C.get("workspace_id"), "uuid", "workspace_id")
SENDER = check(C.get("sender_id"), "uuid", "sender_id")
TEMPLATE = check(C.get("template_id"), "uuid", "template_id")
PS = check(C.get("ps_id"), "numeric id", "ps_id")
for k in ("workspace_name", "name", "ps_name", "template_name", "subject", "html_file"):
    if not str(C.get(k, "")).strip() or str(C.get(k)).startswith("<"):
        raise SetupError(f"campaign.json: fill {k!r} first")
if not os.path.isfile(C["html_file"]):
    raise SetupError(f"html_file {C['html_file']!r} not found")
BASE = f"/api/workspaces/{WS}/always_on_campaigns"
JSONAPI = {"Content-Type": "application/vnd.api+json", "Accept": "application/vnd.api+json"}


def existing():
    return {x["attributes"]["name"]: x for x in request(HOSTS["engage"], BASE, headers=JSONAPI)[1]["data"]}


if C["name"] not in existing():
    r = subprocess.run(["tdx", "engage", "always-on-campaign", "create", "--name", C["name"], "--type", "email",
                        "--workspace", C["workspace_name"], "--description", C.get("description", "")],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise SetupError(f"tdx engage always-on-campaign create failed: {r.stderr[-400:]}")
camp = existing().get(C["name"])
if not camp:
    raise SetupError(f"campaign {C['name']!r} not found after create")
cid = check(camp["id"], "uuid", "campaign id")
if camp["attributes"]["status"] != "DRAFT":
    print(f"campaign {cid} is {camp['attributes']['status']}: content not changed (edit a LIVE campaign in the UI)")
    sys.exit(0)
body = {"data": {"type": "alwaysOnCampaigns", "id": cid, "attributes": {
    "audienceId": PS, "audienceName": C["ps_name"],
    "emailContent": {"subjectTemplate": C["subject"], "preheaderTemplate": C.get("preheader", ""),
                     "htmlTemplate": open(C["html_file"], encoding="utf-8").read(), "plaintextTemplate": None,
                     "sourceEmailTemplateId": TEMPLATE, "sourceEmailTemplateName": C["template_name"],
                     "editorType": "grapesjs", "emailSenderId": SENDER, "templateVariables": []}}}}
_, r = request(HOSTS["engage"], f"{BASE}/{cid}", "PATCH", body=body, headers=JSONAPI)
a = r["data"]["attributes"]
print(f"campaign {cid} {a['status']} audience {a.get('audienceId')} subject: {a['emailContent']['subjectTemplate'][:80]}")
