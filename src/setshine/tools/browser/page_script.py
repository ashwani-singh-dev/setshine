"""The JavaScript Setshine runs inside web pages.

One fixed function. Each call is ``PAGE_JS + "(" + json.dumps(command) + ")"``:
the model's words only ever arrive as JSON string values inside that object,
so they can't become code. It numbers interactive elements (a
``data-setshine-ref`` attribute), performs one action, and shows a soft glow
around the page while Setshine is working. It refuses to type into password,
one-time-code and card fields.
"""

PAGE_JS = r"""(function (cmd) {
  'use strict';
  var REF = 'data-setshine-ref';
  var S = window.__setshine || (window.__setshine = { next: 1, glowTimer: 0 });
  var SEL = 'a[href], button, input:not([type=hidden]), select, textarea, summary, [onclick],' +
    '[role=button], [role=link], [role=checkbox], [role=radio], [role=tab], [role=menuitem],' +
    '[role=option], [role=switch], [role=combobox], [role=textbox], [contenteditable=""], [contenteditable=true]';

  function clip(s, n) { s = String(s || '').replace(/\s+/g, ' ').trim(); return s.length > n ? s.slice(0, n - 1) + '…' : s; }
  function visible(el) {
    var r = el.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) return false;
    var st = getComputedStyle(el);
    return st.visibility !== 'hidden' && st.display !== 'none' && parseFloat(st.opacity || '1') > 0.05;
  }
  function inView(el) {
    var r = el.getBoundingClientRect();
    return r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth;
  }
  function labelOf(el) {
    var v = el.getAttribute('aria-label'); if (v) return v;
    var by = el.getAttribute('aria-labelledby');
    if (by) {
      var t = by.split(/\s+/).map(function (id) { var e = document.getElementById(id); return e ? e.innerText : ''; }).join(' ');
      if (t.trim()) return t;
    }
    if (el.labels && el.labels.length) return el.labels[0].innerText;
    if (el.tagName === 'INPUT' && /^(submit|button|reset)$/i.test(el.type)) return el.value;
    var inner = el.innerText || el.textContent; if (inner && inner.trim()) return inner;
    return el.getAttribute('placeholder') || el.getAttribute('title') || el.getAttribute('alt') || el.getAttribute('name') || '';
  }
  function roleOf(el) {
    var r = el.getAttribute('role'); if (r) return r;
    var tag = el.tagName.toLowerCase();
    if (tag === 'a') return 'link';
    if (tag === 'select') return 'select';
    if (tag === 'textarea') return 'textbox';
    if (tag === 'input') {
      var ty = (el.type || 'text').toLowerCase();
      if (ty === 'checkbox' || ty === 'radio') return ty;
      if (/^(submit|button|reset|image)$/.test(ty)) return 'button';
      return ty === 'password' ? 'password' : 'textbox';
    }
    if (el.isContentEditable) return 'textbox';
    return 'button';
  }
  function sensitive(el) {
    var ty = (el.type || '').toLowerCase();
    var ac = (el.getAttribute('autocomplete') || '').toLowerCase();
    var n = ((el.name || '') + ' ' + (el.id || '') + ' ' + (el.getAttribute('aria-label') || '') + ' ' +
             (el.getAttribute('placeholder') || '')).toLowerCase();
    return ty === 'password' || /^cc-|one-time-code|current-password|new-password/.test(ac) ||
      /(card.?num|cardnumber|\bcvv\b|\bcvc\b|security.?code|\biban\b|\bssn\b|passcode|\bpin\b|\botp\b)/.test(n);
  }
  function submits(el) {
    var ty = (el.getAttribute('type') || '').toLowerCase();
    return !!el.form && (el.tagName === 'BUTTON' ? ty === '' || ty === 'submit' : ty === 'submit' || ty === 'image');
  }
  function formHasSensitive(el) {
    return !!el.form && Array.prototype.some.call(el.form.elements, sensitive);
  }
  function find(ref) {
    var el = document.querySelector('[' + REF + '="' + Number(ref) + '"]');
    if (!el) throw new Error('stale_ref');
    return el;
  }
  function flash(el) {
    var prev = el.style.outline, prevOff = el.style.outlineOffset;
    el.style.outline = '3px solid #F4A261'; el.style.outlineOffset = '2px';
    setTimeout(function () { el.style.outline = prev; el.style.outlineOffset = prevOff; }, 900);
  }
  function glow(on) {
    var id = '__setshine_glow', g = document.getElementById(id);
    if (!on) { if (g) g.remove(); return; }
    if (!g) {
      g = document.createElement('div'); g.id = id;
      g.setAttribute('aria-hidden', 'true');
      g.style.cssText = 'position:fixed;inset:0;pointer-events:none;z-index:2147483647;border-radius:10px;' +
        'box-shadow:inset 0 0 0 3px rgba(244,162,97,.95),inset 0 0 28px 6px rgba(244,162,97,.45);' +
        'transition:opacity .4s ease;';
      var badge = document.createElement('div');
      badge.textContent = 'Setshine is working on this page';
      badge.style.cssText = 'position:fixed;top:10px;left:50%;transform:translateX(-50%);padding:5px 12px;' +
        'border-radius:999px;background:rgba(24,26,31,.92);color:#ECEDF0;font:500 12px/16px -apple-system,sans-serif;' +
        'box-shadow:0 0 0 1px rgba(244,162,97,.6),0 6px 20px rgba(0,0,0,.35);';
      g.appendChild(badge);
      (document.body || document.documentElement).appendChild(g);
    }
    g.style.opacity = '1';
    clearTimeout(S.glowTimer);
    // Fades away on its own a few seconds after the last action.
    S.glowTimer = setTimeout(function () { if (g) { g.style.opacity = '0'; setTimeout(function () { g.remove(); }, 450); } }, 6000);
  }
  function snapshot(max) {
    var els = Array.prototype.filter.call(document.querySelectorAll(SEL), visible);
    var seen = els.filter(inView).concat(els.filter(function (e) { return !inView(e); }));
    var items = [];
    for (var i = 0; i < seen.length && items.length < max; i++) {
      var el = seen[i], ref = el.getAttribute(REF);
      if (!ref) { ref = String(S.next++); el.setAttribute(REF, ref); }
      var it = { ref: Number(ref), role: roleOf(el), name: clip(labelOf(el), 80) };
      if (el.disabled) it.disabled = true;
      if (sensitive(el)) it.sensitive = true;
      if ((it.role === 'textbox' || it.role === 'combobox') && !it.sensitive) it.value = clip(el.value !== undefined ? el.value : el.innerText, 60);
      if (el.tagName === 'SELECT') {
        it.value = clip(el.options[el.selectedIndex] ? el.options[el.selectedIndex].text : '', 40);
        it.options = Array.prototype.slice.call(el.options, 0, 20).map(function (o) { return clip(o.text, 30); });
      }
      if (it.role === 'checkbox' || it.role === 'radio' || it.role === 'switch') it.checked = !!(el.checked || el.getAttribute('aria-checked') === 'true');
      if (!inView(el)) it.below = true;
      items.push(it);
    }
    var doc = document.documentElement, g = document.getElementById('__setshine_glow');
    if (g) g.style.display = 'none';  // keep the badge's own words out of the page text
    var text = clip(document.body ? document.body.innerText : '', 2200);
    if (g) g.style.display = '';
    return {
      url: location.href, title: document.title,
      scroll: Math.round(100 * scrollY / Math.max(1, doc.scrollHeight - innerHeight)),
      screens: Math.round(10 * doc.scrollHeight / Math.max(1, innerHeight)) / 10,
      elements: items, total: els.length,
      text: text
    };
  }
  function setValue(el, value) {
    if (el.isContentEditable) {
      el.focus(); document.execCommand('selectAll', false, null); document.execCommand('insertText', false, value); return;
    }
    var proto = el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    Object.getOwnPropertyDescriptor(proto, 'value').set.call(el, value);
    el.dispatchEvent(new Event('input', { bubbles: true }));
    el.dispatchEvent(new Event('change', { bubbles: true }));
  }
  var ops = {
    info: function () { return { url: location.href, title: document.title }; },
    snapshot: function (c) { return snapshot(c.max || 80); },
    describe: function (c) {
      var el = find(c.ref);
      return { role: roleOf(el), name: clip(labelOf(el), 80), sensitive: sensitive(el), submits: submits(el),
               formHasSensitive: formHasSensitive(el), tag: el.tagName.toLowerCase() };
    },
    click: function (c) {
      var el = find(c.ref);
      el.scrollIntoView({ block: 'center', inline: 'center' }); flash(el);
      if (el.focus) el.focus();
      el.click();
      return { clicked: c.ref };
    },
    type: function (c) {
      var el = find(c.ref);
      if (sensitive(el)) throw new Error('sensitive_field');
      el.scrollIntoView({ block: 'center' }); flash(el); el.focus();
      setValue(el, c.text);
      if (c.submit) {
        el.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', code: 'Enter', keyCode: 13, bubbles: true }));
        if (el.form) { if (el.form.requestSubmit) el.form.requestSubmit(); else el.form.submit(); }
      }
      return { typed: c.ref, submitted: !!c.submit };
    },
    select: function (c) {
      var el = find(c.ref);
      if (el.tagName !== 'SELECT') throw new Error('not_select');
      var want = String(c.option).toLowerCase().trim();
      var opts = Array.prototype.slice.call(el.options);
      var opt = opts.find(function (o) { return o.text.trim().toLowerCase() === want || o.value.toLowerCase() === want; }) ||
                opts.find(function (o) { return o.text.toLowerCase().indexOf(want) >= 0; });
      if (!opt) throw new Error('no_option');
      el.value = opt.value;
      el.dispatchEvent(new Event('input', { bubbles: true }));
      el.dispatchEvent(new Event('change', { bubbles: true }));
      flash(el);
      return { selected: opt.text };
    },
    check: function (c) {
      var el = find(c.ref);
      var on = !!(el.checked || el.getAttribute('aria-checked') === 'true');
      if (on !== !!c.checked) { flash(el); el.click(); }
      return { checked: !!c.checked };
    },
    scroll: function (c) {
      var h = innerHeight * 0.85;
      if (c.direction === 'top') scrollTo(0, 0);
      else if (c.direction === 'bottom') scrollTo(0, document.documentElement.scrollHeight);
      else scrollBy(0, c.direction === 'up' ? -h : h);
      return { scrolled: c.direction };
    },
    back: function () { history.back(); return { back: true }; }
  };
  try {
    if (!ops.hasOwnProperty(cmd.op)) throw new Error('unknown_op');
    if (cmd.op !== 'info' && cmd.op !== 'describe') glow(true);
    return JSON.stringify({ ok: true, data: ops[cmd.op](cmd) });
  } catch (e) {
    return JSON.stringify({ ok: false, error: String((e && e.message) || e).slice(0, 200) });
  }
})"""
