import os
from urllib.parse import urlparse
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / '.env')
DATA = Path(os.getenv('SUPPORT_DATA', str(ROOT / 'data'))).resolve()
MODEL = os.getenv('SUPPORT_MODEL', 'qwen3:1.7b')
OLLAMA_URL = os.getenv('OLLAMA_URL', 'http://127.0.0.1:11434').rstrip('/')
if urlparse(OLLAMA_URL).hostname not in ('127.0.0.1', 'localhost', '::1'):
    raise ValueError('OLLAMA_URL must point to a local Ollama server')
MODEL_TIMEOUT = float(os.getenv('MODEL_TIMEOUT', '120'))
GPU_LAYERS = int(os.getenv('SUPPORT_GPU_LAYERS', '0'))
