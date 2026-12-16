"""Local only: concurrent authenticated WSGI calls, one synthetic customer, queue included."""
from concurrent.futures import ThreadPoolExecutor
import time,json,os,sys
from tests.test_phase10 import PhaseTen
from backend.intelligence import percentile

def run(n):
    case=PhaseTen()
    try:
        case.setUp()
        import app,server
        anchor=app.sqlite_anchor(local_desk=True)
        case.addCleanup(lambda:app._ANCHORS.pop(str(server.DB)).close())
        cookie=case.user.get_cookie("sw_session",domain="127.0.0.1")
        assert cookie
        def post(client,i,path,**kwargs):
            return client.post('/api/'+path,json=kwargs,base_url='http://127.0.0.1:5000',
                headers={'Origin':'http://127.0.0.1:5000'},environ_overrides={'REMOTE_ADDR':f'192.0.{i//250}.{i%250+1}'})
        def job(i):
            client=case.app.test_client()
            client.set_cookie('sw_session',cookie.value,domain="127.0.0.1")
            try:
                call=post(client,i,'start',lang='en').json['call']
                result=post(client,i,'turn',call=call,text='When is my next EMI?')
                good=result.status_code==200 and result.json.get('verification')=='checked' and result.json['intent']=='loan'
                return good,(time.perf_counter()-begin)*1000
            except Exception:
                return False,(time.perf_counter()-begin)*1000
        with ThreadPoolExecutor(max_workers=16) as workers:
            begin=time.perf_counter()
            results=list(workers.map(job,range(n)))
            seconds=time.perf_counter()-begin
        values=[t for ok,t in results if ok]
        return dict(sessions=n,workers=16,errors=n-len(values),errorPct=round((n-len(values))*100/n,2),
                    successesPerSecond=round(len(values)/seconds,2),queuedP95ms=percentile(values,.95))
    finally:case.doCleanups()

if __name__=='__main__':
    for size in (map(int,sys.argv[1:]) if sys.argv[1:] else [100,500,1000]):
        print(json.dumps(run(size)),flush=True)
