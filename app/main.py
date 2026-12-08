import json
import secrets
from pathlib import Path
import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from .ai import ModelUnavailable
from .config import ROOT, DATA, MODEL, OLLAMA_URL
from .db import Store
from .pipeline import LOCK, process
from .schemas import Incoming


def create_app(store=None):
    store = store or Store()
    app = FastAPI(title='Northstar Support', version='0.1.0', description='Local customer support workbench. No email is sent.')
    token = secrets.token_urlsafe(32)

    @app.middleware('http')
    async def local_access(request: Request, call_next):
        from fastapi.responses import JSONResponse
        # DNS rebinding + cross-origin form protection for a loopback-only demo.
        host = request.headers.get('host', '').split(':')[0]
        if host not in ('127.0.0.1', 'localhost', 'testserver'):
            return JSONResponse({'detail': 'Local access only'}, status_code=403)
        if request.method not in ('GET', 'HEAD', 'OPTIONS') and not secrets.compare_digest(request.headers.get('x-workbench-token', ''), token):
            return JSONResponse({'detail': 'Reload the dashboard before submitting'}, status_code=403)
        return await call_next(request)

    @app.get('/api/session')
    def session():
        return {'token': token}

    @app.get('/api/health')
    def health():
        ready, models = False, []
        try:
            with httpx.Client(timeout=3, trust_env=False) as client:
                response = client.get(OLLAMA_URL + '/api/tags')
                response.raise_for_status()
                models = [m['name'] for m in response.json().get('models', [])]
                ready = MODEL in models
        except (httpx.HTTPError, ValueError, KeyError):
            pass
        return {'status': 'ok', 'model': MODEL, 'model_ready': ready, 'available_models': models, 'delivery': 'local-outbox-only'}

    @app.get('/api/tickets')
    def tickets():
        return store.tickets()

    @app.get('/api/tickets/{ticket_id}')
    def detail(ticket_id: int):
        result = store.detail(ticket_id)
        if result is None:
            raise HTTPException(404, 'Ticket not found')
        return result

    @app.post('/api/messages')
    def incoming(message: Incoming):
        try:
            return process(store, message)
        except ModelUnavailable as error:
            raise HTTPException(503, str(error)) from error
        except ValueError as error:
            raise HTTPException(409, str(error)) from error

    class Approval(BaseModel):
        reply: str = Field(min_length=1, max_length=4000)

    @app.post('/api/tickets/{ticket_id}/approve')
    def approve(ticket_id: int, approval: Approval):
        if not approval.reply.strip():
            raise HTTPException(422, 'Reply cannot be blank')
        try:
            with LOCK:
                store.approve(ticket_id, approval.reply.strip())
        except LookupError as error:
            raise HTTPException(404, str(error)) from error
        except ValueError as error:
            raise HTTPException(409, str(error)) from error
        return {'status': 'saved-to-local-outbox', 'external_email_sent': False}

    @app.get('/api/knowledge')
    def knowledge():
        return store.knowledge()

    @app.get('/api/events')
    def events():
        return store.recent_events()

    class KnowledgeEdit(BaseModel):
        title: str = Field(min_length=1, max_length=160)
        content: str = Field(min_length=1, max_length=1200)

    @app.post('/api/knowledge/{document_id}')
    def edit_knowledge(document_id: str, edit: KnowledgeEdit):
        if not edit.title.strip() or not edit.content.strip():
            raise HTTPException(422, 'Document cannot be blank')
        try:
            with LOCK:
                store.update_knowledge(document_id, edit.title.strip(), edit.content.strip())
        except LookupError as error:
            raise HTTPException(404, str(error)) from error
        return {'status': 'updated'}

    @app.get('/api/outbox')
    def outbox():
        return store.outbox()

    @app.get('/api/examples')
    def examples():
        return json.loads((ROOT / 'fixtures' / 'examples.json').read_text(encoding='utf-8'))

    @app.get('/api/evaluations')
    def evaluations():
        path = DATA / 'eval-results.json'
        return json.loads(path.read_text(encoding='utf-8')) if path.exists() else {'total': 0, 'passed': 0, 'cases': [], 'model': MODEL}

    @app.get('/')
    def dashboard():
        return FileResponse(ROOT / 'dashboard' / 'index.html')

    app.mount('/static', StaticFiles(directory=ROOT / 'dashboard'), name='static')
    return app


app = create_app()
