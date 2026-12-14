"""Generate an offline, aggregate-first demo from local evaluation JSON files."""
import json
from pathlib import Path
from html import escape

root=Path(__file__).resolve().parents[1]/'judge'
languages="English Hindi Hinglish Gujarati Marathi Tamil Telugu Kannada Malayalam Bengali Punjabi Assamese Odia".split()
def load(name):
    return json.loads((root/(name+'.json')).read_text(encoding='utf8'))

def rate(rows):
    return sum(x['passed'] for x in rows)

def compare(name):
    a,b=[load(name+'-'+v) for v in ['before','after']]
    assert a['hash']==b['hash']
    return list(zip(a['results'],b['results'],strict=True))

tests=compare('field')+compare('unseen')
html="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>SwarSetu · Evaluation</title>
<style>
body{background:#f8f3eb;color:#27231f;font:16px/1.55 system-ui;margin:auto;max-width:1024px;padding:4vw}
header{background:#143936;color:#fffaf0;border-radius:24px;padding:4vw}h1{font-size:clamp(28px,5vw,54px);line-height:1.1;letter-spacing:-.04em}b{color:#a44012}header b{color:#ffbf8c}
section,article{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(220px,100%),1fr));gap:16px;margin:18px 0}
div,details{background:#fffdf8;border-radius:16px;padding:18px;margin-bottom:8px}
summary{cursor:pointer;font-weight:600}strong{font-size:28px;display:block;color:#176454}small{color:#695748}
article div{background:#f6f2eb;overflow-wrap:anywhere}article div+div{background:#e3f3ec}
</style><header><b>SWARSETU / LOCAL EVALUATION</b><h1>From question to verified action</h1>
Baseline 815f644 → local revision · Synthetic banking data · Selected language · Text input</header><section>"""
for title,rows in [('Development turns',tests[:78]),('Additional turns',tests[78:])]:
    a,b=zip(*rows)
    html+=f'<div>{title}<strong>{rate(a)} → {rate(b)} / {len(rows)}</strong>Matched expected outcome</div>'
old,new=load('graded-before'),load('graded-after')
html+=f"""<div>Existing scenarios<strong>{old['summary']['passed']} → {new['summary']['passed']} / 40</strong>Corrected scoring on both builds</div></section>
<h2>Inspect the replies</h2><p>Each language has six development turns and three additional turns written after tuning. Open a language to compare replies. These tests check selected facts and actions. They do not assess accent, latency or pronunciation.</p>"""
for lang,label in zip(dict.fromkeys(x['lang'] for x,y in tests),languages,strict=True):
    pairs=[(x,y) for x,y in tests if x['lang']==lang]
    a,b=zip(*pairs)
    html+=f'<details><summary>{label} · {rate(a)} → {rate(b)} / 9</summary>'
    for i,(x,y) in enumerate(pairs):
        assert x['q']==y['q']
        html+='<small>'+('Development' if i<6 else 'Additional')+'</small><h3>'+escape(x['q'])+'</h3><article>'
        for tag,t in [('Before',x),('After',y)]:
            html+=f'<div><b>{tag} · {escape(t["intent"])}</b><br>'+escape(t["a"])+'</div>'
        html+='</article>'
    html+='</details>'
html+='<h2>Remaining misses on the existing benchmark</h2>'
for r in new['results']:
    if not r['passed']:
        html+='<div>'+escape(r['id']+' · '+r['turns'][0]['say'])+'<p>'+escape(r['turns'][0]['actual'])+'</p></div>'
html+="""<h2>Scope and limitations</h2>
<p>The additional questions use different topics but the same synthetic customer. The three tests per language are Platinum balance, FD maturity date and a POS change. A pass on an action checks the proposed channel, direction and card ending. It does not mean a payment or real banking operation occurred.</p>
<p>In the separate wallet test, the sample customer requested an ATM change, confirmed it verbally through a text turn, and approved via the sample MPIN. The runner checks state before and after, unchanged POS and online settings, and the receipt. No SMS or external LLM is required.</p>
<p>The browser handoff uses WebRTC with simulated microphones on one machine. There is no TURN service. Production network reachability and live speech delay remain unverified.</p>"""
html+='<p>H12, H18 and H20 use the current workbook. Action checks include direction. The original frozen questions are unchanged. No independent human assessment was performed.</p></html>'
(root/'review.html').write_text(html,encoding='utf8')
