"""Assemble neural recordings of sandbox prompts, including variable receipts."""
import hashlib
from backend.choice_voice import choice_digits
import io
import json
import re
import wave
import numpy as np
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]/'voices'
CATALOG=json.loads((ROOT/'catalog.json').read_text(encoding='utf8'))
SLOTS=re.compile(r'(\{(?:digits|receipt|case)\})')
PUNCT=' .।!?।,:;'
def clip(code,text):
    name=hashlib.sha256(text.encode()).hexdigest()[:24]+'.wav'
    return ROOT/('hi' if code=='mix' else code)/name

def segments(code,text):
    for template in CATALOG[code]:
        parts=SLOTS.split(template)
        pattern=''.join({'{digits}':r'([0-9 ]{4,8})','{receipt}':r'([0-9A-F ]{8,16})','{case}':r'CASE-([0-9A-F]{6})'}.get(p,re.escape(p)) for p in parts)
        match=re.fullmatch(pattern,text)
        if not match:continue
        values=iter(match.groups());result=[]
        for part in parts:
            if SLOTS.fullmatch(part):result.extend('#'+ch for ch in next(values).replace(' ',''))
            elif part.strip(PUNCT):result.append(part.strip())
        return result
    return []

def render_recording(code,text,rate):
    numbers=choice_digits(code,text)
    pieces=segments(code,text) if not numbers else ['@choice']
    for number in numbers:
        pieces.extend('#'+digit for digit in number)
        pieces.append('@pause')
    if not pieces:return None
    pcm=bytearray()
    for part in pieces:
        if part=='@pause':
            pcm.extend(bytes(9600))
            continue
        path=ROOT/code/'account-choice.wav' if part=='@choice' else clip(code,part)
        with wave.open(str(path),'rb') as src:
            pcm.extend(src.readframes(src.getnframes()))
        pcm.extend(b'\x00\x00'*1200)
    if rate in (0.78,0.91,1.25):
        pcm=tempo_adjust(pcm,rate)
    stream=io.BytesIO()
    with wave.open(stream,'wb') as out:
        out.setparams((1,2,16000,0,'NONE','not compressed'))
        out.writeframes(pcm)
    return stream.getvalue()

def slow_replay(pcm):
    return tempo_adjust(pcm,0.88)

def tempo_adjust(pcm,speed):
    """Overlap matching waveform segments to adjust speech tempo without lowering its pitch."""
    data=np.frombuffer(pcm,dtype='<i2').astype(np.float32)
    hop,overlap,search=480,240,120
    if len(data)<2*(hop+overlap):
        return pcm
    out=np.zeros(int(len(data)/speed)+2*hop+overlap,np.float32)
    out[:hop+overlap]=data[:hop+overlap]
    fade=np.linspace(0,1,overlap,dtype=np.float32)
    dest=hop
    while int(dest*speed)+hop+overlap+search<len(data):
        left=max(0,int(dest*speed)-search)
        window=data[left:int(dest*speed)+search+overlap]
        reference=out[dest:dest+overlap]
        corr=np.correlate(window,reference,'valid')
        power=np.convolve(window*window,np.ones(overlap,dtype=np.float32),'valid')
        offset=left+int(np.argmax(corr/np.sqrt(power+1)))
        chunk=data[offset:offset+hop+overlap]
        out[dest:dest+overlap]=reference*(1-fade)+chunk[:overlap]*fade
        out[dest+overlap:dest+hop+overlap]=chunk[overlap:]
        dest+=hop
    tail=data[min(len(data),int(dest*speed)):]
    return np.concatenate((out[:dest],tail)).clip(-32768,32767).astype('<i2').tobytes()
