// Shared by the working pages (desk, account, history, card approval, operator, explore).
// It only changes words and looks: the navbar and footer in the selected language (the same
// strings as the home page), page text from languages.json "pages", the Indian-script font for
// that language, the account sign-in tabs and the mic's listening state on the desk.
// Loaded with defer after nav.js, so it runs after the page scripts have set up.
(() => {
  const packs = window.SWAR_LANGUAGES || {};
  const english = packs.en || {};
  const root = document.documentElement;
  const picker = document.querySelector('#site-language');
  const exploring = Boolean(window.HOME_COPY); // explore.js translates its own content
  const code = () => (picker && packs[picker.value] ? picker.value : 'en');
  const t = key => {
    const pack = packs[code()] || {};
    return (pack.pages && pack.pages[key]) || (pack.home && pack.home[key])
      || (english.pages && english.pages[key]) || (english.home && english.home[key]) || '';
  };
  // operator.js builds some lines from parts; it asks for each part here.
  window.swarT = (key, fallback) => t(key) || fallback;
  function setText(node, text) { if (node && text && node.textContent !== text) node.textContent = text; }
  function setAttr(node, name, text) { if (node && text && node.getAttribute(name) !== text) node.setAttribute(name, text); }

  // ---- Footer: the home page's footer on every page ----
  if (!document.querySelector('.home-footer')) {
    const footer = document.createElement('footer');
    footer.className = 'home-footer';
    footer.innerHTML = `<a class="home-footer-brand" href="/">SwarSetu</a>
      <nav aria-label="Footer">
        <a href="/explore#products" data-i18n="footProducts">Products</a>
        <a href="/explore#calculator" data-i18n="footEmi">EMI calculator</a>
        <a href="/explore#faq" data-i18n="footFaq">FAQ</a>
        <a href="https://www.au.bank.in/branch-locator" data-i18n="footBranch">Find an AU branch</a>
        <a href="https://www.au.bank.in/support/contact-us" data-i18n="footHelp">Help</a>
        <a href="/history" data-i18n="footHistory">Chat history</a>
      </nav>
      <p data-i18n="footNote">A voice banking sandbox. All balances, cards and transactions are synthetic.</p>`;
    document.body.append(footer);
  }

  // ---- Navbar words (the same keys as the home page) ----
  function translateNav() {
    const nav = document.querySelector('#site-nav');
    if (!nav) return;
    const credit = nav.querySelector('.bank-credit');
    const creditText = credit && [...credit.childNodes].find(n => n.nodeType === 3 && n.textContent.trim());
    if (creditText && creditText.data !== t('navPowered')) creditText.data = t('navPowered');
    setText(nav.querySelector('.mainnav>a:nth-child(2)'), t('navDesk'));
    setText(nav.querySelector('.mainnav>details:not(.profile-menu) summary'), t('navServices'));
    setText(nav.querySelector('.drop a:nth-child(1)'), t('navReport'));
    setText(nav.querySelector('.drop a:nth-child(2)'), t('navApprove') + ' ↗');
    setText(nav.querySelector('a.account-link'), t('navSignIn'));
    const theme = nav.querySelector('#theme');
    if (theme) {
      const dark = root.dataset.theme === 'dark';
      setText(theme, dark ? '☀' : '☾');
      setAttr(theme, 'title', t(dark ? 'navLight' : 'navDark'));
      setAttr(theme, 'aria-label', t(dark ? 'navLight' : 'navDark'));
    }
    setAttr(nav.querySelector('#site-language'), 'aria-label', t('navLanguage'));
    const profile = nav.querySelector('.profile-menu');
    if (profile) {
      const summary = profile.querySelector('summary');
      setAttr(summary, 'aria-label', t('profileMenu'));
      setAttr(summary, 'title', t('profileMenu'));
      const greeting = profile.querySelector('b');
      if (greeting && greeting.textContent === 'Hello') setText(greeting, t('hello'));
      else if (greeting && greeting.textContent.startsWith('Hi ')) setText(greeting, t('hi') + greeting.textContent.slice(2));
      const links = profile.querySelectorAll('a');
      setText(links[0], t('navDesk'));
      setText(links[1], t('footHistory'));
      setText(profile.querySelector('button'), t('navSignOut'));
    }
  }

  // ---- Page text ----
  // Fixed markup carries data-i18n keys. Messages the page scripts write in English
  // (account and operator status lines) are matched against the English "pages" strings.
  const known = new Map(Object.entries(english.pages || {}).map(([key, text]) => [text, key]));
  const done = new WeakMap();
  const skip = 'script,style,select,#log,#history-log,#chats,#cases,[data-i18n],.voice-stage details button,.grid>section>details:not(.audio-tools) button';
  function translateKnown(scope) {
    if (exploring || !scope) return;
    // Whole subtrees such as the conversation log are skipped, not walked.
    const walker = document.createTreeWalker(scope, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT, {
      acceptNode: n => n.nodeType === 1 ? (n.matches(skip) ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_SKIP) : NodeFilter.FILTER_ACCEPT,
    });
    let node;
    while ((node = walker.nextNode())) {
      const raw = node.data.trim();
      if (!raw) continue;
      const seen = done.get(node);
      const key = known.get(raw) || (seen && seen.text === node.data ? seen.key : null);
      if (!key) continue;
      const next = node.data.replace(raw, t(key));
      if (next !== node.data) node.data = next;
      done.set(node, {key, text: node.data});
    }
  }
  function renderPage() {
    if (!exploring) root.lang = code() === 'mix' ? 'hi-Latn' : code();
    const title = document.body.dataset.i18nTitle;
    if (title) document.title = t(title);
    document.querySelectorAll('[data-i18n]').forEach(node => setText(node, t(node.dataset.i18n)));
    document.querySelectorAll('[data-i18n-aria]').forEach(node => setAttr(node, 'aria-label', t(node.dataset.i18nAria)));
    document.querySelectorAll('[data-i18n-placeholder]').forEach(node => setAttr(node, 'placeholder', t(node.dataset.i18nPlaceholder)));
    translateKnown(document.querySelector('main'));
    translateNav();
    loadScriptFont(code());
  }

  // Indian-script fonts are self-hosted and fetched only for the language in use.
  const scriptFonts = {hi: 'devanagari', mr: 'devanagari', ta: 'tamil', bn: 'bengali', as: 'bengali',
    gu: 'gujarati', pa: 'gurmukhi', kn: 'kannada', ml: 'malayalam', te: 'telugu', or: 'oriya'};
  const loadedFonts = new Set();
  function loadScriptFont(c) {
    const script = scriptFonts[c];
    if (!script || loadedFonts.has(script) || !('FontFace' in window)) return;
    loadedFonts.add(script);
    const family = 'Noto Sans ' + script[0].toUpperCase() + script.slice(1);
    const face = new FontFace(family, `url(/fonts/noto-sans-${script}.woff2) format("woff2")`, {weight: '100 900', display: 'swap'});
    document.fonts.add(face);
    face.load().catch(() => { /* System fonts stay in place. */ });
  }

  // Re-apply after the page scripts and nav.js have written their own words.
  let queued = false;
  const later = () => { if (!queued) { queued = true; queueMicrotask(() => { queued = false; renderPage(); }); } };
  document.addEventListener('swar-language', later);
  const watch = node => node && new MutationObserver(later).observe(node, {subtree: true, childList: true, characterData: true});
  watch(document.querySelector('#site-nav'));
  watch(document.querySelector('main'));
  new MutationObserver(translateNav).observe(root, {attributes: true, attributeFilter: ['data-theme']});

  // ---- Account: Password / Google / Mobile tabs (they only show and hide sections) ----
  const tabs = [...document.querySelectorAll('.auth-tabs [role=tab]')];
  function choose(tab, focus) {
    for (const other of tabs) {
      const on = other === tab;
      other.setAttribute('aria-selected', String(on));
      other.tabIndex = on ? 0 : -1;
      document.getElementById(other.getAttribute('aria-controls')).hidden = !on;
    }
    if (focus) tab.focus();
  }
  tabs.forEach((tab, i) => {
    tab.addEventListener('click', () => choose(tab));
    tab.addEventListener('keydown', event => {
      const step = {ArrowRight: 1, ArrowLeft: -1}[event.key];
      if (step) { event.preventDefault(); choose(tabs[(i + step + tabs.length) % tabs.length], true); }
      if (event.key === 'Home' || event.key === 'End') { event.preventDefault(); choose(tabs[event.key === 'Home' ? 0 : tabs.length - 1], true); }
    });
  });

  // ---- Desk: the waveform under the mic follows the call state shown by app.js ----
  const stage = document.querySelector('.voice-stage');
  if (stage) {
    const wave = stage.querySelector('.mic-wave');
    for (let i = 0; wave && i < 28; i++) {
      const bar = document.createElement('i');
      bar.style.setProperty('--i', i);
      bar.style.setProperty('--h', (0.3 + 0.7 * Math.abs(Math.sin(i * 1.7) * Math.cos(i * 0.45))).toFixed(2));
      wave.append(bar);
    }
    const start = document.getElementById('start');
    const status = document.getElementById('voice-status');
    const lang = document.getElementById('lang');
    const sync = () => {
      const ui = ((packs[lang && lang.value] || english).ui) || {};
      const text = status.textContent.trim();
      let state = 'idle';
      if (start.hidden) state = text === ui.listen ? 'listen' : text === ui.speaking ? 'speaking' : text === ui.processing ? 'waiting' : 'ready';
      if (stage.dataset.voice !== state) stage.dataset.voice = state;
    };
    new MutationObserver(sync).observe(stage, {subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ['hidden', 'disabled']});
    sync();
  }

  renderPage();
})();
