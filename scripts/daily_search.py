"""Run Europe PMC discovery and prioritize records for manual source review."""
import argparse
import datetime as dt
import json
from pathlib import Path
import re
import tempfile

from fetch_epmc import fetch

ROOT = Path(__file__).resolve().parents[1]
TERMS = ('single cell', 'single nucleus', 'spatial transcriptomics', 'spatial omics',
         'virtual cell', 'digital cell', 'Perturb-seq', 'perturbation prediction',
         'single-cell foundation model', 'spatial foundation model', 'single-cell multiomics')
PRIORITY = re.compile(r'foundation model|virtual.cell|digital.cell|perturb|cellgemma|benchmark', re.I)


def window(today):
    dates = [dt.date.fromisoformat(p.stem) for p in (ROOT / 'reports').glob('????-??-??.md')]
    latest = max(day for day in dates if day < today)
    start = latest - dt.timedelta(days=2)
    if today.weekday() == 0:
        start = min(start, today - dt.timedelta(days=30))
    return start


def queue(records):
    items = json.loads((ROOT / 'data/briefs.json').read_text())['items']
    known = {re.sub(r'^(doi:|https?://(dx\.)?doi.org/)', '', value.strip().lower())
             for item in items for value in (item['id'], item['link'])}
    rows = []
    for record in records:
        doi = (record.get('doi') or '').strip().lower()
        title = record.get('title') or ''
        rows.append(dict(source=record['source'], id=record['id'], doi=doi, title=title,
                         checkVersion=bool(doi and doi in known),
                         missing=[k for k in ('title', 'firstPublicationDate', 'abstractText')
                                  if not record.get(k)],
                         priority=1 if PRIORITY.search(title) else 2))
    return sorted(rows, key=lambda row: (row['priority'], bool(row['missing'])))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--start', type=dt.date.fromisoformat)
    parser.add_argument('--end', type=dt.date.fromisoformat,
                        default=dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date())
    args = parser.parse_args()
    start = args.start or window(args.end)
    if start > args.end:
        parser.error('start exceeds end')
    folder = Path(tempfile.mkdtemp(prefix=f'singlecell-{args.end}-'))
    print(folder, flush=True)
    terms = ' OR '.join(f'"{term}"' for term in TERMS)
    query = f'FIRST_PDATE:[{start} TO {args.end}] AND ({terms})'
    result = fetch(query, folder / 'core.json')
    rows = queue(result['records'])
    (folder / 'review.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2))
    print(f"{start}..{args.end} Europe PMC {len(rows)}/{result['hitCount']} "
          f"pages={len(result['pages'])} priority1={sum(r['priority']==1 for r in rows)}")


if __name__ == '__main__':
    main()
