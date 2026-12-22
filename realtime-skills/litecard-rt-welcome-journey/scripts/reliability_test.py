"""Postback -> RT reliability test for the Litecard event table. Run after rt_setup.py, before any live test.

A p13n control link first (proves RT + probe work), then N rounds (default 10): each links a FRESH test id to TEST_KEY via
Postback v2 (exactly Litecard's path) and looks it up via the probe (PROBE_LOOKUP). An answer = the event reached RT.
Ids still empty are re-checked for 3 min. No journey listens to WALLET_LINK / PROBE_LOOKUP, so nothing is sent to anyone.

STATE LEFT BEHIND (permanent, by design of RT ID stitching):
- N+1 synthetic externalIds (LC-SMOKE-*, LC-P13NCTRL-*) stay stitched to TEST_KEY's RT profile. They can't be unstitched.
- N+1 WALLET_LINK + N+1 PROBE_LOOKUP rows in <DB>.<TABLE> with forwarded_by = 'reliability_test' / card_id 'smoketest'
  (ignored by the link workflow; delete them if you like).
So TEST_KEY must be a DEDICATED synthetic test member (e.g. lc-test-1@example.com, in the master table for testing only),
never a real customer. The script refuses keys that don't look synthetic unless TEST_KEY_IS_DEDICATED=yes.

Env: as rt_setup.py, plus WK (write-only API key, never stored or printed), TEST_KEY (master-key value of the test member).
Usage: WK=... TEST_KEY=... python3 -I scripts/reliability_test.py [rounds]  -> writes reliability_<UTC>.md in the cwd
"""
import json
import os
import re
import sys
import time
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rt_setup as rs  # noqa: E402
from tdapi import SetupError, request  # noqa: E402

WK = os.environ.get("WK", "")
TEST_KEY = os.environ.get("TEST_KEY", "")
if not re.fullmatch(r"[1-9][0-9]*/[0-9a-f]{20,}", WK):
    raise SetupError("WK must be a write-only API key in the form <account>/<key>")
if not TEST_KEY:
    raise SetupError("TEST_KEY is required (master-key value of a dedicated synthetic test member)")
if not re.search(r"(test|example\.(com|org|net)$)", TEST_KEY, re.I) and os.environ.get("TEST_KEY_IS_DEDICATED") != "yes":
    raise SetupError("TEST_KEY doesn't look like a synthetic test member: this test permanently stitches ids to it. "
                     "Use a dedicated test member, or set TEST_KEY_IS_DEDICATED=yes if it is one.")
N = int(sys.argv[1]) if len(sys.argv) > 1 else 10
WP = rs.wp13n_token(rs.PROBE_TOKEN)
POSTBACK_PATH = f"/postback/v3/event/{rs.DB}/{rs.TABLE}"
P13N_PATH = f"/public/{rs.DB}/{rs.TABLE}"
P13N_H = {"Authorization": "TD1 " + WK, "WP13n-Token": WP, "Content-Type": "application/vnd.treasuredata.v1+json"}


def now():
    return datetime.now(timezone.utc).strftime("%H:%M:%S")


def lookup(x):
    _, d = request(rs.HOSTS["p13n"], P13N_PATH, "POST", body={"event": "PROBE_LOOKUP", "externalId": x},
                   headers=P13N_H, auth=False, timeout=30, ok_codes={400, 401, 403, 404, 429, 500, 502, 503})
    try:
        return (d.get("offers", {}).get("profile", {}).get("attributes") or None) if isinstance(d, dict) else None
    except AttributeError:
        return None


def link(x, via_p13n=False):
    body = {"event": "WALLET_LINK", rs.MASTER_KEY: TEST_KEY, "externalId": x, "cardId": "smoketest",
            "forwarded_by": "reliability_test"}
    if via_p13n:
        return request(rs.HOSTS["p13n"], P13N_PATH, "POST", body=body, headers=P13N_H, auth=False, timeout=30)[0]
    return request(rs.HOSTS["postback"], POSTBACK_PATH, "POST", body=body, auth=False, timeout=30,
                   headers={"X-TD-Write-Key": WK, "Content-Type": "application/json"},
                   ok_codes={400, 401, 403, 404, 429, 500, 502, 503})[0]


stamp = datetime.now(timezone.utc).strftime("%H%M%S")
ctrl = f"LC-P13NCTRL-{stamp}"
link(ctrl, via_p13n=True)
for _ in range(8):
    time.sleep(15)
    if lookup(ctrl):
        print(f"control {ctrl} (p13n) linked: OK", flush=True)
        break
else:
    raise SetupError(f"control {ctrl} via p13n did NOT link in 2 min: fix the RT setup / probe before testing Postback")

rows = []
for n in range(1, N + 1):
    x = f"LC-SMOKE-{stamp}-{n:02d}"
    st = link(x)
    sent = time.time()
    rows.append({"id": x, "sent": now(), "postback": st, "linked": False, "after": ""})
    time.sleep(20)
    if lookup(x):
        rows[-1].update(linked=True, after=int(time.time() - sent))
    print(f"{x} postback {st} -> {'PASS' if rows[-1]['linked'] else 'not yet'}", flush=True)

deadline = time.time() + 180
while any(not r["linked"] for r in rows) and time.time() < deadline:
    time.sleep(15)
    for r in rows:
        if not r["linked"] and lookup(r["id"]):
            r.update(linked=True, after="late")
            print(f"{r['id']} PASS (late)", flush=True)

passed = sum(1 for r in rows if r["linked"])
verdict = "PASS" if passed == N else ("FAIL: nothing routed" if passed == 0 else "FAIL: events lost")
out = f"reliability_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}Z.md"
with open(out, "w") as f:
    f.write(f"# Postback -> RT reliability, site {os.environ['SITE']}, {rs.DB}.{rs.TABLE}: {passed}/{N} {verdict}\n\n"
            "| test id | sent (UTC) | postback | reached RT | after (s) |\n|---|---|---|---|---|\n")
    for r in rows:
        f.write(f"| {r['id']} | {r['sent']} | {r['postback']} | {'yes' if r['linked'] else '**LOST**'} | {r['after']} |\n")
    f.write(f"\nState left: {N + 1} test externalIds stitched to the dedicated test member; {2 * (N + 1)} test rows "
            f"(forwarded_by = reliability_test) in {rs.DB}.{rs.TABLE}.\n")
print(f"\n{passed}/{N} {verdict} -> {out}")
if passed != N:
    sys.exit(2)
