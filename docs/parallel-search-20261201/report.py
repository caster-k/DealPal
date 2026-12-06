"""Build the five-product concurrency report from browser and database evidence."""
from datetime import datetime
from html import escape
import hashlib
import json
import math
from pathlib import Path
import statistics
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
before = json.loads((HERE / 'before/browser-live.json').read_text())
after = json.loads((HERE / 'after/browser-live.json').read_text())
queries = json.loads((HERE / 'queries.json').read_text())
sources = json.loads((ROOT / 'docs/sources.json').read_text())
names = ['ASUS TUF A15', 'Lenovo LOQ', 'HP Victus 15', 'Acer Swift Go 14', 'MacBook Air M3']
for report in (before, after):
    assert report.get('completed_at') and [r['query'] for r in report['queries']] == queries

job_ids = sorted({s['job_id'] for report in (before, after) for row in report['queries']
                  for s in row['lookup']['sources'] if s.get('job_id')})
code = '''import json,sys
from sqlalchemy import select
from app.db import SessionLocal
from app.models import ScrapingJob
ids=json.load(sys.stdin)
with SessionLocal() as db:
 jobs=db.scalars(select(ScrapingJob).where(ScrapingJob.id.in_(ids)))
 print(json.dumps({j.id:{'source':j.source,'started_at':j.started_at.isoformat(),'finished_at':j.finished_at.isoformat(),'imported':j.imported,'status':j.status} for j in jobs}))
'''
result = subprocess.run(['docker','compose','exec','-T','backend','python','-c',code],
                        input=json.dumps(job_ids), text=True, capture_output=True, cwd=ROOT, check=True)
jobs = json.loads(result.stdout)
(HERE / 'jobs.json').write_text(json.dumps(jobs, indent=2) + '\n')

