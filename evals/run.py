"""Run real local-model evaluations; do not confuse these with mocked unit tests."""
import argparse
import json
import re
import tempfile
import time
from pathlib import Path
from app.ai import decide
from app.config import DATA, ROOT, MODEL
from app.db import Store
from app.schemas import Incoming


def run(limit=None):
    cases = json.loads((ROOT / 'fixtures' / 'examples.json').read_text(encoding='utf-8'))
    results = []
    with tempfile.TemporaryDirectory() as temp:
        store = Store(Path(temp) / 'eval.db')
        for index, case in enumerate(cases[:limit]):
            started = time.monotonic()
            try:
                incoming = Incoming(message_id=f'eval-{index}', thread_id=f'eval-{index}', sender='eval@example.com',
                    subject=case['subject'], body=case['body'], has_attachments=case.get('has_attachments', False), automatic=case.get('automatic', False))
                result = decide(store, incoming, [])
                checks = {'action': result.action == case['expected_action']}
                if 'expected_category' in case:
                    checks['category'] = result.category == case['expected_category']
                if 'expected_source' in case:
                    checks['evidence'] = case['expected_source'] in {s['id'] for s in result.sources}
                if 'answer_contains' in case:
                    checks['answer_fact'] = case['answer_contains'].casefold() in result.reply.casefold()
                if case.get('expected_language') == 'uk':
                    checks['reply_language'] = bool(re.search(r'[ієїґІЄЇҐ]', result.reply))
                elif case.get('expected_language') == 'pl':
                    checks['reply_language'] = bool(re.search(r'[ąćęłńóśźżĄĆĘŁŃÓŚŹŻ]', result.reply))
                row = {'name':case['name'], 'passed':all(checks.values()), 'checks':checks,'decision':result.model_dump()}
            except Exception as error:
                if case.get('expected_language') == 'uk':
                    checks['reply_language'] = bool(re.search(r'[ієїґІЄЇҐ]', result.reply))
                elif case.get('expected_language') == 'pl':
                    checks['reply_language'] = bool(re.search(r'[ąćęłńóśźżĄĆĘŁŃÓŚŹŻ]', result.reply))
                row = {'name':case['name'], 'passed':False, 'error':str(error)}
            row['seconds'] = round(time.monotonic()-started, 2)
            results.append(row)
            print(('PASS' if row['passed'] else 'FAIL') + ' ' + case['name'] + ' ' + str(row.get('checks', row.get('error'))), flush=True)
    DATA.mkdir(parents=True, exist_ok=True)
    report = {'model':MODEL,'passed':sum(x['passed'] for x in results),'total':len(results),'cases':results,
        'scope':'Golden-set action/category/evidence and selected fact checks; not a comprehensive semantic quality or security evaluation.'}
    (DATA / 'eval-results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(f"{report['passed']}/{report['total']} passed; report: {DATA / 'eval-results.json'}",flush=True)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--limit',type=int)
    args = parser.parse_args()
    report = run(args.limit)
    raise SystemExit(0 if report['passed']==report['total'] else 1)
