"""Turn the knowledge-base source data (make_kb.py) into au_kb_facts.json for the app.

Usage:  python tools/kb/build_facts.py [TARGET_DIR]     (default: data/kb)
"""
import json, re, sys, tempfile
from pathlib import Path
HERE = Path(__file__).resolve().parent
TARGET = sys.argv[1] if len(sys.argv) > 1 else str(HERE.parents[1] / 'data' / 'kb')
sys.argv = ['make_kb.py', tempfile.mkdtemp()]  # make_kb also writes the HTML; keep it out of the repo
ns = {}
exec((HERE / 'make_kb.py').read_text(encoding='utf-8'), ns)
U = ns['U']
def plain(s): return re.sub(r'<[^>]+>', '', s)
facts = {}
for doc, sections in (('CASA + TD KB', ns['casa_sections']), ('Assets KB', ns['assets_sections']), ('MF, HI, LI and 3-in-1 KB', ns['mf_sections']), ('Credit Cards KB', ns['cards_sections'])):
    for s in sections:
        for i, (k, v) in enumerate(s['facts'], 1):
            facts[f"{s['id']}-{i:02d}"] = dict(doc=doc, section=plain(s['h']), label=k, text=plain(v), url=U + s['src'][0])
M = 30.4375  # days in a month, for tenure bands
def band(label):
    nums = re.findall(r'(\d+) (month|day)s?', label)
    parts = re.split(r' to ', label)
    def days(p):
        d = 0
        for n, u in re.findall(r'(\d+) (month|day)s?', p): d += int(n) * (M if u == 'month' else 1)
        return d
    lo, hi = days(parts[0]), days(parts[1])
    if 'less than' in parts[1]: hi -= 1
    return round(lo, 2), round(hi, 2)
fd = [dict(tenure=t, lo=band(t)[0], hi=band(t)[1], general=g, senior=s, monthly_general=mg, monthly_senior=ms)
      for t, g, s, mg, ms in zip(ns['FD_T'], ns['FD_G'], ns['FD_S'], ns['MP_G'], ns['MP_S'])]
rd = []
for t, g, s in zip(ns['RD_T'], ns['RD_G'], ns['RD_S']):
    n = [int(x) for x in re.findall(r'\d+', t)]
    rd.append(dict(tenure=t, lo=n[0] * M, hi=n[-1] * M, general=g, senior=s))
out = dict(read_on='11 December 2026', note='Team-compiled from AU Small Finance Bank public web pages; not an official AU document.',
           facts=facts,
           rates=dict(fd=fd, fd_effective='1 September 2026', fd_senior_effective='10 June 2026', fd_url=U + ns['FD_SRC'],
                      rd=rd, rd_effective='1 September 2026', rd_url=U + ns['RD_SRC'],
                      sa=[dict(slab=a, rate=b) for a, b in ns['SA']], sa_effective='1 October 2026', sa_url=U + ns['SA_SRC']))
json.dump(out, open(TARGET + "/au_kb_facts.json", 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(len(facts), 'facts', len(fd), 'fd bands', len(rd), 'rd bands')
