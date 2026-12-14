"""Write a standalone comparison using local synthetic data only."""
import sys,json
from pathlib import Path
from html import escape


folder=Path(sys.argv[1])
def read(name):
    return json.loads((folder/(name+'.json')).read_text(encoding='utf8'))

def compare(a,b,c):
    x,y,z=map(read,(a,b,c))
    assert x["digest"]==y["digest"]==z["digest"]
    return list(zip(x["results"],y["results"],z["results"],strict=True))

latest=sys.argv[2] if len(sys.argv)>2 else "expanded-after"
additional=sys.argv[3] if len(sys.argv)>3 else "final-retest"
primary=compare("expanded-before","expanded-after",latest)
extra=compare("final-before","final-after",additional)
rows=primary+extra
assert len(set(a["text"] for a,b,c in rows))==714
def totals(group):
    return [sum(r[i]["passed"] for r in group) for i in range(3)]
print("Primary",totals(primary),"Additional",totals(extra))
html="""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1">
<title>SwarSetu · local comparison</title>
<style>body{max-width:1160px;margin:auto;padding:3%;background:#faf6ee;color:#28211c;font:16px/1.6 system-ui}
h1{line-height:1.15;letter-spacing:-.04em;font-size:clamp(2rem,5vw,4rem)}p{max-width:80ch}
summary{padding:14px 0;cursor:pointer}details{border-bottom:1px solid #dbcdbf}
th,td{text-align:left;padding:.4em 1em .4em 0}select,input{font:inherit;padding:.5em;max-width:90%;margin:.4em}
b{color:#00644e}strong{color:#ae360e}section{overflow:auto;background:#fff;padding:3%;border-radius:22px}small{color:#605149}
</style>
<b>SWARSETU / LOCAL EVALUATION</b><h1>715 turns in 13 languages</h1>
<p>Compared with 86d07bc on synthetic workbook data. 260 authored prompt frames with account and action variations yield 663 text turns. 52 additional turns (one Punjabi prompt repeats, 714 distinct questions overall) were checked before a further fraud fix. All prompts are developer-authored. No audio or live providers.</p>
<p>Checks cover intent and expected numbers, dates, case creation, refusal or proposed settings as applicable. These checks cannot detect every extra claim, incorrect translation or routing error. Scores after tuning are regression results.</p>
<section><table><tr><th>Language<th>Before<th>First revision<th>Final</tr>"""
langs=list(dict.fromkeys(a['lang'] for a,b,c in rows))
for lang in langs+["All"]:
    group=[r for r in rows if r[0]['lang']==lang or lang=="All"]
    print(lang,totals(group))
    html+='<tr><th>'+lang+''.join(f'<td>{x}/{len(group)}' for x in totals(group))+'</tr>'
html+='</table></section><h2>Review the replies</h2><select aria-label="Language" id="lang"><option value="">All languages</option>'
html+=''.join(f'<option>{x}</option>' for x in langs)
html+="""</select><select aria-label="Outcome" id="show"><option value="">All results</option><option value="improved">Improved</option>
<option value="failure">Final failures</option><option value="extra">Separate check</option></select>
<input id="term" aria-label="Search questions" placeholder="Search questions"><div id="count"></div>"""
for i,(a,b,c) in enumerate(rows):
    tags=('extra ' if i>=len(primary) else '')+('failure' if not c['passed'] else 'improved' if not a['passed'] else 'stable')
    html+=f'<details data-lang="{a["lang"]}" data-tags="{tags}"><summary><small>{i+1} · {a["lang"]} · {tags} · {a["kind"]}</small><br>{escape(a["text"])}</summary>'
    html+='<small>Expected evidence · '+escape(str(a["expected"]))+'</small>'
    if a["follow"]:
        html+='<p>Previous question · '+escape(rows[i-1][0]["text"])+'</p>'
    for title,x in [('Before',a),('First revision',b),('Final',c)]:
        if title=="First revision" and b["answer"]==c["answer"]:continue
        mark='<b>Pass</b>' if x['passed'] else '<strong>Miss</strong>'
        html+=f'<p>{title} · {mark} · {x["intent"]}<br>{escape(x["answer"])}</p>'
    html+='</details>'
html+="""<script>
function filter(){
const get=id=>document.getElementById(id).value;
let n=0;
for(const d of document.querySelectorAll('details')){
 d.hidden=!!((get('lang')&&d.dataset.lang!==get('lang'))||!d.dataset.tags.includes(get('show'))||
 !d.querySelector('summary').textContent.toLowerCase().includes(get('term').toLowerCase()));
 if(!d.hidden)n++;
}
document.getElementById('count').textContent=n+' results';
}
document.addEventListener('input',filter);filter();
</script>"""
(folder/('expanded-latest.html' if len(sys.argv)>2 else 'expanded.html')).write_text(html,encoding='utf8')