def stamp(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00')).timestamp()

def analyze(report):
    results = []
    for row in report['queries']:
        checks = row['lookup']['sources']
        intervals = [jobs[s['job_id']] for s in checks if s.get('job_id') in jobs]
        start = min(stamp(j['started_at']) for j in intervals)
        events = sorted([(stamp(j['started_at']), 1) for j in intervals] +
                        [(stamp(j['finished_at']), -1) for j in intervals])
        active = peak = 0
        for _, delta in events:
            active += delta
            peak = max(peak, active)
        fresh_stores = sorted({o['retailer'] for p in row.get('all_results', []) for o in p['offers']
                               if o.get('price') and stamp(o['checked_at']) >= stamp(row['started_at'])})
        result = {
            'query': row['query'], 'first_fresh_seconds': row['first_fresh_price_ms']/1000 if row.get('first_fresh_price_ms') is not None else None,
            'completion_seconds': row['lookup_response_ms']/1000,
            'matches': row['search']['total'], 'fresh_matching_retailers': fresh_stores,
            'sources': checks, 'jobs': intervals, 'peak_overlapping_checks': peak,
            'start_spread_ms': round((max(stamp(j['started_at']) for j in intervals)-start)*1000, 2),
            'all_ten_checked': len(intervals)==10 and {j['source'] for j in intervals}=={s['id'] for s in sources}
                              and all(stamp(j['started_at']) >= stamp(row['started_at']) for j in intervals),
            'browser_http_passed': not row.get('error') and row['lookup_http']==row['search_http']==200,
        }
        results.append(result)
    return results

b, a = analyze(before), analyze(after)
assert all(r['all_ten_checked'] and r['browser_http_passed'] for r in b+a)
assert all(r['peak_overlapping_checks']==10 for r in a)
assert not after['browser_errors']
medians = {label: {'first_fresh_seconds': statistics.median(r['first_fresh_seconds'] for r in rows if r['first_fresh_seconds'] is not None),
                   'completion_seconds': statistics.median(r['completion_seconds'] for r in rows)}
           for label, rows in [('before', b), ('after', a)]}
reductions = {key: round((1-medians['after'][key]/medians['before'][key])*100, 1)
              for key in medians['before']}
hash_code = "import hashlib,json,pathlib; print(json.dumps({p:hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest() for p in ['app/live_search.py','app/scrapers.py','/app/docs/sources.json']}))"
remote = json.loads(subprocess.run(['docker','compose','exec','-T','backend','python','-c',hash_code],
                                  cwd=ROOT, text=True, capture_output=True, check=True).stdout)
local_paths = {'app/live_search.py':'backend/app/live_search.py','app/scrapers.py':'backend/app/scrapers.py','/app/docs/sources.json':'docs/sources.json'}
assert all(hashlib.sha256((ROOT/local_paths[p]).read_bytes()).hexdigest()==digest for p,digest in remote.items())
summary = {'queries':5,'retailer_checks_after':50,'all_ten_overlap_each_query':True,
           'medians':medians,'median_reduction_percent':reductions,'before':b,'after':a,
           'deployed_hashes_match_source':True,'deployed_hashes':remote}
(HERE/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')

# A vector timeline makes the simultaneous starts and independent finishes visible.
width, height, left, panel = 1100, 1220, 190, 220
max_duration = max(max(stamp(j['finished_at']) for j in r['jobs'])-min(stamp(j['started_at']) for j in r['jobs']) for r in a)
axis_max = math.ceil(max_duration/5)*5
scale = (width-left-100)/axis_max
svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
       '<rect width="100%" height="100%" fill="#fafcfb"/>',
       '<g font-family="Times New Roman,serif" fill="#173d35">',
       '<text x="28" y="32" font-size="25" font-weight="bold">DealPal: ten retailer checks in parallel</text>',
       '<text x="28" y="56" font-size="15">Five live product searches. Each bar shows one retailer worker; aligned starts show concurrent checks.</text>']
colors = {'completed':'#287c69','partial':'#c58a28','unavailable':'#9aa7a3'}
for i, row in enumerate(a):
    top = 90 + i*panel
    svg.append(f'<text x="28" y="{top}" font-size="18" font-weight="bold">{escape(names[i])} — peak 10 checks; start spread {row["start_spread_ms"]:.0f} ms</text>')
    first = min(stamp(j['started_at']) for j in row['jobs'])
    by_source = {j['source']:j for j in row['jobs']}
    for tick in range(0,axis_max+1,5):
        x=left+tick*scale
        svg.append(f'<path d="M{x:.1f},{top+12} V{top+186}" stroke="#dde5e0"/><text x="{x:.1f}" y="{top+204}" font-size="12" text-anchor="middle">{tick}s</text>')
    for n, source in enumerate(sources):
        job=by_source[source['id']];y=top+17+n*17
        duration=stamp(job['finished_at'])-stamp(job['started_at'])
        x=left+(stamp(job['started_at'])-first)*scale
        svg.append(f'<text x="{left-10}" y="{y+11}" font-size="13" text-anchor="end">{escape(source["name"])}</text>')
        svg.append(f'<rect x="{x:.1f}" y="{y}" width="{max(1,duration*scale):.1f}" height="12" rx="2" fill="{colors.get(job["status"],"#9aa7a3")}"/>')
        svg.append(f'<text x="{x+duration*scale+5:.1f}" y="{y+11}" font-size="12">{duration:.1f}s · {job["imported"]} listings</text>')
svg.append('<text x="28" y="1210" font-size="13">Green: completed · Gold: partial · Gray: unavailable. A completed check does not guarantee a matching or in-stock product.</text></g></svg>')
(HERE/'retailer-timeline.svg').write_text('\n'.join(svg)+'\n')

fmt=lambda value:'—' if value is None else f'{value:.2f}'
lines=['# DealPal parallel retailer search — 1 December 2026','',
       'DealPal already used ten retailer workers. This change reduces the work before useful results become visible: known compatible product URLs are fetched first, each validated page is committed immediately, and the two 45-second source budgets are reduced to 20 seconds. All ten workers remain independent; database writes stay on one thread.','',
       '## Measured before and after','',
       '| Product | First fresh price before (s) | After (s) | Lookup before (s) | After (s) |','|---|---:|---:|---:|---:|']
for name, old, new in zip(names,b,a):
    lines.append(f'| {name} | {fmt(old["first_fresh_seconds"])} | {fmt(new["first_fresh_seconds"])} | {fmt(old["completion_seconds"])} | {fmt(new["completion_seconds"])} |')
lines += ['',f'Median first-fresh-price response: **{medians["before"]["first_fresh_seconds"]:.2f}s → {medians["after"]["first_fresh_seconds"]:.2f}s** ({reductions["first_fresh_seconds"]}% lower). Median completed lookup: **{medians["before"]["completion_seconds"]:.2f}s → {medians["after"]["completion_seconds"]:.2f}s** ({reductions["completion_seconds"]}% lower).','',
          'All five updated searches launched all ten retailer checks, with a measured peak of ten overlapping workers in each search. All 50 checks have new database job records. No query used a previous lookup job as evidence. All five Chromium submissions and final catalog responses returned HTTP 200, with no browser runtime errors.','',
          '![Ten concurrent retailer checks for each product](retailer-timeline.svg)','',
          '## Coverage and freshness','',
          '| Product | Matching configurations before / after | Retailers with fresh matching prices before / after | Start spread after (ms) |','|---|---:|---:|---:|']
for name,old,new in zip(names,b,a):
    lines.append(f'| {name} | {old["matches"]} / {new["matches"]} | {len(old["fresh_matching_retailers"])} / {len(new["fresh_matching_retailers"])} | {new["start_spread_ms"]:.2f} |')
lines += ['','All direct results remain subject to their identity/stock labels. Matching counts include previously observed catalog data; the fresh-retailer count requires a positive price timestamp at or after that query started. Out-of-stock listed prices can qualify as fresh observations.','',
          '## All ten websites','',
          '| Retailer | TUF A15 | LOQ | Victus 15 | Swift Go 14 | MacBook Air M3 |','|---|---|---|---|---|---|']
for source in sources:
    cells=[]
    for row in a:
        status=next(s for s in row['sources'] if s['id']==source['id'])
        cells.append(f'{status["status"]}; {status["imported"]} imported')
    lines.append('| '+source['name']+' | '+' | '.join(cells)+' |')
lines += ['','Imports include related configurations; they are not a count of exact query matches. Unavailable and partial stores remain visible.','',
          '## Validation and limits','',
          '- The complete 395-test PostgreSQL regression suite passed; see `postgresql-tests.log`. New cases cover publication before a retailer finishes, no duplicate ingestion, fresh retrieval of known links, changed configurations, remaining-time HTTP limits, and failures after publication.',
          '- Deployed backend and source-configuration hashes match the tested files.',
          '- The same five queries ran before and after on the retained catalog. The baseline process could have warm navigation/robots caches; the updated process started with empty in-memory caches. Store response times can change. These are observed results, not a controlled load benchmark or a guarantee for new products.',
          '- A shorter source budget and three prioritized known URLs can reduce discovery breadth within the existing eight-page cap. The table above reports fresh matching coverage alongside speed.',
          '- Source budgets bound collection work; DNS, parsing and database handling can add completion overhead. Robots rules, request spacing, Retry-After, hostname restrictions and existing matching rules remain active.',
          '- First-fresh-price timing uses browser API responses, not DOM paint. The UI retains its existing 1.5-second polling interval.',
          '- Five products were tested sequentially, with all ten retailers checked concurrently for each product.',
          '', 'Raw evidence: `before/browser-live.json`, `after/browser-live.json`, their screenshots, `jobs.json`, `summary.json`, and `retailer-timeline.svg`.','']
(HERE/'README.md').write_text('\n'.join(lines))
print(json.dumps({'medians':medians,'reductions':reductions,'checks':50,'peaks':[r['peak_overlapping_checks'] for r in a],'start_spreads_ms':[r['start_spread_ms'] for r in a]},indent=2))
