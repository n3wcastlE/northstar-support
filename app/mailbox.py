import hashlib
import json
from email import policy
from email.parser import BytesParser
from email.utils import parseaddr
from pathlib import Path
from .schemas import Incoming


def parse_file(path):
    path = Path(path)
    if path.suffix.lower() == '.json':
        return Incoming.model_validate_json(path.read_text(encoding='utf-8'))
    raw = path.read_bytes()
    mail = BytesParser(policy=policy.default).parsebytes(raw)
    message_id = str(mail.get('Message-ID') or hashlib.sha256(raw).hexdigest()).strip()
    references = str(mail.get('References') or mail.get('In-Reply-To') or '').split()
    body = mail.get_body(preferencelist=('plain',)) if mail.is_multipart() else mail
    content = body.get_content() if body and body.get_content_type() == 'text/plain' else '[No plain-text message. Please review attachments or HTML manually.]'
    return Incoming(message_id=message_id, thread_id=references[0] if references else message_id,
        sender=parseaddr(str(mail.get('From', 'unknown@example.com')))[1] or 'unknown@example.com',
        subject=str(mail.get('Subject', '(No subject)'))[:200], body=str(content)[:8000] or '(Empty message)',
        has_attachments=any(p.get_content_disposition() == 'attachment' for p in mail.walk()) or body is None or (body and body.get_content_type() != 'text/plain'),
        automatic=str(mail.get('Auto-Submitted', 'no')).lower() != 'no' or str(mail.get('Precedence', '')).lower() in ('bulk', 'list', 'junk'))
