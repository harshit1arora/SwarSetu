import requests,pathlib,concurrent.futures
def get(code):
 repo='facebook/mms-tts-'+code
 revision={'asm':'c9472cc5e1ea965e4b57c147426ed826197d3ae2','ory':'581f221219b728fab4d53efb24e18134bd1a9e28','pan':'45d7962e8daba724f9ff251ee3198bdb47a5f498'}[code]
 root=(pathlib.Path(__file__).resolve().parents[1]/'model'/'voices')/code
 root.mkdir(parents=True,exist_ok=True)
 for name in ['config.json','tokenizer_config.json','special_tokens_map.json','vocab.json','model.safetensors','README.md']:
  with requests.get(f'https://huggingface.co/{repo}/resolve/{revision}/{name}',stream=True,timeout=120) as res:
   res.raise_for_status()
   with (root/name).open('wb') as out:
    for part in res.iter_content(1024*512):out.write(part)
 print(code,revision,flush=True)
with concurrent.futures.ThreadPoolExecutor(3) as pool:list(pool.map(get,['asm','ory','pan']))
