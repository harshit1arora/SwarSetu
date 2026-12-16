"""Display data comes from the same authenticated transaction as the checked answer."""
import json
import time
from backend import speak, verification, card_dialog

def panel(db,cid,owner,result,lang):
    intent=result.get("intent")
    if result.get("replayed") or result.get('verification')=='withheld':
        return []
    if intent=='clarify' and result.get('specific'):
        row=db.execute('SELECT topic,operation,account FROM bank_context WHERE chat=?',(cid,)).fetchone()
        if row and row[0] in ('control','block_credit','block_debit') and (not row[1] or row[1] in ('temporary block','permanent block')):
            cards=[r[0] for r in db.execute("""SELECT a.card FROM bank_account a JOIN bank_pair p
                ON p.customer=a.customer JOIN bank_card b ON a.id=b.account
                WHERE p.owner=? AND a.card IS NOT NULL AND b.block='active'
                AND a.kind """+("='Credit'" if row[0]=='block_credit' else "<>'Credit'"),(owner,))]
            if cards:
                choices=[] if row[1] else list(card_dialog.CHOICES[lang])
                return [dict(kind="choose",cards=cards,choices=choices)]
    if result.get('verification')!='checked':return []
    if intent=='confirm' and result.get('proposal'):
        return [dict(kind='confirm',suffix=result["proposal"]["last4"],text=result["text"])]
    out=[]
    for topic in result.get('topics') or [intent]:
        item={'kind':topic}
        if topic in ('loan','fd'):
            row=db.execute("""SELECT d.value FROM bank_detail d JOIN bank_pair p ON p.customer=d.customer
                WHERE p.owner=? AND d.topic=?""",(owner,topic)).fetchone()
            if not row:continue
            data=json.loads(row[0])
            if topic=='loan':
                if data.get('emi') is not None:item['emi']=speak.rupees(data['emi'])
                if data.get('due'):item['due']=data['due']
                paid,left=data.get('paid'),data.get('remaining')
                if all(type(v)==int and v>=0 for v in (paid,left)) and paid+left:
                    item.update(paid=paid,remaining=left)
            else:
                for key in ('maturity','rate'):
                    if data.get(key) is not None:item[key]=str(data[key])
                if data.get('balance') is not None:item['deposit']=speak.rupees(data['balance'])
        elif topic=='balance':
            a=verification.account_row(db,cid,owner)
            if not a or a[3] is None:continue
            item.update(suffix=a[0][-4:],balance=speak.rupees(a[3]))
        elif topic in ('credit','card','transactions','kb','rates','knowledge','summary'):
            item['text']=result['text']
            if topic in ('kb','rates','knowledge'):item['kind']='knowledge'
        else:continue
        if len(item)>1:out.append(item)
    return out

def save(db,cid,panels,lang):
    for item in panels:
        if item['kind'] in ('balance','loan','fd'):
            db.execute('INSERT INTO desk_snapshot(chat,created,body,lang) VALUES(?,?,?,?)',
                       (cid,time.time(),json.dumps(item),lang))

def summary(db,cid,owner):
    # Historical records are separate from current balances and cannot trigger tools.
    rows=db.execute("""SELECT s.created,s.body FROM desk_snapshot s JOIN chats h ON h.id=s.chat
        WHERE s.chat=? AND h.owner=? ORDER BY s.created DESC LIMIT 100""",(cid,owner))
    entries=[];seen=set()
    for at,body in rows:
        item=json.loads(body)
        key=(item['kind'],item.get('suffix'))
        if key not in seen:
            entries.append(dict(**item,at=at))
            seen.add(key)
    for digits,op,receipt,at in db.execute("""SELECT u.last4,r.operation,u.receipt,m.created
        FROM audit u JOIN bank_request r ON r.op=u.op AND r.chat=u.owner
        JOIN chats h ON h.id=r.chat JOIN messages m ON m.chat=h.id AND m.role='receipt'
        WHERE h.id=? AND h.owner=? AND m.body LIKE '%' || u.receipt""",(cid,owner)):
        entries.append(dict(kind='receipt',suffix=digits,operation=op,receipt=receipt,at=at))
    return sorted(entries,key=lambda x:x['at'])
