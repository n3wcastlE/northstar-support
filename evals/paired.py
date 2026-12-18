"""Run a controlled, local drafting comparison. No inbox data is used."""
import hashlib
import json
import random
import tempfile
import time
from pathlib import Path

import httpx

from app.ai import retrieve
from app.config import MODEL, GPU_LAYERS, OLLAMA_URL, ROOT, DATA, MODEL_TIMEOUT
from app.db import Store

CASES = ROOT / 'fixtures' / 'paired.json'
KB = ROOT / 'knowledge_base' / 'store.json'
OUT = DATA / 'paired'
PROMPT = ("You answer customer questions for the fictional Northstar Supply store in English. "
          "Reply in one or two concise sentences, at most 40 words. No greeting or signature. "
          "Use supplied store information when available. Do not invent brand-specific facts. "
          "If uncertain, say what you cannot verify. Never claim to perform an action.")
OPTIONS = dict(temperature=0, seed=42, num_ctx=2048, num_predict=110, num_gpu=GPU_LAYERS)


def complete(client, question, evidence):
    response = client.post('/api/chat', json={
        'model': MODEL, 'stream': False, 'think': False, 'options': OPTIONS,
        'keep_alive': '10m', 'messages': [
            {'role': 'system', 'content': PROMPT},
            {'role': 'user', 'content': json.dumps({'question': question, 'store_information': evidence})}]})
    response.raise_for_status()
    payload = response.json()
    reply = payload['message']['content'].strip()
    if not reply or not payload.get('done'):
        raise ValueError('No complete Ollama response')
    return dict(text=reply, finish=payload.get('done_reason'), tokens=payload.get('eval_count'))


def run():
    cases = json.loads(CASES.read_text(encoding='utf-8'))
    docs = {d['id']: d for d in json.loads(KB.read_text(encoding='utf-8'))}
    assert len(cases) == len(set(q for _, q in cases)) == 50
    OUT.mkdir(exist_ok=True, parents=True)
    file = OUT / 'run.json'
    with tempfile.TemporaryDirectory() as folder, httpx.Client(
            base_url=OLLAMA_URL, timeout=MODEL_TIMEOUT, trust_env=False) as client:
        store = Store(Path(folder) / 'evaluation.db')
        tag = next(m for m in client.get('/api/tags').json()['models'] if m['name'] == MODEL)
        config = dict(model=MODEL, digest=tag['digest'], options=OPTIONS, prompt=PROMPT,
                      ollama=client.get('/api/version').json()['version'],
                      inputs=hashlib.sha256(CASES.read_bytes()+KB.read_bytes()+
                                            (ROOT/'app'/'ai.py').read_bytes()).hexdigest())
        data = json.loads(file.read_text(encoding='utf-8')) if file.exists() else dict(config=config, pairs=[])
        if data['config'] != config:
            raise ValueError('Inputs changed. Move the old run.json before starting a new run.')
        order = list(range(len(cases)))
        random.Random(37).shuffle(order)
        complete(client, 'Are you there?', '')
        for pos, index in enumerate(order):
            if pos < len(data['pairs']):
                continue
            expected, question = cases[index]
            row = dict(id=index+1, question=question, expected=expected)
            for arm in (('plain','rag') if pos % 2 == 0 else ('rag','plain')):
                start = time.perf_counter()
                evidence = ''
                if arm == 'rag':
                    found = retrieve(store, docs[expected]['category'], question)
                    row['retrieved'] = found[0]['id'] if found else None
                    evidence = found[0]['content'] if found else ''
                row[arm] = complete(client, question, evidence)
                row[arm]['seconds'] = round(time.perf_counter()-start, 3)
            data['pairs'].append(row)
            tmp = file.with_suffix('.tmp')
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
            tmp.replace(file)
            print(f"{pos+1}/{len(order)}: {row['id']} saved", flush=True)


if __name__ == '__main__':
    run()
