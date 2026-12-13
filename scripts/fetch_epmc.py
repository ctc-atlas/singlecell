#!/usr/bin/env python3
"""Fetch every Europe PMC core page; preserve abstracts and coverage evidence."""
import argparse
import datetime
import json
import pathlib
import time
import urllib.parse
import urllib.request


def fetch(query, output):
    cursor = '*'
    records = {}
    pages = []
    total = None
    while True:
        params = urllib.parse.urlencode(dict(query=query, format='json', resultType='core', pageSize=1000, cursorMark=cursor))
        for attempt in range(3):
            try:
                with urllib.request.urlopen('https://www.ebi.ac.uk/europepmc/webservices/rest/search?' + params, timeout=45) as response:
                    data = json.load(response)
                break
            except Exception:
                if attempt == 2:
                    raise
                time.sleep(2 ** attempt)
        count = int(data['hitCount'])
        if total is not None and total != count:
            raise RuntimeError('Index changed during pagination; rerun rather than claim coverage')
        total = count
        batch = data['resultList']['result']
        pages.append(dict(cursor=cursor, count=len(batch)))
        for record in batch:
            records[(record['source'], record['id'])] = record
        snapshot = dict(query=query, retrievedAt=datetime.datetime.now(datetime.timezone.utc).isoformat(), hitCount=total, actual=len(records), complete=False, pages=pages, records=list(records.values()))
        output.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + '\n')
        if len(records) == total:
            snapshot['complete'] = True
            output.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + '\n')
            return snapshot
        next_cursor = data.get('nextCursorMark')
        if not batch or not next_cursor or any(page['cursor'] == next_cursor for page in pages):
            raise RuntimeError(f'Incomplete coverage: {len(records)}/{total}; checkpoint retained')
        cursor = next_cursor


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--query', required=True)
    parser.add_argument('--output', type=pathlib.Path, required=True)
    args = parser.parse_args()
    result = fetch(args.query, args.output)
    print(f"Europe PMC: {result['actual']}/{result['hitCount']}; complete={result['complete']}")
