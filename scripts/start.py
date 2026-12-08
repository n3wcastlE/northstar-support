"""Start the local app; reuse an existing local Ollama or the prepared portable copy."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
from app.config import MODEL, OLLAMA_URL


def get_json(path):
    with urllib.request.urlopen(OLLAMA_URL + path, timeout=3) as r:
        return json.load(r)


def main():
    children = []
    try:
        try:
            get_json('/api/tags')
        except Exception:
            portable = ROOT.parents[1] / 'work' / 'ollama' / 'ollama.exe'
            binary = str(portable) if portable.exists() else shutil.which('ollama')
            if not binary:
                print('Install free Ollama from https://ollama.com/download/windows, then run this launcher again.')
                return 1
            profile = ROOT / '.runtime' / 'profile'
            profile.mkdir(parents=True, exist_ok=True)
            prepared_models = ROOT.parents[1] / 'work' / 'ollama-models'
            env = dict(os.environ, OLLAMA_HOST=OLLAMA_URL, OLLAMA_NO_CLOUD='1', OLLAMA_NUM_PARALLEL='1')
            if portable.exists():
                env['USERPROFILE'] = str(profile)
                env['OLLAMA_MODELS'] = str(prepared_models if prepared_models.exists() else ROOT / '.runtime' / 'models')
            children.append(subprocess.Popen([binary, 'serve'], env=env, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)))
            for _ in range(30):
                try:
                    get_json('/api/tags')
                    break
                except Exception:
                    time.sleep(1)
            else:
                print('Ollama did not start. Check its local logs.')
                return 1
        models = [m['name'] for m in get_json('/api/tags').get('models', [])]
        if MODEL not in models:
            print(f'Downloading the free local model {MODEL}. This is a one-time download.')
            request = urllib.request.Request(OLLAMA_URL + '/api/pull', data=json.dumps({'model':MODEL,'stream':False}).encode(),headers={'Content-Type':'application/json'})
            with urllib.request.urlopen(request,timeout=1800) as response:
                result = json.load(response)
                if 'error' in result:
                    raise RuntimeError(result['error'])
        print('Open http://127.0.0.1:8000 — Ctrl+C stops the workspace.')
        server = subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8000'])
        children.append(server)
        return server.wait()
    except KeyboardInterrupt:
        return 0
    finally:
        for child in reversed(children):
            if child.poll() is None:
                child.terminate()
                child.wait(timeout=10)


if __name__ == '__main__':
    raise SystemExit(main())
