import sys,asyncio,re,os
from pathlib import Path
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
from backend.neural_voice import CATALOG,clip,SLOTS,PUNCT
import numpy as np
from scipy.io.wavfile import write
voices=dict(en='NeerjaNeural',hi='SwaraNeural',gu='DhwaniNeural',mr='AarohiNeural',ta='PallaviNeural',te='ShrutiNeural',kn='SapnaNeural',ml='SobhanaNeural',bn='TanishaaNeural')
langs={'pa':'pan','as':'asm','or':'ory'}
spelling={
'pa':'ਸਿਫ਼ਰ ਇੱਕ ਦੋ ਤਿੰਨ ਚਾਰ ਪੰਜ ਛੇ ਸੱਤ ਅੱਠ ਨੌਂ ਏ ਬੀ ਸੀ ਡੀ ਈ ਐੱਫ',
'as':'শূন্য এক দুই তিনি চাৰি পাঁচ ছয় সাত আঠ ন এ বি চি ডি ই এফ',
'or':'ଶୂନ ଏକ ଦୁଇ ତିନି ଚାରି ପାଞ୍ଚ ଛଅ ସାତ ଆଠ ନଅ ଏ ବି ସି ଡି ଇ ଏଫ'}
def spoken(code,text):
    chars='0123456789ABCDEF'
    if text.startswith('#'):
        if code=='pa' and text[1].isalpha():return 'ਅੱਖਰ '+spelling[code].split()[chars.index(text[1])]
        return spelling[code].split()[chars.index(text[1])] if code in langs else text[1]
    if code in langs:
        brand={'pa':'ਏ ਯੂ','as':'এ ইউ','or':'ଏ ୟୁ'}[code]
        text=text.replace('AU',brand)
        def number(m):return ' '.join(spelling[code].split()[int(c)] for c in m[0])
        import unicodedata
        text=re.sub(r'\d+',number,text)
    return text
def jobs():
    seen=set()
    for language,phrases in CATALOG.items():
        code='hi' if language=='mix' else language
        pieces={p.strip() for line in phrases for p in SLOTS.split(line) if p.strip(PUNCT) and not SLOTS.fullmatch(p)}
        pieces.update('#'+c for c in '0123456789ABCDEF')
        for part in sorted(pieces):
            path=clip(code,part)
            if path in seen or path.exists():continue
            seen.add(path);path.parent.mkdir(exist_ok=True);yield code,part,path
def store(path,audio,token):
    audio=np.asarray(audio,dtype=np.float32)
    active=np.flatnonzero(np.abs(audio)>max(0.001,float(np.abs(audio).max())*.01))
    if not len(active):raise ValueError('silent recording')
    audio=audio[max(0,active[0]-320):min(len(audio),active[-1]+(640 if token else 2400))]
    write(str(path.with_suffix('.tmp')),16000,np.int16(np.clip(audio,-1,1)*32760));path.with_suffix('.tmp').replace(path)
async def edge():
    import edge_tts,miniaudio
    sem=asyncio.Semaphore(8)
    async def make(code,text,path):
        async with sem:
            for retry in range(4):
                try:
                    speaker=f'{code}-IN-'+voices[code]
                    chunks=[e['data'] async for e in edge_tts.Communicate(spoken(code,text),speaker,rate='-3%').stream() if e['type']=='audio']
                    pcm=miniaudio.decode(b''.join(chunks),output_format=miniaudio.SampleFormat.SIGNED16,nchannels=1,sample_rate=16000)
                    store(path,np.asarray(pcm.samples)/32768,text.startswith('#'));return
                except Exception as err:
                    if retry==3:print(code,text[:15].encode('unicode_escape'),type(err).__name__,flush=True);return
                    await asyncio.sleep(retry+1)
    await asyncio.gather(*(make(*job) for job in jobs() if job[0] in voices))
def mms():
    import torch
    from transformers import AutoTokenizer,VitsModel
    torch.set_num_threads(3)
    for code in ('as','or','pa'):
        model=langs[code]
        if not any(c==code for c,_,_ in jobs()):continue
        directory=root/'model/voices'/model
        if not (directory/'model.safetensors').is_file():raise FileNotFoundError(directory)
        net=VitsModel.from_pretrained(directory,local_files_only=True).eval()
        tokenizer=AutoTokenizer.from_pretrained(directory,local_files_only=True)
        for lang,text,path in jobs():
            if lang!=code:continue
            sentences=re.split(r'(?<=[।.!?])\s+',spoken(code,text));audio=[]
            for sentence in sentences:
                inputs=tokenizer(sentence,return_tensors='pt')
                if inputs.input_ids.shape[1]<2:continue
                with torch.inference_mode():audio.append(net(**inputs).waveform[0].numpy())
                audio.append(np.zeros(2400))
            store(path,np.concatenate(audio),text.startswith('#'))
        print('completed',code,flush=True)
if sys.argv[1]=='edge':asyncio.run(edge())
else:mms()
