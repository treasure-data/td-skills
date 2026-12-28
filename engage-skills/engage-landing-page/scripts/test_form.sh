#!/bin/sh
# Headless submit test for a landing page form (nothing is sent to TD: fetch is mocked).
# Serves <site_dir> at http://127.0.0.1:<port>/slug/ (a slug path, like Engage),
# then in headless Chrome:
#   1. submits the empty form and expects it to be blocked
#   2. fills controls from <fill.json> ({"id-or-name": "value" | true | false})
#   3. submits, prints the captured POST URL / headers / JSON row, and the page it lands on
# Usage: test_form.sh <site_dir> <fill.json> [query-string, e.g. "lang=ja&utm_source=edm"]
set -e
[ $# -ge 2 ] || { echo "usage: test_form.sh <site_dir> <fill.json> [query]" >&2; exit 2; }
SITE=$(cd "$1" && pwd); FILL=$(cat "$2"); QUERY=${3:-}
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
[ -x "$CHROME" ] || CHROME=$(command -v google-chrome || command -v chromium || true)
[ -n "$CHROME" ] || { echo "Chrome not found" >&2; exit 1; }

ROOT=$(mktemp -d); PORT=$((20000 + $$ % 20000))
cp -R "$SITE" "$ROOT/slug"
cat > "$ROOT/harness.html" <<EOF
<!DOCTYPE html><html><body><pre id="out">running</pre>
<iframe id="f" src="slug?$QUERY" width="1280" height="900"></iframe>
<script>
var FILL = $FILL;
var out = document.getElementById('out'), log = [], f = document.getElementById('f'), step = 0, posted = false;
function done() { out.textContent = log.join('\n'); }
f.onload = function () {
  var w = f.contentWindow, d = w.document; step++;
  if (step > 1) { log.push('landed on: ' + w.location.pathname + '  h1: ' + ((d.querySelector('h1') || {}).textContent || '').trim()); return done(); }
  log.push('loaded: lang=' + d.documentElement.lang + '  title=' + d.title);
  w.console.error = function (e) { log.push('page console.error: ' + (e && e.message || e)); };
  w.fetch = function (url, opt) {
    posted = true;
    log.push('POST ' + url); log.push('headers ' + JSON.stringify(opt.headers)); log.push('row ' + opt.body);
    return Promise.resolve(new w.Response('{}', { status: 200 }));
  };
  var btn = d.querySelector('form [type=submit]');
  btn.click();
  log.push('empty submit blocked: ' + !posted + (d.activeElement ? '  (focus: ' + (d.activeElement.id || d.activeElement.name) + ')' : ''));
  Object.keys(FILL).forEach(function (k) {
    var el = d.getElementById(k) || d.querySelector('[name="' + k + '"]');
    if (!el) { log.push('MISSING control: ' + k); return; }
    if (el.type === 'radio') el = d.querySelector('[name="' + k + '"][value="' + FILL[k] + '"]') || el;
    if (el.type === 'checkbox' || el.type === 'radio') el.checked = FILL[k] !== false;
    else el.value = FILL[k];
    el.dispatchEvent(new Event('input', { bubbles: true })); el.dispatchEvent(new Event('change', { bubbles: true }));
  });
  btn.click();
  setTimeout(function () { if (!posted) { log.push('NOT SENT after fill (focus: ' + (d.activeElement && (d.activeElement.id || d.activeElement.name)) + ', msg: ' + (d.activeElement && d.activeElement.validationMessage) + ')'); done(); } }, 1500);
  done();
};
</script></body></html>
EOF
python3 -I -m http.server "$PORT" --bind 127.0.0.1 --directory "$ROOT" >/dev/null 2>&1 &
SRV=$!
cleanup() { kill $SRV 2>/dev/null; wait $SRV 2>/dev/null || true; rm -rf "$ROOT"; }
trap 'cleanup; exit 1' INT TERM; sleep 1
"$CHROME" --headless=new --disable-gpu --virtual-time-budget=8000 --dump-dom "http://127.0.0.1:$PORT/harness.html" 2>/dev/null \
  | python3 -I -c "import sys,re,html;m=re.search(r'<pre id=\"out\">(.*?)</pre>',sys.stdin.read(),re.S);print(html.unescape(m.group(1)) if m else 'harness produced no output')"
cleanup
