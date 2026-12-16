"""Operational state only. Never cache account records or authentication."""
import hashlib,json,logging,os,threading,time
from functools import lru_cache
import requests
from backend import intelligence

log=logging.getLogger("swarsetu.ops")
lock=threading.Lock()
providers={}

@lru_cache(maxsize=1)
def cache(url):
    from redis import Redis
    if not url.startswith(('rediss://','redis://127.0.0.1:','redis://localhost:')):
        raise ValueError("Use TLS for remote Redis")
    return Redis.from_url(url,socket_timeout=.35,socket_connect_timeout=.35,retry_on_timeout=False)

def dashboard(db,refresh=False):
    from server import DB
    scope=os.getenv('DATABASE_URL') or str(DB)
    key='swar:ops:v1:'+hashlib.sha256(scope.encode()).hexdigest()[:20]
    client=None
    if os.getenv('SWARSETU_REDIS_URL'):
        try:
            client=cache(os.environ['SWARSETU_REDIS_URL'])
            value=None if refresh else client.get(key)
            if value:return json.loads(value)
        except Exception:
            client=None
            log.warning('{"event":"metrics_cache_unavailable"}')
    result=intelligence.report(db)
    with lock:
        result['providers']={name:dict(failures=s['failed'],success=s['ok'],
            paused=s['until']>time.monotonic()) for name,s in providers.items()}
    if client is not None:
        try:client.setex(key,10,json.dumps(result))
        except Exception:log.warning('{"event":"metrics_cache_write_failed"}')
    return result

def protect(name,request):
    with lock:
        state=providers.setdefault(name,dict(streak=0,until=0,failed=0,ok=0))
        if state['until']>time.monotonic():raise requests.ConnectionError("Speech temporarily paused")
        if state['until']:state['until']=time.monotonic()+20
    error=True
    try:
        response=request()
        status=getattr(response,'status_code',200)
        error=isinstance(status,int) and (status>=500 or status==429)
        return response
    finally:
        with lock:
            state['failed' if error else 'ok']+=1
            state['streak']=state['streak']+1 if error else 0
            state['until']=time.monotonic()+20 if state['streak']>=3 else 0
        if error:log.warning(json.dumps(dict(event='speech_failure',provider=name)))

def worker():
    """Scheduled roll-up job. Run separately from HTTP processes."""
    import server
    from backend import storage
    from contextlib import closing
    server.init()
    while True:
        try:
            with closing(storage.connect(server.DB)) as db:
                snapshot=dashboard(db,True)
                log.info(json.dumps(dict(event='rollup',calls=snapshot['calls'])))
        except storage.DATABASE_ERRORS:
            log.warning('{"event":"rollup_failed"}')
        time.sleep(8)

if __name__=='__main__':worker()
