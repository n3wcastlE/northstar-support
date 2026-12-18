"""Conservative post-check for named paddle boards and explicit kg loads."""
import re

WEIGHT = re.compile(r'(?<![\d.,])(\d+(?:[.,]\d+)?)\s*(?:kg|кг)\b', re.I)
BOARD = re.compile(r'\b(Drift|Trail)\s*(\d+)\b', re.I)
LIMIT = re.compile(r'\b(Drift|Trail)\s*(\d+)\b[^.]{0,80}?\bup to\s+(\d+)\s*kg\b', re.I)


def check_capacity(incoming, decision):
    """Route ambiguous numbers and conflicting recommendations to a reviewer."""
    if decision.action != 'draft' or decision.category != 'boards':
        return
    loads = WEIGHT.findall(incoming.subject + '\n' + incoming.body)
    boards = BOARD.findall(decision.reply)
    if not loads or not boards:
        return
    limits = {(name.lower(), number): int(limit) for source in decision.sources
              if source['id'] == 'boards-sizing'
              for name, number, limit in LIMIT.findall(source['content'])}
    load = float(loads[0].replace(',', '.'))
    if len(loads) != 1:
        conflict = 'Multiple weights require a manual check of the total load'
    elif any((name.lower(), number) not in limits for name, number in boards):
        conflict = 'No documented capacity for a named board'
    elif any(load > limits[name.lower(), number] for name, number in boards):
        conflict = 'Customer load exceeds the documented limit for a named board'
    else:
        conflict = ''
    decision.trace.append({'stage': 'capacity-check', 'result': conflict or 'within limit'})
    if conflict:
        decision.action = 'escalate'
        decision.reason = conflict
        decision.reply = 'A support specialist needs to verify the board capacity before making a recommendation.'
        decision.proposed_action = 'manual-review'
