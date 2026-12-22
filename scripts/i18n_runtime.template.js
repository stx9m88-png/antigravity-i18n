(function () {
  'use strict';

  // Prevent duplicate initialization
  if (globalThis.__AGY_I18N_RUNTIME_INSTALLED__) return;
  globalThis.__AGY_I18N_RUNTIME_INSTALLED__ = true;

  // Only activate on local Hub pages (never touch external browsing tabs)
  function isAllowedHost() {
    try {
      const loc = globalThis.location;
      if (!loc) return false;
      const proto = String(loc.protocol || '');
      if (proto === 'file:' || proto === 'app:' || proto === 'antigravity:') return true;
      if (proto === 'http:' || proto === 'https:') {
        const host = String(loc.hostname || '').toLowerCase();
        return host === 'localhost' || host === '127.0.0.1' || host === '::1' || host === '[::1]';
      }
      return false;
    } catch {
      return false;
    }
  }

  const TARGET_VERSION = __AGY_I18N_VERSION__;
  const LOCALE_CODE = __AGY_I18N_LOCALE__;
  const LOCALE_META = __AGY_I18N_META_JSON__;
  const EXACT_DICT = __AGY_I18N_EXACT_JSON__;
  const PATTERN_DEFS = __AGY_I18N_PATTERNS_JSON__;

  const STORAGE_KEY = 'agy_i18n_enabled';
  const SKIP_TAGS = new Set([
    'SCRIPT',
    'STYLE',
    'NOSCRIPT',
    'TEMPLATE',
    'SVG',
    'MATH',
    'CODE',
    'PRE',
    'KBD',
    'SAMP',
    'VAR',
    'TEXTAREA',
    'INPUT',
  ]);
  const SKIP_SELECTOR = [
    'code',
    'pre',
    '.monaco-editor',
    '.cm-editor',
    '.cm-content',
    '.xterm',
    '.hljs',
    '.shiki',
    '.prism-code',
    '.markdown-body',
    '[data-markdown]',
    '[data-message-content]',
    '[data-code-block]',
    '[data-agy-no-zh]',
    '[data-agy-no-i18n]',
    '[contenteditable="true"]',
    '[contenteditable=""]',
  ].join(',');

  const TRANSLATABLE_ATTRS = [
    'placeholder',
    'title',
    'aria-label',
    'aria-placeholder',
    'aria-description',
    'data-placeholder',
    'data-tooltip',
  ];
  const ASCII_LETTER_RE = /[A-Za-z]/;
  const MULTI_SPACE_RE = /\s+/g;

  // Normalize curly apostrophes, ellipsis, and whitespace for reliable matching
  function normalizeLookup(str) {
    return str
      .replace(/[\u2018\u2019]/g, "'")
      .replace(/[\u201C\u201D]/g, '"')
      .replace(/\u2026/g, '...')
      .replace(MULTI_SPACE_RE, ' ')
      .trim();
  }

  // Build O(1) Map lookup tables (avoids prototype collisions like "constructor" / "toString")
  const EXACT_MAP = new Map();
  const NORMALIZED_MAP = new Map();
  const LOWER_MAP = new Map();
  for (const key of Object.keys(EXACT_DICT || {})) {
    const val = EXACT_DICT[key];
    if (typeof val !== 'string' || !val) continue;
    EXACT_MAP.set(key, val);
    const norm = normalizeLookup(key);
    if (norm && !NORMALIZED_MAP.has(norm)) {
      NORMALIZED_MAP.set(norm, val);
    }
    const lower = norm.toLowerCase();
    // Case-insensitive fallback only for multi-word phrases or ALL-CAPS headers (never single lowercase code words)
    if (norm.includes(' ') && !LOWER_MAP.has(lower)) {
      LOWER_MAP.set(lower, val);
    }
    const upper = norm.toUpperCase();
    if (norm.length >= 4 && !norm.includes(' ') && norm !== upper && !EXACT_MAP.has(upper)) {
      EXACT_MAP.set(upper, val);
    }
  }

  // Precompile dynamic regex patterns
  const COMPILED_PATTERNS = [];
  for (const item of Array.isArray(PATTERN_DEFS) ? PATTERN_DEFS : []) {
    if (!item || typeof item.pattern !== 'string' || typeof item.replace !== 'string') continue;
    try {
      COMPILED_PATTERNS.push({
        regex: new RegExp(item.pattern),
        replace: item.replace,
      });
    } catch {
      // Ignore invalid regex in user override dict
    }
  }

  // Track original text/attrs for lossless Ctrl+Alt+L toggling
  const origTextMap = new WeakMap();
  const origAttrMap = new WeakMap();
  const trackedTextNodes = new Set();
  const trackedAttrElements = new Set();

  function loadEnabled() {
    try {
      const val = globalThis.localStorage?.getItem(STORAGE_KEY);
      if (val === '0' || val === 'false') return false;
    } catch {
      // ignore restricted storage
    }
    return true;
  }

  function saveEnabled(enabled) {
    try {
      globalThis.localStorage?.setItem(STORAGE_KEY, enabled ? '1' : '0');
    } catch {
      // ignore
    }
  }

  let i18nEnabled = loadEnabled();
  let observer = null;
  let flushScheduled = false;
  let isApplying = false;
  const pendingRoots = new Set();

  function isThemeOptionContext(node) {
    try {
      const parent = node && node.nodeType === 3 ? node.parentElement : node;
      if (!parent) return false;
      let cur = parent;
      for (let i = 0; i < 4 && cur; i++) {
        const txt = String(cur.textContent || '');
        if (txt.length < 140) {
          const hasEnTheme = /\bLight\b/i.test(txt) && /\bDark\b/i.test(txt);
          const lightLabel = EXACT_MAP.get('Light') || '';
          const darkLabel = EXACT_MAP.get('Dark') || '';
          const hasLocTheme =
            lightLabel && darkLabel && txt.includes(lightLabel) && txt.includes(darkLabel);
          if (hasEnTheme || hasLocTheme) {
            return true;
          }
        }
        cur = cur.parentElement;
      }
    } catch {
      // ignore
    }
    return false;
  }

  function translateText(raw, contextNode) {
    if (typeof raw !== 'string') return null;
    if (raw.length === 0 || raw.length > 480) return null;
    if (!ASCII_LETTER_RE.test(raw)) return null;

    const trimmed = raw.trim();
    if (!trimmed) return null;

    const norm = normalizeLookup(trimmed);
    let translated = null;

    // Context-aware disambiguation for "System" (theme mode vs settings section header)
    if (norm === 'System' || norm === 'SYSTEM') {
      translated = isThemeOptionContext(contextNode)
        ? (LOCALE_META.systemThemeLabel || '跟随系统')
        : (LOCALE_META.systemSectionLabel || '系统');
    } else if (EXACT_MAP.has(trimmed)) {
      translated = EXACT_MAP.get(trimmed);
    } else if (NORMALIZED_MAP.has(norm)) {
      translated = NORMALIZED_MAP.get(norm);
    } else {
      const lower = norm.toLowerCase();
      if (LOWER_MAP.has(lower)) {
        translated = LOWER_MAP.get(lower);
      }
    }

    if (translated === null) {
      for (let i = 0; i < COMPILED_PATTERNS.length; i++) {
        const rule = COMPILED_PATTERNS[i];
        if (rule.regex.test(norm)) {
          translated = norm.replace(rule.regex, rule.replace);
          break;
        }
      }
    }

    if (translated === null || translated === trimmed) return null;

    const leadLen = raw.indexOf(trimmed);
    const lead = leadLen > 0 ? raw.slice(0, leadLen) : '';
    const trailStart = leadLen + trimmed.length;
    const trail = trailStart < raw.length ? raw.slice(trailStart) : '';
    return lead + translated + trail;
  }

  function shouldSkipElementForText(el) {
    if (!el || el.nodeType !== 1) return true;
    if (SKIP_TAGS.has(el.tagName)) return true;
    if (typeof el.closest === 'function' && el.closest(SKIP_SELECTOR)) return true;
    return false;
  }

  function shouldSkipElementForAttrs(el) {
    if (!el || el.nodeType !== 1) return true;
    if (el.tagName === 'SCRIPT' || el.tagName === 'STYLE' || el.tagName === 'SVG') return true;
    if (
      typeof el.closest === 'function' &&
      el.closest('[data-agy-no-zh], [data-agy-no-i18n], .monaco-editor, .cm-editor, .xterm')
    ) {
      return true;
    }
    return false;
  }

  function applyTextNode(node) {
    if (!node || node.nodeType !== 3) return;
    const parent = node.parentElement;
    if (!parent || shouldSkipElementForText(parent)) return;

    const current = node.nodeValue;
    if (current === null) return;

    const known = origTextMap.get(node);
    if (!i18nEnabled) {
      if (known && current === known.loc) {
        node.nodeValue = known.orig;
      }
      return;
    }

    if (known && current === known.loc) return;

    const next = translateText(current, node);
    if (next !== null && next !== current) {
      origTextMap.set(node, { orig: current, loc: next });
      trackedTextNodes.add(node);
      node.nodeValue = next;
    } else if (known && current !== known.orig) {
      origTextMap.delete(node);
      trackedTextNodes.delete(node);
    }
  }

  function applyElementAttrs(el) {
    if (!el || el.nodeType !== 1 || shouldSkipElementForAttrs(el)) return;

    let attrRecord = origAttrMap.get(el);
    for (let i = 0; i < TRANSLATABLE_ATTRS.length; i++) {
      const attr = TRANSLATABLE_ATTRS[i];
      if (!el.hasAttribute(attr)) continue;
      const current = el.getAttribute(attr);
      if (current === null) continue;

      const rec = attrRecord?.[attr];
      if (!i18nEnabled) {
        if (rec && current === rec.loc) {
          el.setAttribute(attr, rec.orig);
        }
        continue;
      }

      if (rec && current === rec.loc) continue;
      const next = translateText(current, el);
      if (next !== null && next !== current) {
        if (!attrRecord) {
          attrRecord = Object.create(null);
          origAttrMap.set(el, attrRecord);
        }
        attrRecord[attr] = { orig: current, loc: next };
        trackedAttrElements.add(el);
        el.setAttribute(attr, next);
      }
    }
  }

  function walkAndTranslate(root) {
    if (!root || !globalThis.document) return;
    if (root.nodeType === 3) {
      applyTextNode(root);
      return;
    }
    if (root.nodeType !== 1 && root.nodeType !== 9 && root.nodeType !== 11) return;

    if (root.nodeType === 1) {
      applyElementAttrs(root);
      if (root.shadowRoot) {
        walkAndTranslate(root.shadowRoot);
      }
      if (shouldSkipElementForText(root)) return;
    }

    const doc = globalThis.document;
    const NodeFilterRef = globalThis.NodeFilter;
    if (!NodeFilterRef) return;

    const walker = doc.createTreeWalker(
      root,
      NodeFilterRef.SHOW_ELEMENT | NodeFilterRef.SHOW_TEXT,
      {
        acceptNode(node) {
          if (node.nodeType === 1) {
            if (shouldSkipElementForAttrs(node)) return NodeFilterRef.FILTER_REJECT;
            return NodeFilterRef.FILTER_ACCEPT;
          }
          if (node.nodeType === 3) {
            const p = node.parentElement;
            if (!p || shouldSkipElementForText(p)) return NodeFilterRef.FILTER_REJECT;
            return NodeFilterRef.FILTER_ACCEPT;
          }
          return NodeFilterRef.FILTER_SKIP;
        },
      }
    );

    let current;
    while ((current = walker.nextNode())) {
      if (current.nodeType === 3) {
        applyTextNode(current);
      } else if (current.nodeType === 1) {
        applyElementAttrs(current);
        if (current.shadowRoot) {
          walkAndTranslate(current.shadowRoot);
        }
      }
    }
  }

  function flushPending() {
    flushScheduled = false;
    if (isApplying) return;
    isApplying = true;
    try {
      const roots = Array.from(pendingRoots);
      pendingRoots.clear();
      for (const root of roots) {
        if (root && (root.isConnected || root === globalThis.document)) {
          walkAndTranslate(root);
        }
      }
    } finally {
      isApplying = false;
    }
  }

  function scheduleRoot(node) {
    if (!node) return;
    pendingRoots.add(node);
    if (flushScheduled) return;
    flushScheduled = true;
    if (typeof globalThis.requestAnimationFrame === 'function') {
      globalThis.requestAnimationFrame(flushPending);
    } else {
      setTimeout(flushPending, 16);
    }
  }

  function showToast(text) {
    try {
      const doc = globalThis.document;
      if (!doc || !doc.body) return;
      const id = 'agy-i18n-toast';
      let toast = doc.getElementById(id);
      if (!toast) {
        toast = doc.createElement('div');
        toast.id = id;
        toast.setAttribute('data-agy-no-i18n', '1');
        Object.assign(toast.style, {
          position: 'fixed',
          right: '20px',
          bottom: '20px',
          zIndex: '2147483647',
          padding: '9px 15px',
          borderRadius: '10px',
          background: 'rgba(24, 24, 27, 0.92)',
          color: '#f4f4f5',
          fontSize: '12.5px',
          fontFamily: '"Microsoft YaHei UI", "PingFang SC", "Segoe UI", system-ui, sans-serif',
          boxShadow: '0 8px 24px rgba(0,0,0,0.28)',
          pointerEvents: 'none',
          transition: 'opacity 0.2s ease',
          opacity: '0',
        });
        doc.body.appendChild(toast);
      }
      toast.textContent = text;
      toast.style.opacity = '1';
      clearTimeout(toast.__agyTimer);
      toast.__agyTimer = setTimeout(() => {
        toast.style.opacity = '0';
      }, 1900);
    } catch {
      // ignore
    }
  }

  function restoreAllOriginals() {
    for (const node of trackedTextNodes) {
      if (!node.isConnected) {
        trackedTextNodes.delete(node);
        continue;
      }
      const rec = origTextMap.get(node);
      if (rec && node.nodeValue === rec.loc) {
        node.nodeValue = rec.orig;
      }
    }
    for (const el of trackedAttrElements) {
      if (!el.isConnected) {
        trackedAttrElements.delete(el);
        continue;
      }
      const attrs = origAttrMap.get(el);
      if (!attrs) continue;
      for (const attr of Object.keys(attrs)) {
        const rec = attrs[attr];
        if (rec && el.getAttribute(attr) === rec.loc) {
          el.setAttribute(attr, rec.orig);
        }
      }
    }
  }

  function toggleLanguage() {
    i18nEnabled = !i18nEnabled;
    saveEnabled(i18nEnabled);
    isApplying = true;
    try {
      if (i18nEnabled) {
        if (globalThis.document?.body) {
          walkAndTranslate(globalThis.document.body);
        }
        showToast(LOCALE_META.toastEnabled || `Locale enabled (${LOCALE_CODE})`);
      } else {
        restoreAllOriginals();
        showToast(LOCALE_META.toastDisabled || 'Switched to English (Ctrl+Alt+L to toggle)');
      }
    } finally {
      isApplying = false;
    }
  }

  // ---- Untranslated string collector (Ctrl+Alt+U) for GitHub contributors ----
  function isLikelyUiEnglish(s) {
    if (!s || s.length < 2 || s.length > 260) return false;
    if (!/[A-Za-z]{2,}/.test(s)) return false;
    if (/^https?:\/\//i.test(s) || /^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$/i.test(s)) return false;
    if (/^[A-Z]:\\/.test(s) || /^\/[\w.-]+\//.test(s)) return false;
    if (/^[\d\s.,:%+\-*/()[\]{}|<>_=]+$/.test(s)) return false;
    if (/^[\w.-]+\.(json|js|ts|tsx|jsx|py|pyw|md|exe|asar|bat|lnk|css|html|yml|yaml|sh)$/i.test(s)) return false;
    // Skip strings already containing CJK / Hangul / Kana
    if (/[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]/.test(s)) return false;
    return true;
  }

  function collectUntranslatedStrings() {
    const doc = globalThis.document;
    const NodeFilterRef = globalThis.NodeFilter;
    if (!doc || !doc.body || !NodeFilterRef) return [];

    const found = new Set();
    const record = (raw, ctxNode) => {
      const norm = normalizeLookup(String(raw || ''));
      if (!isLikelyUiEnglish(norm)) return;
      if (translateText(norm, ctxNode) !== null) return;
      found.add(norm);
    };

    const walker = doc.createTreeWalker(
      doc.body,
      NodeFilterRef.SHOW_ELEMENT | NodeFilterRef.SHOW_TEXT,
      {
        acceptNode(node) {
          if (node.nodeType === 1) {
            if (shouldSkipElementForAttrs(node)) return NodeFilterRef.FILTER_REJECT;
            return NodeFilterRef.FILTER_ACCEPT;
          }
          if (node.nodeType === 3) {
            const p = node.parentElement;
            if (!p || shouldSkipElementForText(p)) return NodeFilterRef.FILTER_REJECT;
            return NodeFilterRef.FILTER_ACCEPT;
          }
          return NodeFilterRef.FILTER_SKIP;
        },
      }
    );

    let cur;
    while ((cur = walker.nextNode())) {
      if (cur.nodeType === 3) {
        const rec = origTextMap.get(cur);
        if (rec && cur.nodeValue === rec.loc) continue;
        const p = cur.parentElement;
        if (!p) continue;
        const rect = typeof p.getBoundingClientRect === 'function' ? p.getBoundingClientRect() : null;
        if (rect && rect.width === 0 && rect.height === 0) continue;
        record(cur.nodeValue, cur);
      } else if (cur.nodeType === 1) {
        for (const attr of TRANSLATABLE_ATTRS) {
          if (!cur.hasAttribute(attr)) continue;
          const attrRec = origAttrMap.get(cur)?.[attr];
          const val = cur.getAttribute(attr);
          if (attrRec && val === attrRec.loc) continue;
          record(val, cur);
        }
      }
    }
    return Array.from(found).sort((a, b) => a.localeCompare(b));
  }

  function showCollectorPanel() {
    const doc = globalThis.document;
    if (!doc || !doc.body) return;
    const panelId = 'agy-i18n-collector-panel';
    const existing = doc.getElementById(panelId);
    if (existing) {
      existing.remove();
    }

    const panel = doc.createElement('div');
    panel.id = panelId;
    panel.setAttribute('data-agy-no-i18n', '1');
    Object.assign(panel.style, {
      position: 'fixed',
      right: '20px',
      bottom: '20px',
      width: '440px',
      maxWidth: 'calc(100vw - 40px)',
      maxHeight: '62vh',
      display: 'flex',
      flexDirection: 'column',
      zIndex: '2147483647',
      background: '#FAF9F5',
      color: '#1F1E1C',
      border: '1px solid #D6D0C1',
      borderRadius: '14px',
      boxShadow: '0 16px 48px rgba(0,0,0,0.22)',
      fontFamily: '"Microsoft YaHei UI", "PingFang SC", "Segoe UI", system-ui, sans-serif',
      overflow: 'hidden',
    });

    const header = doc.createElement('div');
    Object.assign(header.style, {
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'space-between',
      padding: '12px 14px',
      background: '#FFFFFF',
      borderBottom: '1px solid #E5E1D6',
      fontWeight: '600',
      fontSize: '13px',
    });
    const titleSpan = doc.createElement('span');
    titleSpan.textContent = LOCALE_META.collectorTitle || 'Untranslated Collector (Ctrl+Alt+U)';
    header.appendChild(titleSpan);

    const closeBtn = doc.createElement('button');
    closeBtn.textContent = LOCALE_META.collectorClose || 'Close';
    Object.assign(closeBtn.style, {
      border: '1px solid #D6D0C1',
      background: '#FAF9F5',
      color: '#5D5B55',
      borderRadius: '7px',
      padding: '3px 9px',
      fontSize: '12px',
      cursor: 'pointer',
    });
    closeBtn.onclick = () => panel.remove();
    header.appendChild(closeBtn);

    const info = doc.createElement('div');
    Object.assign(info.style, {
      padding: '8px 14px',
      fontSize: '12px',
      color: '#5D5B55',
    });

    const ta = doc.createElement('textarea');
    ta.readOnly = true;
    Object.assign(ta.style, {
      margin: '0 14px',
      padding: '10px',
      height: '220px',
      resize: 'vertical',
      borderRadius: '9px',
      border: '1px solid #D6D0C1',
      background: '#252421',
      color: '#EFECE6',
      fontFamily: 'Consolas, "Cascadia Code", monospace',
      fontSize: '11.5px',
      lineHeight: '1.5',
    });

    const footer = doc.createElement('div');
    Object.assign(footer.style, {
      display: 'flex',
      gap: '8px',
      padding: '10px 14px 12px',
      justifyContent: 'flex-end',
    });

    const mkBtn = (label, primary) => {
      const b = doc.createElement('button');
      b.textContent = label;
      Object.assign(b.style, {
        border: primary ? 'none' : '1px solid #D6D0C1',
        background: primary ? '#D97757' : '#FFFFFF',
        color: primary ? '#FFFFFF' : '#1F1E1C',
        borderRadius: '8px',
        padding: '6px 13px',
        fontSize: '12px',
        fontWeight: primary ? '600' : '500',
        cursor: 'pointer',
      });
      return b;
    };

    const rescanBtn = mkBtn(LOCALE_META.collectorRescan || 'Rescan', false);
    const copyBtn = mkBtn(LOCALE_META.collectorCopy || 'Copy JSON', true);

    const populate = () => {
      const list = collectUntranslatedStrings();
      if (list.length === 0) {
        info.textContent = LOCALE_META.collectorEmpty || 'No untranslated strings found.';
        ta.value = '{}';
      } else {
        const fmt = LOCALE_META.collectorCountFmt || 'Found {n} untranslated strings';
        info.textContent = fmt.replace('{n}', String(list.length));
        const obj = {};
        for (const s of list) obj[s] = '';
        ta.value = JSON.stringify(obj, null, 2);
      }
    };

    rescanBtn.onclick = populate;
    copyBtn.onclick = async () => {
      try {
        await globalThis.navigator.clipboard.writeText(ta.value);
      } catch {
        ta.select();
        try { doc.execCommand('copy'); } catch { /* ignore */ }
      }
      copyBtn.textContent = LOCALE_META.collectorCopied || 'Copied!';
      setTimeout(() => {
        copyBtn.textContent = LOCALE_META.collectorCopy || 'Copy JSON';
      }, 1500);
    };

    footer.appendChild(rescanBtn);
    footer.appendChild(copyBtn);
    panel.appendChild(header);
    panel.appendChild(info);
    panel.appendChild(ta);
    panel.appendChild(footer);
    doc.body.appendChild(panel);
    populate();
  }

  function start() {
    if (!isAllowedHost()) return;
    const doc = globalThis.document;
    if (!doc || !doc.body) return;
    if (observer) return;

    if (i18nEnabled) {
      isApplying = true;
      try {
        walkAndTranslate(doc.body);
      } finally {
        isApplying = false;
      }
    }

    if (typeof globalThis.MutationObserver === 'function') {
      observer = new globalThis.MutationObserver((mutations) => {
        if (!i18nEnabled || isApplying) return;
        for (let i = 0; i < mutations.length; i++) {
          const m = mutations[i];
          if (m.type === 'childList') {
            for (let j = 0; j < m.addedNodes.length; j++) {
              scheduleRoot(m.addedNodes[j]);
            }
          } else if (m.type === 'characterData') {
            scheduleRoot(m.target);
          } else if (m.type === 'attributes') {
            scheduleRoot(m.target);
          }
        }
      });
      observer.observe(doc.body, {
        childList: true,
        subtree: true,
        characterData: true,
        attributes: true,
        attributeFilter: TRANSLATABLE_ATTRS,
      });
    }

    globalThis.addEventListener(
      'keydown',
      (e) => {
        if (e.ctrlKey && e.altKey && !e.shiftKey && !e.metaKey) {
          if (e.key === 'l' || e.key === 'L') {
            e.preventDefault();
            toggleLanguage();
          } else if (e.key === 'u' || e.key === 'U') {
            e.preventDefault();
            showCollectorPanel();
          }
        }
      },
      true
    );

    if (typeof console !== 'undefined' && console.debug) {
      console.debug(
        `[Antigravity i18n] Ready (${LOCALE_CODE}, target v${TARGET_VERSION}; Ctrl+Alt+L toggle, Ctrl+Alt+U collect)`
      );
    }
  }

  if (globalThis.document) {
    if (globalThis.document.readyState === 'loading') {
      globalThis.document.addEventListener('DOMContentLoaded', start, { once: true });
    } else {
      start();
    }
  }
})();
