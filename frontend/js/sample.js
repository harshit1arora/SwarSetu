(() => {
  // "Try a sample customer": shown only when the server offers sample customers (synthetic stand-in data).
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
    box.querySelector('.sample-note').textContent = data.notice;
    for (const s of data.samples) {
      const button = document.createElement('button');
      button.type = 'button'; button.className = 'light';
      button.textContent = s.label + ' · ' + s.detail;
      button.onclick = async () => {
        const status = box.querySelector('.sample-status');
        status.textContent = 'Signing in…';
        const {ok, data: out} = await post('/api/sample/login', {slot: s.slot});
        if (!ok) { status.textContent = out.error || 'Sample login unavailable.'; return; }
        status.textContent = '';
        const done = document.createElement('div');
        done.className = 'sample-done';
        const p = document.createElement('p');
        p.textContent = out.label + ' is signed in. Sample MPIN for wallet approvals: ' + out.mpin.split('').join(' ') + '. ' + out.notice;
        const go = document.createElement('a');
        go.href = '/desk';  go.textContent = 'Open the call desk';
        done.append(p, go);
        box.querySelector('.sample-list').replaceChildren(done);
      };
      box.querySelector('.sample-list').append(button);
    }
    box.hidden = false;
  }).catch(() => {});
})();
