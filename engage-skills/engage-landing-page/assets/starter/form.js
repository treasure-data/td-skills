/* ============================================================
 * Engage Studio landing page form → Treasure Data
 *
 * - Every named control in #lp-form becomes a column (name lowercased,
 *   other characters → "_"). Checkboxes → "true"/"false", radios → the
 *   checked value, multi-selects → comma-joined. data-skip excludes one.
 * - Adds time + submitted_date (Unix seconds), form_id, language, page
 *   URL/referrer, and utm_* / cid from the page URL.
 * - Sends per LP_CONFIG.mode ("p13n" fires RT journeys, "ingest" only stores),
 *   then goes to thankyou/ next to this page.
 * - ?dryrun=1 validates and logs the row to the console, writes nothing.
 * ============================================================ */
(function () {
  var C = window.LP_CONFIG, T = window.LP_I18N || {};
  var qs = new URLSearchParams(location.search);
  var DRY = qs.get('dryrun') === '1';
  var form = document.getElementById('lp-form');
  var langSelect = document.getElementById('lang');
  var submitBtn = document.getElementById('submit');
  var sendError = document.getElementById('send-error');
  var lang = C.default_lang || 'en';

  function t(key) { return (T[lang] && T[lang][key]) || (T.en && T.en[key]) || ''; }

  /* ── Language ── */
  function setLang(code) {
    lang = T[code] ? code : (C.default_lang || 'en');
    document.documentElement.lang = lang;
    if (langSelect) langSelect.value = lang;
    if (t('title')) document.title = t('title');
    document.querySelectorAll('[data-i18n]').forEach(function (el) {
      var v = t(el.getAttribute('data-i18n')); if (v) el.textContent = v;
    });
    document.querySelectorAll('[data-i18n-html]').forEach(function (el) {
      var v = t(el.getAttribute('data-i18n-html')); if (v) el.innerHTML = v;
    });
    document.querySelectorAll('[data-i18n-placeholder]').forEach(function (el) {
      var v = t(el.getAttribute('data-i18n-placeholder')); if (v) el.setAttribute('placeholder', v);
    });
  }
  function initialLang() {
    var fromUrl = qs.get('lang') || ((location.hash.match(/lang=([a-z-]+)/i) || [])[1]);
    var nav = (navigator.language || '').slice(0, 2).toLowerCase();
    return (fromUrl && T[fromUrl.toLowerCase()]) ? fromUrl.toLowerCase() : (T[nav] ? nav : C.default_lang);
  }

  /* ── Validation: native constraints, translated messages ── */
  function clearCustom() { this.setCustomValidity(''); }
  function validate() {
    var els = form.querySelectorAll('input, select, textarea');
    for (var i = 0; i < els.length; i++) {
      var el = els[i];
      if (el.type === 'hidden' || el.disabled || el.offsetParent === null) continue;
      if (el.tagName === 'TEXTAREA' || /^(text|email|tel|url|search|number)$/.test(el.type)) el.value = el.value.trim();
      el.setCustomValidity('');
      if (!el.checkValidity()) {
        var key = el.getAttribute('data-msg');
        var msg = (key && t(key)) || (el.validity.valueMissing && t('msg.required')) || el.validationMessage;
        el.setCustomValidity(msg);
        el.reportValidity();
        el.addEventListener('input', clearCustom, { once: true });
        el.addEventListener('change', clearCustom, { once: true });
        return false;
      }
    }
    return true;
  }

  /* ── One row ── */
  function column(name) { return name.toLowerCase().replace(/[^a-z0-9_]/g, '_'); }
  function buildRecord() {
    var now = Math.floor(Date.now() / 1000);
    var rec = { time: now, submitted_date: now, form_id: C.form_id, language: lang };
    form.querySelectorAll('[name]').forEach(function (el) {
      if (el.hasAttribute('data-skip') || el.disabled || el.type === 'file') return;   // LPs can't upload files
      var k = column(el.name);
      if (el.type === 'checkbox') rec[k] = el.checked ? 'true' : 'false';
      else if (el.type === 'radio') { if (el.checked) rec[k] = el.value; else if (!(k in rec)) rec[k] = ''; }
      else if (el.multiple) rec[k] = Array.prototype.filter.call(el.options, function (o) { return o.selected; })
        .map(function (o) { return o.value; }).join(',');
      else rec[k] = el.value.trim();
    });
    if (rec.email) rec.email = rec.email.toLowerCase();   // stable RT stitching key
    ['utm_source', 'utm_medium', 'utm_campaign', 'utm_term', 'utm_content', 'cid'].forEach(function (k) {
      if (!rec[k]) rec[k] = qs.get(k) || '';   // URL fills empty hidden inputs too (SFMC-style pages)
    });
    rec.page_url = (location.origin + location.pathname).slice(0, 1000);
    rec.referrer = (document.referrer || '').slice(0, 1000);
    return rec;
  }

  /* ── Send ── */
  function send(rec) {
    if (DRY) {
      if (window.console) console.log('[dryrun] ' + C.mode + ' → ' + C.database + '.' + C.table, JSON.stringify(rec));
      return Promise.resolve();
    }
    var key = String(C.write_key || '').trim().replace(/^TD1\s+/i, '');   // tolerate a pasted "TD1 "
    if (!key || key.indexOf('REPLACE_') === 0) return Promise.reject(new Error('config.js: write_key is not set'));
    var path = '/' + encodeURIComponent(C.database) + '/' + encodeURIComponent(C.table);
    var req;
    if (C.mode === 'p13n') {
      if (!C.p13n_token) return Promise.reject(new Error('config.js: p13n_token is not set'));
      req = fetch('https://' + C.region + '.p13n.in.treasuredata.com/public' + path, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/vnd.treasuredata.v1+json',
          'Accept': 'application/vnd.treasuredata.v1+json',
          'Authorization': 'TD1 ' + key,
          'WP13n-Token': C.p13n_token
        },
        body: JSON.stringify(rec)
      });
    } else {
      req = fetch('https://' + C.region + '.records.in.treasuredata.com' + path, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/vnd.treasuredata.v1.single+json',
          'Authorization': 'TD1 ' + key
        },
        body: JSON.stringify(rec)
      });
    }
    return req.then(function (r) { if (!r.ok) throw new Error('TD returned HTTP ' + r.status); });
  }

  // thankyou/ next to this page, whether the URL is /slug, /slug/ or /slug/index.html.
  // Carries the language so the thank-you page matches the form.
  function thankYouUrl() {
    var p = location.pathname.replace(/[^/]*\.html?$/i, '');
    if (p.slice(-1) !== '/') p += '/';
    return p + 'thankyou/' + (location.protocol === 'file:' ? 'index.html' : '') + '?lang=' + encodeURIComponent(lang);
  }

  /* ── Wiring ── */
  if (langSelect) langSelect.addEventListener('change', function () { setLang(this.value); });

  form.addEventListener('submit', function (e) {
    e.preventDefault();
    sendError.hidden = true;
    if (!validate()) return;
    submitBtn.disabled = true;
    send(buildRecord()).then(function () {
      location.href = thankYouUrl();
    }).catch(function (err) {
      submitBtn.disabled = false;
      sendError.hidden = false;
      if (window.console) console.error(err);
    });
  });

  if (DRY) {
    var bar = document.createElement('div');
    bar.textContent = 'PREVIEW (dryrun=1) — nothing is written to Treasure Data';
    bar.style.cssText = 'background:#c0392b;color:#fff;text-align:center;font:12px Arial,sans-serif;padding:6px';
    document.body.insertBefore(bar, document.body.firstChild);
  }

  setLang(initialLang());
}());
