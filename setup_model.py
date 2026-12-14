"""Prepare the pinned multilingual sentence encoder for local inference."""
import gzip
import os
import hashlib
from pathlib import Path
import urllib.request
from tempfile import NamedTemporaryFile

REVISION='2c4055b12046f11709e9df2c122e59ffbdc2f900'
BASE='https://huggingface.co/Xenova/paraphrase-multilingual-MiniLM-L12-v2/resolve/'+REVISION+'/'
MODEL=Path(__file__).resolve().parent/'model'

def install(remote, checksum):
    target=MODEL/Path(remote).name
    if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest()==checksum:
        return
    digest=hashlib.sha256()
    with NamedTemporaryFile(dir=MODEL,delete=False) as out:
        partial=Path(out.name)
    try:
        with urllib.request.urlopen(BASE+remote,timeout=120) as response, partial.open('wb') as out:
            while chunk:=response.read(1024*1024):
                out.write(chunk)
                digest.update(chunk)
        if digest.hexdigest()!=checksum:
            raise ValueError('Downloaded model asset failed verification: '+remote)
        partial.replace(target)
    finally:
        partial.unlink(missing_ok=True)

if __name__=='__main__':
    MODEL.mkdir(exist_ok=True)
    install('tokenizer.json','b60b6b43406a48bf3638526314f3d232d97058bc93472ff2de930d43686fa441')
    install('onnx/model_quantized.onnx','66fc00f5f29afcaff34092e1bdd20008ca3918265a82fb9695a551e510cc4ebc')
    # Keep the verified tokenizer lossless while leaving headroom in the function bundle.
    if os.getenv('VERCEL') == '1':
        tokenizer = MODEL / 'tokenizer.json'
        tokenizer.with_suffix('.json.gz').write_bytes(gzip.compress(tokenizer.read_bytes(), compresslevel=6))
        tokenizer.unlink()
    print('SwarSetu model ready.')
