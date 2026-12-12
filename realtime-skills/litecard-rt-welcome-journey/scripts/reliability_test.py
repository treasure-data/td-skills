"""Postback -> RT reliability test for the Litecard event table. Run after rt_setup.py, before any live test.

A p13n control link first (proves RT + probe work), then N rounds (default 10): each links a FRESH test id to TEST_KEY via
Postback v2 (exactly Litecard's path) and looks it up via p13n PROBE_LOOKUP. A value in the answer = the event reached RT.
Ids still empty are re-checked for 3 min. Nothing is sent to anyone: no journey listens to WALLET_LINK / PROBE_LOOKUP.
The test ids stay stitched to TEST_KEY's profile (harmless: they never occur in real Litecard events).

Env: same as rt_setup.py, plus WK (write-only key, never stored), TEST_KEY (master-key value of an internal test member).
Usage: WK=... TEST_KEY=... python3 -I scripts/reliability_test.py [rounds]   -> writes reliability_<UTC>.md in the cwd
"""
import json, os, sys, time, urllib.error, urllib.request
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rt_setup as rs  # noqa: E402

WK, TEST_KEY = os.environ["WK"], os.environ["TEST_KEY"]
N = int(sys.argv[1]) if len(sys.argv) > 1 else 10
WP = rs.wp13n_token()
SITE = os.environ["SITE"]
POSTBACK = f"https://{SITE}.records.in.treasuredata.com/postback/v3/event/{rs.DB}/{rs.TABLE}"
P13N = f"https://{SITE}.p13n.in.treasuredata.com/public/{rs.DB}/{rs.TABLE}"
P13N_H = {"Authorization": "TD1 " + WK, "WP13n-Token": WP, "Content-Type": "application/vnd.treasuredata.v1+json"}
now = lambda: datetime.now(timezone.utc).strftime("%H:%M:%S")


def post(url, body, headers):
    req = urllib.request.Request(url, method="POST", data=json.dumps(body).encode(), headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:300]


def lookup(x):
    _, txt = post(P13N, {"event": "PROBE_LOOKUP", "externalId": x}, P13N_H)
    try:
        a = json.loads(txt)["offers"]["profile"]["attributes"]
    except Exception:
        a = {}
    return a or None


def link(x, via_p13n=False):
    body = {"event": "WALLET_LINK", rs.MASTER_KEY: TEST_KEY, "externalId": x, "cardId": "smoketest", "forwarded_by": "reliability_test"}
    if via_p13n:
        return post(P13N, body, P13N_H)[0]
    return post(POSTBACK, body, {"X-TD-Write-Key": WK, "Content-Type": "application/json"})[0]


stamp = datetime.now(timezone.utc).strftime("%H%M%S")
ctrl = f"LC-P13NCTRL-{stamp}"
link(ctrl, via_p13n=True)
for _ in range(8):
    time.sleep(15)
    if lookup(ctrl):
        print(f"control {ctrl} (p13n) linked: OK", flush=True)
        break
else:
    raise SystemExit(f"control {ctrl} via p13n did NOT link in 2 min: fix the RT setup / probe before testing Postback")

rows = []
for n in range(1, N + 1):
    x = f"LC-SMOKE-{stamp}-{n:02d}"
    st = link(x)
    sent = time.time()
    rows.append({"id": x, "sent": now(), "postback": st, "linked": None, "after": None})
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
    f.write(f"# Postback -> RT reliability, PS {rs.PS}, {rs.DB}.{rs.TABLE}: {passed}/{N} {verdict}\n\n"
            "| test id | sent (UTC) | postback | reached RT | after (s) |\n|---|---|---|---|---|\n")
    for r in rows:
        f.write(f"| {r['id']} | {r['sent']} | {r['postback']} | {'yes' if r['linked'] else '**LOST**'} | {r['after'] or ''} |\n")
print(f"\n{passed}/{N} {verdict} -> {out}")
