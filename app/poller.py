"""Poll a local inbox; JSON and EML files are never sent to an external mailbox."""
import argparse
import logging
import time
from .config import DATA
from .db import Store
from .mailbox import parse_file
from .pipeline import process


def scan(store):
    inbox = DATA / 'inbox'
    inbox.mkdir(parents=True, exist_ok=True)
    for path in sorted(inbox.iterdir()):
        if path.suffix.lower() not in ('.json', '.eml'):
            continue
        try:
            result = process(store, parse_file(path))
            if not result.get('duplicate'):
                logging.info('%s: ticket %s', path.name, result['ticket_id'])
        except Exception as error:
            logging.error('%s: %s', path.name, error)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--once', action='store_true')
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    store = Store()
    while True:
        scan(store)
        if args.once:
            break
        time.sleep(30)
