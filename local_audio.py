"""Generate local speech for supported Indian languages without an OS voice pack."""
import ctypes as C
import io
import os
import threading
import wave
from pathlib import Path
import espeakng_loader

CODES = frozenset('en hi gu mr ta te kn ml bn pa as or'.split())
_lock = threading.Lock()
_engine = None
_chunks = []

@C.CFUNCTYPE(C.c_int, C.POINTER(C.c_short), C.c_int, C.c_void_p)
def _collect(samples, count, events):
    if samples and count:
        _chunks.append(C.string_at(samples, count * C.sizeof(C.c_short)))
    return 0

def _initialize():
    dll = C.CDLL(espeakng_loader.get_library_path())
    dll.espeak_Initialize.argtypes = [C.c_int, C.c_int, C.c_char_p, C.c_int]
    dll.espeak_SetSynthCallback.argtypes = [type(_collect)]
    dll.espeak_SetVoiceByName.argtypes = [C.c_char_p]
    dll.espeak_Synth.argtypes = [C.c_char_p,C.c_size_t,C.c_uint,C.c_int,C.c_uint,C.c_uint,C.c_void_p,C.c_void_p]
    samplerate = dll.espeak_Initialize(2, 0, os.fsencode(Path(espeakng_loader.get_data_path()).parent), 0)
    if samplerate <= 0:
        raise RuntimeError('Local speech engine could not initialize.')
    dll.espeak_SetSynthCallback(_collect)
    return dll, samplerate

def render(text, language, rate=0.91):
    global _engine
    code = language.lower().split('-')[0]
    if code not in CODES or not isinstance(text,str) or not 0 < len(text.strip()) <= 1600:
        raise ValueError('Unsupported speech request.')
    with _lock:
        if _engine is None:
            _engine = _initialize()
        dll, hz = _engine
        if dll.espeak_SetVoiceByName((code+'+f3').encode()) != 0:
            raise ValueError('Local voice is unavailable for '+code)
        dll.espeak_SetParameter(1, round(165*rate), 0)
        _chunks.clear()
        encoded = text.encode('utf-8') + b'\0'
        if dll.espeak_Synth(encoded,len(encoded),0,1,0,1,None,None) != 0 or not _chunks:
            raise RuntimeError('Local speech synthesis failed.')
        stream = io.BytesIO()
        with wave.open(stream,'wb') as wav:
            wav.setparams((1,2,hz,0,'NONE','not compressed'))
            wav.writeframes(b''.join(_chunks))
        return stream.getvalue()
