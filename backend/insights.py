"""Owner-scoped calculations. No extrapolation from missing transactions."""
import calendar
import json
import re
from collections import Counter, defaultdict
from datetime import date, timedelta, datetime, timezone
from decimal import Decimal
from backend import speak

def analyze(rows, today):
    month=today.replace(day=1)
    previous=(month-timedelta(days=1)).replace(day=1)
    days=min(today.day-1,calendar.monthrange(previous.year,previous.month)[1])
    groups=defaultdict(set)
    seen=Counter()
    totals=Counter()
    categories=Counter()
    for day,desc,direction,amount in rows:
        if direction!='debit' or not amount: continue
        d=date.fromisoformat(day)
        if d>today or d<today-timedelta(days=120):continue
        merchant=' '.join((desc or '').casefold().split())
        value=Decimal(str(amount))
        if value<=0:continue
        if merchant:
            seen[d,merchant,value]+=1
            groups[merchant,value].add((d.year*12+d.month,d.day))
        if d>=month:
            cat=next((label for label,pattern in (
                ('Food',r'food|zomato|swiggy|restaurant'),('Travel',r'uber|ola\b|railway|metro'),
                ('Bills',r'electricity|broadband|water bill|recharge'),('Shopping',r'amazon|flipkart'))
                if re.search(pattern,merchant)),'Other')
            categories[cat]+=value
        if d.day<=days and d.replace(day=1) in (month,previous):
            totals[d.replace(day=1)]+=value
    items=[]
    for (d,_,amount),n in seen.items():
        if n>1:items.append(['Possible duplicate',f'{n} × {speak.rupees(amount)} · {d}'])
    for (_,amount),dates in groups.items():
        if any(all(any(m==a-i and abs(b-day)<=3 for m,day in dates) for i in (1,2)) for a,b in dates):
            items.append(['Possible monthly payment',speak.rupees(amount)])
    if previous in totals and month in totals:
        items.append([f'Recorded debits · days 1–{days}',f'{previous:%b} {speak.rupees(totals[previous])} → {month:%b} {speak.rupees(totals[month])}'])
    return items+[[f'{k} · {month:%b}',speak.rupees(v)] for k,v in categories.items()]

def report(db,owner,today=None):
    today=today or datetime.now(timezone(timedelta(hours=5,minutes=30))).date()
    info={t:json.loads(v) for t,v in db.execute(
        'SELECT d.topic,d.value FROM bank_detail d JOIN bank_pair p ON p.customer=d.customer WHERE p.owner=?',(owner,))}
    items=[]
    for topic,key,title in [('loan','due','Next EMI'),('fd','maturity','FD maturity')]:
        data=info.get(topic,{})
        if data.get(key):
            due=date.fromisoformat(data[key])
            if 0<=(due-today).days<=30:
                items.append([title,str(due)+(' · '+speak.rupees(data['emi']) if topic=='loan' and data.get('emi') else '')])
    accounts=db.execute("SELECT a.id,a.balance FROM bank_account a JOIN bank_pair p ON a.customer=p.customer WHERE p.owner=? AND a.kind<>'Credit'",(owner,)).fetchall()
    for account,balance in accounts:
        suffix=' · •••• '+account[-4:]
        emi=info.get('loan',{}).get('emi')
        if emi and balance is not None and Decimal(str(balance))<Decimal(str(emi)) and any(k=='Next EMI' for k,_ in items):
            items.append(['Balance below next EMI'+suffix,'Check which account funds your EMI.'])
        rows=db.execute('SELECT day,description,direction,amount FROM bank_tx WHERE account=? AND day>=? ORDER BY day DESC LIMIT 1000',(account,str(today-timedelta(days=120)))).fetchall()
        items.extend([k+suffix,v] for k,v in analyze(rows,today))
    return dict(asOf=str(today),items=items)
