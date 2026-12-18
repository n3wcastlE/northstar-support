import threading
from .ai import decide
from .capacity import check_capacity
from .schemas import Decision

LOCK = threading.RLock()


def process(store, incoming, model=None):
    with LOCK:
        if not store.claim(incoming):
            previous = store.event(incoming.message_id)
            return {'duplicate': True, 'status': previous['status'], 'ticket_id': previous['ticket_id']}
        try:
            if incoming.automatic or incoming.sender.casefold() == 'support@northstar.example':
                decision = Decision(action='skip', reason='Automatic or self-generated message')
                store.finish(incoming, None, decision)
                return {'duplicate': False, 'ticket_id': None, 'decision': decision.model_dump()}
            ticket = store.start_ticket(incoming)
            if ticket['status'] == 'needs-human':
                decision = Decision(action='skip', reason='Thread is owned by a human')
            else:
                decision = decide(store, incoming, store.history(ticket['id']), model)
                check_capacity(incoming, decision)
            store.finish(incoming, ticket['id'], decision)
            return {'duplicate': False, 'ticket_id': ticket['id'], 'decision': decision.model_dump()}
        except Exception as error:
            store.fail(incoming.message_id, error)
            raise
