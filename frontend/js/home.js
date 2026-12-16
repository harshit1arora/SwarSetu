// Home page: translations, scroll reveals, the conversation demo, the pinned example
// cards, the voice-to-action ribbon and the lazily loaded hero scene.
(() => {
  const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const motion = !reduceMotion && 'IntersectionObserver' in window;
  const root = document.documentElement;
  if (motion) root.classList.add('home-motion');
  const packs = window.SWAR_LANGUAGES || {};
  const english = (packs.en && packs.en.home) || {};
  const picker = document.querySelector('#site-language');
  const dev = /^(localhost|127\.0\.0\.1|\[::1\])$/.test(location.hostname);

  // ---- Language ---------------------------------------------------------------
  // The landing page opens in English until the visitor picks a language.
  if (picker && !localStorage.getItem('swarsetu-call-language')) picker.value = 'en';
  let code = picker && packs[picker.value] ? picker.value : 'en';
  let strings = english;
  const langTag = c => c === 'mix' ? 'hi-Latn' : c;
  const nameOf = c => (packs[c] && packs[c].name) || c;
  const t = key => strings[key] || english[key] || '';
  const lineIn = (c, key) => ((packs[c] && packs[c].home) || {})[key] || english[key] || '';

  function setText(node, text) { if (node && text && node.textContent !== text) node.textContent = text; }
  function setAttr(node, name, text) { if (node && text && node.getAttribute(name) !== text) node.setAttribute(name, text); }

  // nav.js builds the header. On the home page it becomes one floating pill bar:
  // the brand gets its "Powered by AU Bank" line, and the language picker and theme
  // button move out of the top strip into the bar, so the strip can go.
  (function pillNav() {
    const nav = document.querySelector('#site-nav');
    const bar = nav && nav.querySelector('.mainnav');
    if (!bar) return;
    const mark = bar.querySelector('.wordmark');
    const name = [...mark.childNodes].find(n => n.nodeType === 3 && n.textContent.trim());
    if (name && !mark.querySelector('.brand-lockup')) {
      const lockup = document.createElement('span');
      lockup.className = 'brand-lockup';
      lockup.innerHTML = '<span>SwarSetu</span><small class="bank-credit">Powered by AU Bank</small>';
      name.replaceWith(lockup);
    }
    // Newer nav.js already groups the picker and theme button; only older markup needs it.
    if (bar.querySelector('.nav-preferences')) return;
    const prefs = document.createElement('div');
    prefs.className = 'nav-preferences';
    const pickerNode = nav.querySelector('#site-language');
    const themeNode = nav.querySelector('#theme');
    if (pickerNode) prefs.append(pickerNode);
    if (themeNode) prefs.append(themeNode);
    bar.insertBefore(prefs, bar.querySelector('.account-link'));
    const strip = nav.querySelector('.utility');
    if (strip) strip.remove();
  })();

  // Only the words of the header are swapped here.
  function translateNav() {
    const nav = document.querySelector('#site-nav');
    if (!nav) return;
    // Swap only the words of the credit line, so the AU Bank logo inside it stays.
    const credit = nav.querySelector('.bank-credit');
    const creditText = credit && [...credit.childNodes].find(n => n.nodeType === 3 && n.textContent.trim());
    if (creditText) { if (creditText.data !== t('navPowered')) creditText.data = t('navPowered'); }
    else setText(credit, t('navPowered'));
    setText(nav.querySelector('.mainnav>a:nth-child(2)'), t('navDesk'));
    setText(nav.querySelector('.mainnav summary'), t('navServices'));
    setText(nav.querySelector('.drop a:nth-child(1)'), t('navReport'));
    setText(nav.querySelector('.drop a:nth-child(2)'), t('navApprove') + ' ↗');
    setText(nav.querySelector('a.account-link'), t('navSignIn'));
    setText(document.querySelector('#closing-signup'), packs[code]?.signup || packs[code]?.auth?.register || 'Create account');
    setText(nav.querySelector('.profile-menu button'), t('navSignOut'));
    const signOut = nav.querySelector('button.account-link');
    if (signOut) {
      const who = signOut.textContent.split(' · ').slice(1).join(' · ');
      setText(signOut, who ? t('navSignOut') + ' · ' + who : t('navSignOut'));
    }
    const theme = nav.querySelector('#theme');
    if (theme) {
      const dark = root.dataset.theme === 'dark';
      setText(theme, dark ? '☀' : '☾');
      setAttr(theme, 'title', t(dark ? 'navLight' : 'navDark'));
      setAttr(theme, 'aria-label', t(dark ? 'navLight' : 'navDark'));
    }
    setAttr(nav.querySelector('#site-language'), 'aria-label', t('navLanguage'));
  }

  const rerenders = [];
  // Indian-script fonts are self-hosted and fetched only for the language in use.
  const scriptFonts = {hi: 'devanagari', mr: 'devanagari', ta: 'tamil', bn: 'bengali', as: 'bengali',
    gu: 'gujarati', pa: 'gurmukhi', kn: 'kannada', ml: 'malayalam', te: 'telugu', or: 'oriya'};
  const loadedFonts = new Set();
  function loadScriptFont(c) {
    const script = scriptFonts[c];
    if (!script || loadedFonts.has(script) || !('FontFace' in window)) return;
    loadedFonts.add(script);
    const family = 'Noto Sans ' + script[0].toUpperCase() + script.slice(1);
    const face = new FontFace(family, `url(/fonts/noto-sans-${script}.woff2) format("woff2")`,
      {weight: '100 900', display: 'swap'});
    document.fonts.add(face);
    face.load().then(() => fitDemo()).catch(() => { /* System fonts stay in place. */ });
  }

  function render(next) {
    code = packs[next] ? next : 'en';
    strings = (packs[code] && packs[code].home) || english;
    if (dev && code !== 'en') {
      const missing = Object.keys(english).filter(key => !strings[key]);
      if (missing.length) console.warn(`[home] ${code} is missing ${missing.length} string(s), showing English:`, missing.join(', '));
    }
    root.lang = langTag(code);
    document.title = t('title');
    setAttr(document.querySelector('meta[name=description]'), 'content', t('heroLede'));
    document.querySelectorAll('[data-i18n]').forEach(node => setText(node, t(node.dataset.i18n)));
    // "*word*" in a string gets the one italic serif accent (only the hero's "voice").
    document.querySelectorAll('[data-i18n-accent]').forEach(node => {
      const parts = t(node.dataset.i18nAccent).split('*');
      if (node.textContent === parts.join('')) return;
      node.textContent = '';
      parts.forEach((part, i) => {
        if (!part) return;
        if (i % 2) { const em = document.createElement('em'); em.className = 'accent'; em.textContent = part; node.append(em); }
        else node.append(part);
      });
    });
    loadScriptFont(code);
    document.querySelectorAll('[data-i18n-aria]').forEach(node => setAttr(node, 'aria-label', t(node.dataset.i18nAria)));
    translateNav();
    rerenders.forEach(fn => fn());
  }
  document.addEventListener('swar-language', () => { if (picker) render(picker.value); });
  const navRoot = document.querySelector('#site-nav');
  if (navRoot) new MutationObserver(translateNav).observe(navRoot, {subtree: true, childList: true, characterData: true});

  // The selected language first, then a fixed spread of others.
  const spread = ['en', 'hi', 'ta', 'mr', 'bn', 'mix', 'gu', 'te', 'kn', 'ml', 'pa', 'as', 'or'];
  const languagesFrom = (first, pool = spread) => [first, ...pool.filter(c => c !== first && packs[c])];

  // ---- Scroll reveals: 250ms, 50ms stagger, start at 10% in view -------------------
  if (motion) {
    const reveal = new IntersectionObserver(entries => {
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        entry.target.classList.add('is-in');
        reveal.unobserve(entry.target);
      }
    }, {threshold: 0.1});
    document.querySelectorAll('[data-reveal]').forEach(node => reveal.observe(node));
  } else {
    document.querySelectorAll('[data-reveal]').forEach(node => node.classList.add('is-in'));
  }

  // ---- Conversation demo: one use case at a time, in the navbar language ------------
  // Cycles every 3s while on screen; Next or a tab switches instantly.
  const demo = document.querySelector('#demo');
  const script = demo.querySelector('.demo-script');
  const caller = demo.querySelector('#demo-caller');
  const reply = demo.querySelector('#demo-reply');
  const source = demo.querySelector('#demo-source');
  const caseTabs = [...demo.querySelectorAll('[role=tab]')];
  let demoIndex = 0, autoplay = motion, demoVisible = false, demoTimer = 0, swapTimer = 0;

  function showDemo(index, animate) {
    demoIndex = (index + caseTabs.length) % caseTabs.length;
    const tab = caseTabs[demoIndex];
    caseTabs.forEach((b, i) => {
      b.setAttribute('aria-selected', String(i === demoIndex));
      b.tabIndex = i === demoIndex ? 0 : -1;
    });
    script.setAttribute('aria-labelledby', tab.id);
    // Centre the active pill in the sideways-scrolling row (without moving the page).
    const row = tab.parentElement;
    if (row.scrollWidth > row.clientWidth) {
      const centre = tab.offsetLeft - row.offsetLeft + tab.offsetWidth / 2;
      row.scrollTo({left: Math.max(0, centre - row.clientWidth / 2), behavior: motion ? 'smooth' : 'auto'});
    }
    const apply = () => {
      setText(caller, t('q' + tab.dataset.case));
      setText(reply, t('a' + tab.dataset.case));
      // Knowledge-base answers show where the figure comes from (e.g. KB4 · RATES-FD).
      const cite = t('s' + tab.dataset.case);
      source.textContent = cite;
      source.hidden = !cite;
      script.classList.remove('is-out');
    };
    clearTimeout(swapTimer);
    if (animate && motion) { script.classList.add('is-out'); swapTimer = setTimeout(apply, 140); }
    else apply();
  }
  function schedule() {
    clearInterval(demoTimer);
    if (autoplay && demoVisible) demoTimer = setInterval(() => showDemo(demoIndex + 1, true), 3000);
  }
  // Reserve the height of the tallest example so the page never jumps when it changes.
  function fitDemo() {
    const probe = script.cloneNode(true);
    probe.removeAttribute('id');
    probe.setAttribute('aria-hidden', 'true');
    probe.classList.remove('is-out');
    Object.assign(probe.style, {position: 'absolute', visibility: 'hidden', minHeight: '0', width: script.clientWidth + 'px'});
    // Group writes before reading geometry to avoid one forced layout per tab.
    const probes = Array.from(caseTabs,tab=>{
      const node=probe.cloneNode(true);
      const [q,a]=node.querySelectorAll('.demo-text');
      q.textContent=t('q'+tab.dataset.case);
      a.textContent=t('a'+tab.dataset.case);
      return node;
    });
    script.parentElement.append(...probes);
    const tallest=Math.max(0,...probes.map(node=>node.offsetHeight));
    probes.forEach(node=>node.remove());
    if (tallest) script.style.minHeight = Math.ceil(tallest) + 'px';
  }
  rerenders.push(() => { showDemo(demoIndex, false); fitDemo(); });
  let fitTimer = 0;
  addEventListener('resize', () => { clearTimeout(fitTimer); fitTimer = setTimeout(fitDemo, 150); });
  if (document.fonts) document.fonts.ready.then(fitDemo);
  caseTabs.forEach((tab, index) => {
    tab.addEventListener('click', () => {
      autoplay = false;                  // A visitor's own choice stops the cycle.
      clearInterval(demoTimer);
      showDemo(index, true);
    });
    tab.addEventListener('keydown', e => {
      const step = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0;
      if (!step) return;
      e.preventDefault();
      autoplay = false; clearInterval(demoTimer);
      showDemo(index + step, true);
      caseTabs[demoIndex].focus();
    });
  });
  demo.querySelector('.demo-next').addEventListener('click', () => { showDemo(demoIndex + 1, true); schedule(); });
  if (motion) {
    new IntersectionObserver(([entry]) => { demoVisible = entry.isIntersecting; schedule(); }, {threshold: 0.3}).observe(demo);
  }

  // ---- Example cards: six cards, six languages, selected language first -------------
  const examples = document.querySelector('#examples');
  const track = examples.querySelector('.examples-track');
  const cards = [...track.querySelectorAll('.ex-card')];
  rerenders.push(() => {
    const order = languagesFrom(code);
    cards.forEach((card, i) => {
      const c = order[i % order.length];
      const line = card.querySelector('.ex-line');
      line.lang = langTag(c);
      setText(line, lineIn(c, card.dataset.line));
      setText(card.querySelector('.ex-label'), nameOf(c) + ' · ' + t(card.dataset.topic));
    });
  });

  // Only cards on screen animate; the balance counts up while visible.
  const money = new Intl.NumberFormat('en-IN', {style: 'currency', currency: 'INR', maximumFractionDigits: 0});
  const counter = track.querySelector('.ex-count');
  let countFrame = 0;
  function count() {
    const goal = Number(counter.dataset.to) || 0;
    const begin = performance.now();
    const step = now => {
      const k = ((now - begin) % 3000) / 800;
      const eased = k >= 1 ? 1 : 1 - Math.pow(1 - k, 3);
      counter.textContent = money.format(Math.round(goal * eased));
      countFrame = requestAnimationFrame(step);
    };
    countFrame = requestAnimationFrame(step);
  }
  if (motion) {
    const onScreen = new IntersectionObserver(entries => {
      for (const entry of entries) {
        entry.target.classList.toggle('is-on', entry.isIntersecting);
        if (entry.target.contains(counter)) {
          cancelAnimationFrame(countFrame);
          if (entry.isIntersecting) count();
        }
      }
    });
    cards.forEach(card => onScreen.observe(card));
  }

  // ---- Voice ribbon ----------------------------------------------------------------
  const ribbon = document.querySelector('#how');
  const words = ribbon.querySelector('.rb-words');
  const wave = ribbon.querySelector('.rb-wave');
  const tags = [...ribbon.querySelectorAll('.rb-tags li')];
  const languageTag = ribbon.querySelector('.rb-language');
  let wordNodes = [], bars = [], ribbonCode = '';

  // One example, in the language chosen in the navbar.
  function loadExample() {
    if (ribbonCode === code) return;
    ribbonCode = code;
    words.lang = langTag(code);
    words.textContent = '';
    // "[old]" marks the word the caller takes back, "{fix}" the correction.
    for (const part of t('ribbonLine').match(/\[[^\]]+\]|\{[^}]+\}|[^\s[{]+/g) || []) {
      const span = document.createElement('span');
      if (part[0] === '[') { span.className = 'w-old'; span.textContent = part.slice(1, -1); }
      else if (part[0] === '{') { span.className = 'w-fix'; span.textContent = part.slice(1, -1); }
      else span.textContent = part;
      words.append(span, ' ');
    }
    wordNodes = [...words.querySelectorAll('span')];
    setText(languageTag, nameOf(code));
    languageTag.lang = langTag(code);
    // A fixed, speech-like bar pattern per language: louder on content words.
    const index = Math.max(0, Object.keys(packs).indexOf(code));
    let seed = index * 97 + 13;
    const rand = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    bars = Array.from({length: 64}, (_, i) => {
      const syllable = 0.35 + 0.65 * Math.abs(Math.sin(i * 0.55 + index));
      return Math.max(0.12, syllable * (0.45 + 0.55 * rand()));
    });
    ribbonDraw(performance.now());
    ribbonApply(true);
  }
  rerenders.push(loadExample);

  let ribbonP = motion ? 0 : 1, ribbonShown = -1;
  const accent = () => getComputedStyle(document.body).getPropertyValue('--accent').trim() || '#B5531B';
  const ink = () => getComputedStyle(document.body).getPropertyValue('--ink').trim() || '#141414';

  function ribbonDraw(now) {
    const ctx = wave.getContext('2d');
    const {width, height} = wave.getBoundingClientRect();
    if (!ctx || !width) return;
    const scale = Math.min(devicePixelRatio || 1, 2);
    if (wave.width !== Math.round(width * scale)) { wave.width = Math.round(width * scale); wave.height = Math.round(height * scale); }
    ctx.setTransform(scale, 0, 0, scale, 0, 0);
    ctx.clearRect(0, 0, width, height);
    const head = Math.min(1, Math.max(0, (ribbonP - 0.03) / 0.35));   // How much has been "heard".
    const flowing = Math.min(1, Math.max(0, (ribbonP - 0.38) / 0.1));  // Then the wave leaves for the engine.
    const gap = width / bars.length, barW = Math.max(2, gap * 0.5);
    const [hot, cold] = [accent(), ink()];
    bars.forEach((amp, i) => {
      const x = i * gap + (gap - barW) / 2, at = i / bars.length;
      const heard = at <= head;
      const live = motion && heard && at > head - 0.12 && head < 1 ? 0.75 + 0.25 * Math.sin(now / 90 + i * 1.7) : 1;
      const h = Math.max(2, amp * live * (heard ? 1 : 0.35) * (1 - flowing * 0.7 * at) * height * 0.92);
      ctx.globalAlpha = heard ? 1 - flowing * 0.5 : 0.18;
      ctx.fillStyle = heard ? hot : cold;
      ctx.beginPath();
      ctx.roundRect ? ctx.roundRect(x, (height - h) / 2, barW, h, barW / 2) : ctx.rect(x, (height - h) / 2, barW, h);
      ctx.fill();
    });
    ctx.globalAlpha = 1;
  }

  function ribbonApply(force) {
    const p = ribbonP;
    const shown = Math.round(p * 1000);
    if (!force && shown === ribbonShown) return;
    ribbonShown = shown;
    const n = wordNodes.length;
    wordNodes.forEach((node, i) => node.classList.toggle('w-hidden', p < 0.05 + 0.33 * (i / n)));
    ribbon.classList.toggle('flowing', p >= 0.38);
    ribbon.classList.toggle('thinking', p >= 0.42);
    tags.forEach(li => li.classList.toggle('on', p >= Number(li.dataset.at)));
    ribbon.classList.toggle('fixed', p >= 0.64);
    ribbon.classList.toggle('confirm', p >= 0.8);
    ribbon.classList.toggle('approved', p >= 0.92);
    ribbon.style.setProperty('--flow', p.toFixed(3));
  }

  // Convert vertical travel through the pinned examples into horizontal travel.
  if (motion) {
    const pin = examples.querySelector('.examples-pin');
    const nav = document.querySelector('#site-nav');
    let travel = 0, runway = 0, top = 0, frame = 0;
    function moveCards() {
      frame = 0;
      if (!runway) return;
      const progress = Math.max(0, Math.min(1, (top - examples.getBoundingClientRect().top) / runway));
      track.style.setProperty('--x', -travel * progress + 'px');
      const center = pin.clientWidth / 2;
      const distance = card => Math.abs(card.getBoundingClientRect().left + card.offsetWidth / 2 - center);
      const focused = cards.reduce((best, card) => distance(card) < distance(best) ? card : best);
      cards.forEach(card => card.classList.toggle('is-focus', card === focused));
    }
    function measureCards() {
      root.classList.add('pin-cards');
      top = Math.min(nav.offsetHeight + 12, innerHeight - pin.offsetHeight);
      travel = Math.max(0, track.offsetWidth - pin.clientWidth);
      runway = Math.round(travel * 0.65);
      pin.style.setProperty('--card-top', top + 'px');
      examples.style.height = pin.offsetHeight + runway + 1 + 'px';
      moveCards();
    }
    addEventListener('scroll', () => {
      if (!frame) frame = requestAnimationFrame(moveCards);
    }, {passive:true});
    new ResizeObserver(measureCards).observe(pin);
    addEventListener('resize', measureCards);
    rerenders.push(measureCards);
  }

  // Play the walkthrough in place when it comes into view.
  // The first row owns keyboard focus. Its visual copy closes the loop.
  function setupLanguageBand() {
    const band = document.querySelector('.language-band');
    if (!band || !picker) return;
    const view = band.querySelector('.language-window');
    const row = view.firstElementChild;
    const control = band.querySelector('.language-motion');
    const labels = {
      en:['Pause','Play'], mix:['Rokein','Chalayen'], hi:['रोकें','चलाएँ'],
      mr:['थांबवा','सुरू करा'], gu:['રોકો','ચાલુ કરો'], pa:['ਰੋਕੋ','ਚਲਾਓ'],
      bn:['থামান','চালান'], as:['ৰখাওক','চলাওক'], or:['ରୋକନ୍ତୁ','ଚଲାନ୍ତୁ'],
      ta:['நிறுத்து','இயக்கு'], te:['ఆపండి','కొనసాగించండి'], kn:['ನಿಲ್ಲಿಸಿ','ಮುಂದುವರಿಸಿ'],
      ml:['നിർത്തുക','തുടരുക']
    };
    for (const key of Object.keys(labels)) {
      const item = document.createElement('button');
      item.type = 'button';
      item.lang = langTag(key);
      item.dataset.locale = key;
      item.textContent = nameOf(key);
      row.append(item);
    }
    const copy = row.cloneNode(true);
    copy.setAttribute('aria-hidden','true');
    for (const item of copy.children) item.tabIndex = -1;
    view.append(copy);
    const motionPref = matchMedia('(prefers-reduced-motion: reduce)');
    let paused = motionPref.matches, visible = false, hovering = false, touching = false;
    let frame = 0, last = 0, fraction = 0;
    function refresh() {
      control.hidden = false;
      control.classList.toggle('paused', paused);
      control.setAttribute('aria-label', (labels[code] || labels.en)[Number(paused)] + ' · ' + t('navLanguage'));
      for (const item of view.querySelectorAll('button')) {
        item.setAttribute('aria-pressed', String(item.dataset.locale === code));
      }
    }
    function tick(now) {
      const width = row.offsetWidth;
      fraction += Math.min(now - last, 64) * (view.clientWidth < 600 ? .026 : .039);
      last = now;
      if (fraction >= 1 && width) {
        view.scrollLeft = (view.scrollLeft + Math.floor(fraction)) % width;
        fraction %= 1;
      }
      frame = requestAnimationFrame(tick);
    }
    function sync() {
      cancelAnimationFrame(frame);
      if (visible && !paused && !hovering && !touching && !view.querySelector(':focus-visible')) {
        last = performance.now();
        frame = requestAnimationFrame(tick);
      }
    }
    function pause(value) { paused = value; refresh(); sync(); }
    control.onclick = () => pause(!paused);
    motionPref.addEventListener('change', e => pause(e.matches));
    view.onpointerenter = e => { hovering = e.pointerType === 'mouse'; sync(); };
    view.onpointerleave = () => { hovering = touching = false; sync(); };
    view.onpointerdown = () => { touching = true; sync(); };
    view.onpointerup = view.onpointercancel = () => { touching = false; sync(); };
    view.addEventListener('touchmove', () => { if (!paused) pause(true); }, {passive:true});
    view.onfocusin = e => {
      if (e.target.matches('button:focus-visible')) {
        e.target.scrollIntoView({block:'nearest',inline:'center'});
        sync();
      }
    };
    view.onfocusout = () => queueMicrotask(sync);
    view.onclick = e => {
      const item = e.target.closest('[data-locale]');
      if (!item) return;
      picker.value = item.dataset.locale;
      picker.dispatchEvent(new Event('change',{bubbles:true}));
    };
    rerenders.push(refresh);
    function show(active) {
      visible = active;
      if (visible) Object.keys(labels).forEach(loadScriptFont);
      sync();
    }
    if ('IntersectionObserver' in window) {
      new IntersectionObserver(([entry]) => show(entry.isIntersecting)).observe(band);
    } else show(true);
  }
  setupLanguageBand();


  render(code);
  const redrawRibbon = () => ribbonDraw(performance.now());
  new ResizeObserver(redrawRibbon).observe(wave);
  new MutationObserver(redrawRibbon).observe(root, {attributes:true, attributeFilter:['data-theme']});
  if (motion) {
    const observer = new IntersectionObserver(entries => {
      if (!entries.some(entry => entry.isIntersecting)) return;
      observer.disconnect();
      const start = performance.now();
      function advance(now) {
        ribbonP = Math.min(1, (now - start) / 1800);
        ribbonApply(false);
        ribbonDraw(now);
        if (ribbonP < 1) requestAnimationFrame(advance);
      }
      requestAnimationFrame(advance);
    });
    observer.observe(wave);
  }

  // ---- Hero scene: load Three.js only when the hero is on screen and WebGL works ------
  const visual = document.querySelector('.hero-visual');
  const canvas = visual && visual.querySelector('.orb-canvas');
  function webglAvailable() {
    try {
      const probe = document.createElement('canvas');
      return !!(window.WebGLRenderingContext && (probe.getContext('webgl2') || probe.getContext('webgl')));
    } catch { return false; }
  }
  if (!canvas || reduceMotion || !('IntersectionObserver' in window)) return;
  const lite = matchMedia('(max-width: 820px), (pointer: coarse)').matches;
  const loader = new IntersectionObserver(([entry]) => {
    if (!entry.isIntersecting) return;
    loader.disconnect();
    import('/home-scene.js')
      .then(scene => scene.start({canvas, container: visual, lite}))
      .then(ok => { if (ok) visual.classList.add('scene-ready'); })
      .catch(() => { /* Keep the static illustration. */ });
  }, {rootMargin: '200px'});
  // Give the static hero a paint before initializing the GPU.
  requestAnimationFrame(() => requestAnimationFrame(() => {
    if (webglAvailable()) loader.observe(visual);
  }));
})();
