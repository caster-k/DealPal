"""Consolidate valid rows while retaining both original browser audit passes."""
import json
from pathlib import Path

folder = Path(__file__).resolve().parent
target = folder / 'live-74/browser-live.json'
initial_path = folder / 'live-74/browser-live-before-query-corrections.json'
correction_path = folder / 'live-corrections/browser-live.json'
changes = json.loads((folder / 'harness-query-extraction/corrections.json').read_text())
initial = json.loads((initial_path if initial_path.exists() else target).read_text())
corrections = json.loads(correction_path.read_text())
assert initial.get('completed_at') and len(initial['queries']) == 74
assert corrections.get('completed_at') and len(corrections['queries']) == len(changes) == 4
if not initial_path.exists():
    initial_path.write_bytes(target.read_bytes())
merged = json.loads(json.dumps(initial))
for replacement, change in zip(corrections['queries'], changes):
    assert replacement['query'] == change['query']
    row = dict(replacement)
    row['correction_pass_number'] = row['number']
    row['number'] = change['number']
    if row.get('screenshot'):
        row['screenshot'] = '../live-corrections/' + row['screenshot']
    row['provenance'] = 'live-corrections/browser-live.json'
    merged['queries'][change['number'] - 1] = row
queries = json.loads((folder / 'queries.json').read_text())
assert [r['query'] for r in merged['queries']] == queries
merged['completed_at'] = corrections['completed_at']
merged['browser_errors'] += corrections['browser_errors']
merged['method'] += ' Four Markdown cross-reference extraction errors were excluded and rerun with the full original specifications. Their raw initial rows and screenshots are retained separately; replacement rows identify their correction-pass provenance.'
merged['audit_passes'] = ['live-74/browser-live-before-query-corrections.json', 'live-corrections/browser-live.json']
merged['excluded_query_extraction_attempts'] = changes
merged['summary'] = {
    'attempted': len(merged['queries']),
    'with_results': sum(r.get('search', {}).get('total', 0) > 0 for r in merged['queries']),
    'with_prices': sum(r.get('priced_results', 0) > 0 for r in merged['queries']),
    'empty': sum(r.get('outcome') == 'no_results' for r in merged['queries']),
    'errors': sum(r.get('outcome') in ('http_error', 'test_error') for r in merged['queries']),
}
target.write_text(json.dumps(merged, indent=2) + '\n')
print(json.dumps(merged['summary']))
