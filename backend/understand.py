"""Local multilingual sentence retrieval with an abstention threshold."""
import gzip
import json
import os
import re
from backend import regional_routing
from functools import lru_cache
from pathlib import Path
import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

ROOT = Path(__file__).resolve().parents[1]
CARDS = json.loads((ROOT/'data/au_knowledge.json').read_text(encoding='utf-8-sig'))
ACTION_EXAMPLES = {
    'unsupported': ['What are the fees for a credit card?', 'How much money is in my account?', 'What is the weather like?', 'I lost my phone', 'Please transfer money', 'I lost my passport', 'How do I get a home loan?', 'What is my credit card bill?']
}

# Romanized Hindi has no fixed spelling. Normalize common banking concepts
# before embedding both the caller turn and the retrieval examples.
HINGLISH = {
    'batua':'wallet', 'batuwa':'wallet', 'chori':'stolen', 'gum':'lost',
    'rok':'block', 'ruko':'block', 'naya':'new', 'khata':'account',
    'byaaj':'interest', 'byaj':'interest', 'kaagaz':'documents',
}
def normalize(text):
    return re.sub(r'[a-z]+',lambda m:HINGLISH.get(m[0],m[0]),text.casefold())

class Retriever:
    def __init__(self):
        directory=Path(os.environ.get('SWARSETU_MODEL_DIR',ROOT/'model'))
        tokenizer = directory / 'tokenizer.json'
        if tokenizer.exists():
            self.tokenizer = Tokenizer.from_file(str(tokenizer))
        else:
            with gzip.open(directory / 'tokenizer.json.gz', 'rb') as stream:
                self.tokenizer = Tokenizer.from_buffer(stream.read())
        self.tokenizer.enable_truncation(max_length=128)
        self.tokenizer.enable_padding(pad_id=1,pad_token='<pad>')
        options=ort.SessionOptions()
        options.intra_op_num_threads=2
        self.model=ort.InferenceSession(str(directory/'model_quantized.onnx'),options,providers=['CPUExecutionProvider'])
        examples={**{k:v['examples'] for k,v in CARDS.items()},**ACTION_EXAMPLES}
        self.labels=[label for label,phrases in examples.items() for _ in phrases]
        phrases=[p for group in examples.values() for p in group]
        self.vectors=np.concatenate([self.encode(phrases[i:i+8]) for i in range(0,len(phrases),8)])

    def encode(self,texts):
        batch=self.tokenizer.encode_batch([normalize(t) for t in texts])
        ids=np.asarray([x.ids for x in batch],dtype=np.int64)
        mask=np.asarray([x.attention_mask for x in batch],dtype=np.int64)
        inputs={'input_ids':ids,'attention_mask':mask,'token_type_ids':np.zeros_like(ids)}
        hidden=self.model.run(None,{i.name:inputs[i.name] for i in self.model.get_inputs()})[0]
        pooled=(hidden*mask[:,:,None]).sum(axis=1)/mask.sum(axis=1,keepdims=True)
        return pooled/np.maximum(np.linalg.norm(pooled,axis=1,keepdims=True),1e-9)

    def match(self,text,lang="en"):
        # Preserve the requested detail when the utterance mentions several topics.
        if re.search(r'card|account|कार्ड|खात',text) and re.search(r'\b(?:cost|fees?|charges?)\b|शुल्क|फीस',text):
            return 'fees'
        if re.search(r'\bfd\b|fixed deposit|एफडी|फिक्स्ड डिपॉजिट',text) and re.search(r'proof|paper|document|काग|दस्तावेज|kagaz',text):
            return 'fd'
        if re.search(r'\bpin\b|पिन',text) and re.search(r'atm|debit|एटीएम|डेबिट',text) and re.search(r'forget|forgot|reset|bhool|bhul|change|बदल|भूल',text):
            return 'pin'
        scores=self.vectors@self.encode([text])[0]
        ranked={}
        for label,score in zip(self.labels,scores):
            ranked[label]=max(ranked.get(label,-1),float(score))
        best,second=sorted(ranked,key=ranked.get,reverse=True)[:2]
        if ranked[best]<0.52 or ranked[best]-ranked[second]<0.035:
            return 'unsupported'
        if best in ('fd', 'rates'):
            # An embedding match alone can mistake a garbled transcript for a rate enquiry.
            topic = 'deposit' if best == 'fd' else 'interest'
            terms = regional_routing.TERMS[lang].get(topic, []) + regional_routing.TERMS['en'][topic]
            extras = ('fd', 'एफडी', 'सावधि') if best == 'fd' else ('rate', 'return', 'ब्याज', 'दर', 'byaj')
            normalized = regional_routing.normalize(text)
            if not any(regional_routing.normalize(term) in normalized for term in [*terms, *extras]):
                return 'unsupported'
        if best == 'pin':
            cues = regional_routing.TERMS[lang].get('pin', []) + ['pin', 'passcode', 'four digits']
            normalized = regional_routing.normalize(text)
            if not any(regional_routing.normalize(cue) in normalized for cue in cues):
                return 'unsupported'
        return best

@lru_cache(maxsize=1)
def retriever():
    return Retriever()

def answer(label,lang):
    card=CARDS[label]
    return dict(text=card[lang],source=card['title'],url=card['url'],intent=label)
