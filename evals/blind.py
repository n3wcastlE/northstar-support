"""Make blind, offline review packets and score completed JSON files locally."""
import argparse
import json
import random
import secrets
from collections import Counter
from pathlib import Path
from statistics import median

from .paired import KB, CASES, OUT, ROOT

RATINGS = {'supported', 'unsupported', 'incomplete'}
PICKS = {'A', 'B', 'neither', 'tie'}


def read(path):
    return path.read_text(encoding='utf-8')


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


def assignments(rows, reviewers, rng):
    if reviewers not in (5, 10) or len(rows) != 50:
        raise ValueError('Use 5 or 10 reviewers and 50 complete pairs.')
    result = []
    for repeat in range(reviewers // 5):
        shuffled = rng.sample(rows, len(rows))
        for i in range(0, 50, 10):
            sides = rng.sample(['A']*5+['B']*5, 10)
            result.append(list(zip(shuffled[i:i+10], sides)))
    return result


def make(folder, reviewers):
    run = json.loads(read(OUT/'run.json'))
    rows = run['pairs']
    expected = json.loads(read(CASES))
    if sorted(r['id'] for r in rows) != list(range(1,51)) or any(
            [r['expected'], r['question']] != expected[r['id']-1] for r in rows):
        raise ValueError('Run the full benchmark on the current question set first.')
    template = read(ROOT/'evals'/'review.html')
    sources = {d['id']:d['content'] for d in json.loads(read(KB))}
    packets = assignments(rows, reviewers, random.SystemRandom())
    folder.mkdir(parents=True, exist_ok=False)
    (folder/'send').mkdir()
    (folder/'ratings').mkdir()
    keys = {}
    for number, group in enumerate(packets, 1):
        code = secrets.token_hex(8)
        items, keys[code] = [], []
        for row, side in group:
            item = dict(question=row['question'], reference=sources[row['expected']])
            item[side] = row['rag']['text']
            item['B' if side=='A' else 'A'] = row['plain']['text']
            # Keep JSON key order constant to avoid leaking the condition.
            items.append(item)
            keys[code].append(dict(id=row['id'], rag=side))
        payload = json.dumps(dict(code=code, items=items), sort_keys=True, ensure_ascii=True).replace('<',r'\u003c')
        (folder/'send'/f'review-{number:02d}.html').write_text(
            template.replace('__PACKET__', payload), encoding='utf-8')
    save(folder/'private-key.json', keys)
    print(f'{len(keys)} offline forms in {folder/"send"}. Keep the key and run private.')


def tally(keys, submissions):
    choices = Counter()
    quality = {'rag':Counter(), 'plain':Counter()}
    codes, cases = set(), set()
    for result in submissions:
        code = result['code']
        if code not in keys or code in codes:
            raise ValueError('Unknown or duplicate packet')
        if len(result['ratings']) != len(keys[code]):
            raise ValueError('Incomplete packet')
        codes.add(code)
        for key, rating in zip(keys[code],result['ratings'],strict=True):
            if rating['pick'] not in PICKS or any(rating[s] not in RATINGS for s in 'AB'):
                raise ValueError('Invalid rating')
            cases.add(key['id'])
            arms = {s:'rag' if s==key['rag'] else 'plain' for s in 'AB'}
            for s, arm in arms.items():
                quality[arm][rating[s]] += 1
            choices[arms.get(rating['pick'], rating['pick'])] += 1
    return dict(packets=len(codes), planned=len(keys), unique_questions=len(cases),
                pair_ratings=sum(choices.values()), preferences=dict(choices), ratings=quality)


def score(folder):
    keys = json.loads(read(folder/'private-key.json'))
    votes = [json.loads(read(f)) for f in (folder/'ratings').glob('*.json')]
    result = tally(keys, votes)
    save(folder/'summary.json', result)
    print(json.dumps(result, indent=2))
    if result['packets'] != len(keys):
        print('Collection is incomplete. Do not present these as final results.')


def metrics(rows):
    return dict(pairs=len(rows), reference_hits=sum(r['retrieved']==r['expected'] for r in rows),
                median_seconds={arm:round(median(r[arm]['seconds'] for r in rows),3)
                                for arm in ('plain','rag')},
                truncated={arm:sum(r[arm]['finish']=='length' for r in rows) for arm in ('plain','rag')})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['make','score','metrics'])
    parser.add_argument('--reviewers', type=int, default=5, choices=[5,10])
    parser.add_argument('--folder', type=Path, default=OUT/'study')
    args = parser.parse_args()
    if args.action=='make':
        make(args.folder, args.reviewers)
    elif args.action=='score':
        score(args.folder)
    else:
        print(json.dumps(metrics(json.loads(read(OUT/'run.json'))['pairs']), indent=2))
