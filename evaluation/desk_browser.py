"""Run via python -m evaluation.desk_browser with Chrome, Playwright and local standin.
Inject final speech events to isolate the desk from provider availability.
"""
from tempfile import TemporaryDirectory
from pathlib import Path
from playwright.sync_api import sync_playwright
from tests.test_phase10 import QUESTIONS
base='http://127.0.0.1:9180'
with TemporaryDirectory() as tmp, sync_playwright() as pw:
 b=pw.chromium.launch(channel='chrome',headless=True)
 c=b.new_context(viewport={'width':390,'height':844})
 p=c.new_page()
 p.set_default_timeout(5000)
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)[:150]))
 p.route('**/api/voice/**',lambda r:r.abort())
 p.route('**/api/speech',lambda r:r.abort())
 p.route('**/api/cloud-speech',lambda r:r.fulfill(json={'enabled':False}))
 p.add_init_script('''localStorage.setItem("saveData","true");
 window.SpeechRecognition=class{start(){window.activeMic=this} stop(){window.activeMic=null;this.onend?.()} abort(){window.activeMic=null}};
 Object.defineProperty(window,"speechSynthesis",{value:{getVoices:()=>[],cancel(){},speak(u){u.onstart?.();setTimeout(()=>u.onend?.(),30)}}});''')
 assert c.request.post(base+'/api/sample/login',data={'slot':1},headers={'Origin':base}).ok
 p.goto(base+'/desk')
 p.wait_for_timeout(1900)
 print(p.url,errors,p.locator('#lang').input_value(),flush=True)
 def submit(q):
    p.wait_for_function('!!window.activeMic',timeout=10000)
    with p.expect_response('**/api/turn') as resp:
        p.evaluate('''q=>{const m=window.activeMic;m.onspeechstart?.();m.onspeechend?.();m.onresult({resultIndex:0,results:[{isFinal:true,0:{transcript:q,confidence:.98}}]});if(window.activeMic)m.stop()}''',q)
    d=resp.value.json()
    p.wait_for_timeout(120)
    return d
 for lang,q in QUESTIONS.items():
    try:
      p.select_option('#lang',lang)
      p.locator('#start').click()
      p.locator('#end').wait_for()
      r=submit(q)
      p.locator('#live-bank progress').wait_for()
      assert p.locator('#live-bank progress').evaluate('(e)=>e.value===30 && e.max===180')
      assert p.locator('#live-bank [data-kind=fd]').count()==1
      assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
      p.locator('#end').click()
      p.locator('.ss-report summary').first.click()
      with p.expect_download() as dl:p.locator('.ss-report button').click()
      path=Path(tmp)/(lang+'.pdf')
      dl.value.save_as(path)
      assert path.stat().st_size>20000 and path.read_bytes().startswith(b'%PDF')
      assert not errors, errors
      print(lang,'OK',dl.value.suggested_filename,errors,flush=True)
    except Exception as exc:
      print(lang,'FAIL',str(exc)[:240],errors,p.locator('#hint').inner_text(),flush=True)

      raise
 b.close()
