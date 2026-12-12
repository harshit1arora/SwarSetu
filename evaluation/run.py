"""Measure one first turn per fresh chat; never touches the deployment database."""
import csv
import os
import tempfile
import sys
from pathlib import Path
from contextlib import closing
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend import chats
import server
from backend import storage

def evaluate(input_name='phrases.psv', output_name='results.md'):
    here=Path(__file__).parent
    with (here/input_name).open(encoding="utf-8-sig") as f:
        labels,*rows=list(csv.reader(f,delimiter="|"))
    assert {r[0] for r in rows}==set(server.LANGUAGES)
    total=len(labels)-1
    lines=["# Offline routing evaluation","",f"{total} independently worded first turns per language. Accuracy includes correctly declined unsupported requests. Abstention is the fraction of all turns that returned no intent or action. {labels.count('unsupported')} prompts per language are outside scope. These authored translations have not had native-speaker validation. External LLM and audio recognition are excluded.","",f"| Language | Correct / {total} | Accuracy | Abstained / {total} | Abstain rate |","|---|---:|---:|---:|---:|"]
    with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{"DATABASE_URL":"","GROQ_API_KEY":"","VERCEL":""}),patch.object(server,"DB",Path(tmp)/"eval.db"):
        server.init()
        with closing(storage.connect(server.DB)) as db,db:
            storage.begin_write(db)
            for lang,*phrases in rows:
                assert len(phrases)==total
                correct=abstain=0
                for expected,text in zip(labels[1:],phrases):
                    chat=chats.dispatch(db,"start",{"lang":lang},"benchmark",server.api,server.LANGUAGES)["call"]
                    reply=chats.dispatch(db,"turn",{"call":chat,"text":text},"benchmark",server.api,server.LANGUAGES)
                    actual=reply.get("intent")
                    if not actual:
                        status=server.api(db,"status",{"call":chat})
                        actual="handoff" if reply.get("case") else "block_card" if status["state"]=="pending" else "unsupported"
                    correct+=actual==expected
                    abstain+=actual=="unsupported"
                lines.append(f"| {lang} | {correct} | {correct/total:.1%} | {abstain} | {abstain/total:.1%} |")
    (here/output_name).write_text("\n".join(lines)+"\n",encoding="utf8")
if __name__=="__main__":evaluate(*sys.argv[1:])
