"""Aggregate only allowlisted operational fields. Never export caller text or IDs."""
from collections import Counter,defaultdict
from datetime import datetime,timezone
import json,math,os,time
from backend import judge_bank

def percentile(values,p):
    return round(sorted(values)[math.ceil(len(values)*p)-1]) if values else None

def ratio(a,b):
    return round(100*a/b,1) if b else None

def audio(db,cid,data):
    first,total=data.get("first"),data.get("total")
    if any(type(x)!=int for x in (first,total)) or not 0<=first<=total<=300000:
        raise ValueError("Invalid timing")
    if not db.execute("SELECT 1 FROM calls WHERE id=? AND live=1",(cid,)).fetchone():
        raise ValueError("Call ended")
    kind='interrupted' if data.get('interrupted') is True else 'complete'
    judge_bank.event(db,cid,'audio',kind+':'+str(total),first)
    return {'ok':True}

def report(db):
    now=time.time()
    rows=db.execute("""SELECT h.id,h.created,c.live,c.lang,c.case_id,c.state
        FROM chats h JOIN calls c ON c.id=h.id WHERE h.created>=?
        ORDER BY h.created DESC LIMIT 1000""",(now-7*86400,)).fetchall()
    sessions={r[0]:tuple(r)[1:] for r in rows}
    reviewed=correct=0
    verified=withheld=warnings=failed=interruptions=0
    first=[];complete=[];timeline=[]
    success=set();ended=set();durations=[];last={};reasons=Counter()
    langs=defaultdict(Counter);daily=Counter()
    events=db.execute("""SELECT chat,event,detail,created,ms FROM bank_event
        WHERE chat IN (SELECT id FROM chats WHERE created>=? ORDER BY created DESC LIMIT 1000)
        AND event IN ('decision','audio','request failed','guardrail','end','verified','transfer','assessment')
        ORDER BY seq DESC LIMIT 50000""",(now-7*86400,))
    for cid,event,detail,at,ms in events:
        if cid not in sessions:continue
        start,live,lang,case,state=sessions[cid]
        last.setdefault(cid,at)
        if event=='end' and cid not in ended:
            ended.add(cid);durations.append(max(0,at-start))
        elif event=='audio':
            first.append(ms)
            if detail.startswith('complete:'):complete.append(int(detail.split(':')[1]))
            else:interruptions+=1
        elif event=='verified':
            verified+=1;langs[detail]['verified']+=1;success.add(cid)
        elif event=='guardrail' and detail.startswith('verification:'):
            withheld+=1;langs[lang]['withheld']+=1
        elif event=='request failed':
            failed+=int('approve' in detail or 'decline' in detail)
        elif event=='transfer':
            why=detail.partition(' · ')[2].lower()
            label='Repeated clarification' if 'clarif' in why else 'Dispute' if 'dispute' in why or 'debit' in why else 'Requested support' if 'request' in why or 'human' in why else 'Other referral'
            reasons[label]+=1
        elif event=='assessment':
            reviewed+=1
            correct+=int(detail=='match')
        elif event=='decision':
            data=json.loads(detail)
            intent=data.get('intent','')
            if intent=='fraud_warning':warnings+=1
            if intent=='approve':success.add(cid)
            if len(timeline)<20:
                label=intent if intent in {'fd','loan','credit','card','confirm','approval','balance','transactions','approve','decline','session','clarify','denied','fraud_warning','dispute','handoff','kb','end','close','language'} else 'other'
                timeline.append([int(at),data.get('lang',lang),label])
    active=resolved=escalated=0
    for cid,(start,live,lang,case,state) in sessions.items():
        langs[lang]['calls']+=1
        daily[datetime.fromtimestamp(start,timezone.utc).date().isoformat()]+=1
        active+=int(live and last.get(cid,start)>now-900)
        escalated+=int(bool(case))
        resolved+=int(cid in ended and cid in success and not case and state not in ('pending','cancelled','expired'))
    cost=os.getenv('SWARSETU_COST_PER_CALL_INR')
    estimate=float(cost)*len(rows) if cost and cost.replace('.','',1).isdigit() else None
    return dict(reviewed=reviewed,intentAccuracy=ratio(correct,reviewed),calls=len(rows),active=active,ended=len(ended),resolved=resolved,
        autonomousPct=ratio(resolved,len(ended)),escalated=escalated,reasons=dict(reasons),
        verified=verified,withheld=withheld,verifiedPct=ratio(verified,verified+withheld),
        fraud=warnings,failedActions=failed,averageSeconds=round(sum(durations)/len(durations),1) if durations else None,
        audioSamples=len(first),firstMedianMs=percentile(first,.5),firstP95Ms=percentile(first,.95),
        completeP95Ms=percentile(complete,.95),interruptedPct=ratio(interruptions,len(first)),
        rateINR=float(cost) if estimate is not None else None,
        estimatedINR=round(estimate,2) if estimate is not None else None,
        perResolutionINR=round(estimate/resolved,2) if estimate is not None and resolved else None,
        languages=dict(langs),days=dict(daily),timeline=timeline,updated=int(now))
