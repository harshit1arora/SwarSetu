(() => {
  // "Try a sample customer": shown only when the server offers sample customers (synthetic stand-in data).
  const t=SiteUI.get(),pLang=SWAR_LANGUAGES[SiteUI.code()];
  const forms = document.querySelectorAll('.account-layout form');
  const form = forms[forms.length - 1];
  if (!form) return;
  const box = document.createElement('section');
  box.className = 'sample-customers';
  box.hidden = true;
  box.setAttribute('aria-labelledby', 'sample-title');
  box.innerHTML = '<h2 id="sample-title">Try a sample customer</h2><p class="sample-note"></p><div class="sample-list"></div><p class="sample-status" role="status"></p>';
  form.after(box);
  const post = (path, body = {}) => fetch(path, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)})
    .then(async r => ({ok: r.ok, data: await r.json()}));
  post('/api/sample/list').then(({ok, data}) => {
    if (!ok || !data.samples || !data.samples.length) return;
    box.querySelector('#sample-title').textContent=t.sample;
    box.querySelector('.sample-note').textContent=t.notice+' Demo only. No real MPIN or OTP. Each sample login starts with an empty history.';
    for (const s of data.samples) {
      const button = document.createElement('button');
      button.type = 'button'; button.className = 'light';
      button.textContent = t.sample+' '+s.slot+' · '+s.detail.replace('savings',HOME_COPY[SiteUI.code()]['Savings accounts ↗'].replace('↗','')).replace('loan',HOME_COPY[SiteUI.code()].Loans).replace('credit card',HOME_COPY[SiteUI.code()].Cards);
      button.onclick = async () => {
        const status = box.querySelector('.sample-status');
        status.textContent = pLang.ui.processing;
        const {ok, data: out} = await post('/api/sample/login', {slot: s.slot});
        if (!ok) { status.textContent = out.error || 'Sample login unavailable.'; return; }
        status.textContent = '';
        const done = document.createElement('div');
        done.className = 'sample-done';
        const p = document.createElement('p');
        p.textContent = t.sample+' '+s.slot+' · '+pLang.cardApproval+' · MPIN '+out.mpin.split('').join(' ')+' · '+t.notice;
        const go = document.createElement('a');
        go.href = SiteUI.destination(); go.textContent = ({'/history':pLang.history,'/profile':t.edit,'/bank':pLang.cardApproval})[SiteUI.destination()]||pLang.home.ctaDesk;
        done.append(p, go);
        box.querySelector('.sample-list').replaceChildren(done);
      };
      box.querySelector('.sample-list').append(button);
    }
    box.hidden = false;
  }).catch(() => {});
})();
