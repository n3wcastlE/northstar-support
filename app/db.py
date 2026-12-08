import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from .config import DATA, ROOT


def now():
    return datetime.now(timezone.utc).isoformat()


class Store:
    def __init__(self, path=None):
        self.path = Path(path or DATA / 'support.db')
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as c:
            c.executescript('''
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS tickets (
                id INTEGER PRIMARY KEY, thread_id TEXT UNIQUE NOT NULL, sender TEXT NOT NULL,
                subject TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'open', category TEXT DEFAULT 'other',
                decision TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY, ticket_id INTEGER REFERENCES tickets(id),
                external_id TEXT UNIQUE NOT NULL, direction TEXT NOT NULL, body TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS events (
                message_id TEXT PRIMARY KEY, payload TEXT NOT NULL, ticket_id INTEGER,
                status TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 1, error TEXT,
                result TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS outbox (
                id INTEGER PRIMARY KEY, ticket_id INTEGER REFERENCES tickets(id),
                event_id TEXT UNIQUE NOT NULL, body TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE VIRTUAL TABLE IF NOT EXISTS knowledge USING fts5(id UNINDEXED, category UNINDEXED, title, content);
            ''')
            if not c.execute('SELECT count(*) FROM knowledge').fetchone()[0]:
                for p in sorted((ROOT / 'knowledge_base').glob('*.json')):
                    for row in json.loads(p.read_text(encoding='utf-8')):
                        c.execute('INSERT INTO knowledge VALUES(?,?,?,?)', (row['id'], row['category'], row['title'], row['content']))

    @contextmanager
    def connect(self):
        c = sqlite3.connect(self.path, timeout=15)
        c.row_factory = sqlite3.Row
        c.execute('PRAGMA foreign_keys=ON')
        try:
            yield c
            c.commit()
        except Exception:
            c.rollback()
            raise
        finally:
            c.close()

    def claim(self, incoming):
        payload = incoming.model_dump_json()
        with self.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            previous = c.execute('SELECT * FROM events WHERE message_id=?', (incoming.message_id,)).fetchone()
            if previous:
                if json.loads(previous['payload']) != json.loads(payload):
                    raise ValueError('This message ID already belongs to different content')
                if previous['status'] != 'failed' or previous['attempts'] >= 3:
                    return False
                c.execute("UPDATE events SET status='processing',attempts=attempts+1,error=NULL,updated_at=? WHERE message_id=?", (now(), incoming.message_id))
            else:
                c.execute('INSERT INTO events(message_id,payload,status,created_at,updated_at) VALUES(?,?,?,?,?)', (incoming.message_id, payload, 'processing', now(), now()))
            return True

    def start_ticket(self, incoming):
        with self.connect() as c:
            c.execute('INSERT INTO tickets(thread_id,sender,subject,created_at,updated_at) VALUES(?,?,?,?,?) ON CONFLICT(thread_id) DO NOTHING', (incoming.thread_id, incoming.sender, incoming.subject, now(), now()))
            ticket = dict(c.execute('SELECT * FROM tickets WHERE thread_id=?', (incoming.thread_id,)).fetchone())
            if ticket['sender'].casefold() != incoming.sender.casefold():
                raise ValueError('Thread belongs to a different customer')
            c.execute('INSERT OR IGNORE INTO messages(ticket_id,external_id,direction,body,created_at) VALUES(?,?,?,?,?)', (ticket['id'], incoming.message_id, 'in', incoming.body, now()))
            c.execute('UPDATE events SET ticket_id=? WHERE message_id=?', (ticket['id'], incoming.message_id))
            return ticket

    def finish(self, incoming, ticket_id, decision):
        result = decision.model_dump_json()
        with self.connect() as c:
            c.execute("UPDATE events SET status='processed',result=?,updated_at=? WHERE message_id=?", (result, now(), incoming.message_id))
            if ticket_id and decision.action != 'skip':
                status = 'needs-human' if decision.action == 'escalate' else 'draft'
                c.execute('UPDATE tickets SET status=?,category=?,decision=?,updated_at=? WHERE id=?', (status, decision.category, result, now(), ticket_id))

    def fail(self, message_id, error):
        with self.connect() as c:
            c.execute("UPDATE events SET status='failed',error=?,updated_at=? WHERE message_id=?", (str(error)[:800], now(), message_id))

    def event(self, message_id):
        with self.connect() as c:
            row = c.execute('SELECT * FROM events WHERE message_id=?', (message_id,)).fetchone()
            return dict(row) if row else None

    def history(self, ticket_id):
        with self.connect() as c:
            return [dict(r) for r in c.execute('SELECT direction,body FROM messages WHERE ticket_id=? ORDER BY id DESC LIMIT 6', (ticket_id,))][::-1]

    def tickets(self):
        with self.connect() as c:
            return [dict(r) for r in c.execute('SELECT * FROM tickets ORDER BY updated_at DESC LIMIT 200')]

    def detail(self, ticket_id):
        with self.connect() as c:
            r = c.execute('SELECT * FROM tickets WHERE id=?', (ticket_id,)).fetchone()
            if not r:
                return None
            result = dict(r)
            result['decision'] = json.loads(result['decision']) if result['decision'] else None
            result['messages'] = [dict(x) for x in c.execute('SELECT * FROM messages WHERE ticket_id=? ORDER BY id', (ticket_id,))]
            result['events'] = [dict(x) for x in c.execute('SELECT * FROM events WHERE ticket_id=? ORDER BY created_at', (ticket_id,))]
            return result

    def knowledge(self):
        with self.connect() as c:
            return [dict(r) for r in c.execute('SELECT * FROM knowledge ORDER BY category,id')]

    def update_knowledge(self, document_id, title, content):
        with self.connect() as c:
            if not c.execute('SELECT id FROM knowledge WHERE id=?', (document_id,)).fetchone():
                raise LookupError('Document not found')
            c.execute('UPDATE knowledge SET title=?,content=? WHERE id=?', (title, content, document_id))

    def approve(self, ticket_id, reply):
        with self.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            ticket = c.execute('SELECT * FROM tickets WHERE id=?', (ticket_id,)).fetchone()
            if not ticket:
                raise LookupError('Ticket not found')
            if ticket['status'] not in ('draft', 'needs-human'):
                raise ValueError('Ticket is not awaiting review')
            event = c.execute("SELECT message_id FROM events WHERE ticket_id=? AND status='processed' ORDER BY updated_at DESC LIMIT 1", (ticket_id,)).fetchone()
            if not event:
                raise ValueError('No completed event to approve')
            c.execute('INSERT INTO outbox(ticket_id,event_id,body,created_at) VALUES(?,?,?,?)', (ticket_id, event[0], reply, now()))
            c.execute('INSERT INTO messages(ticket_id,external_id,direction,body,created_at) VALUES(?,?,?,?,?)', (ticket_id, 'out:' + event[0], 'out', reply, now()))
            c.execute("UPDATE tickets SET status='answered',updated_at=? WHERE id=?", (now(), ticket_id))

    def recent_events(self):
        with self.connect() as c:
            return [dict(r) for r in c.execute('SELECT * FROM events ORDER BY updated_at DESC LIMIT 100')]

    def outbox(self):
        with self.connect() as c:
            return [dict(r) for r in c.execute('SELECT * FROM outbox ORDER BY id DESC LIMIT 100')]
