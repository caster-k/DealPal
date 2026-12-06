"""Check every captured result and offer against the submitted constraints."""
import hashlib
import json
import math
import sys
from pathlib import Path
root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root/'backend'))
from app.understanding import classify, interpret, norm, title_matches

folder=Path(__file__).resolve().parent
report=json.loads((folder/'live-74/browser-live.json').read_text())
issues=[]
counts={'queries':len(report['queries']), 'results':0,'offers':0,'alternatives':0,'possible_results':0,'fully_verified_results':0}
def issue(row, kind, **details):
    issues.append({'number':row['number'],'query':row['query'],'kind':kind,**details})
for row in report['queries']:
    if row.get('error'):
        issue(row,'browser_or_http_error',error=row['error'])
        continue
    result=row.get('search',{})
    filters=result.get('interpreted') or interpret(row['query'])
    products=row.get('all_results',[])
    if len(products)!=result.get('total'):
        issue(row,'incomplete_pagination',captured=len(products),total=result.get('total'))
    for p in products:
        counts['results']+=1
        counts['possible_results']+=p.get('match')=='possible'
        counts['fully_verified_results']+=p.get('match')=='verified_exact'
        match,notes=classify(filters,p)
        if match=='incompatible':issue(row,'conflicting_result',title=p['title'],notes=notes)
        if not title_matches(filters.get('title_terms',[]),p['title']):issue(row,'wrong_title',title=p['title'])
        if p.get('is_demo'):issue(row,'demo_in_live_results',title=p['title'])
        if match=='possible' and p.get('match')!='possible':issue(row,'missing_uncertainty_badge',title=p['title'])
        for offer in p.get('offers',[]):
            counts['offers']+=1
            if offer.get('price') is not None and (not math.isfinite(offer['price']) or offer['price']<=0 or offer['currency']!='NPR'):
                issue(row,'invalid_price',url=offer['source_url'])
            if not offer['source_url'].startswith('https://'):issue(row,'invalid_source',url=offer['source_url'])
            if offer.get('source_specs'):
                candidate={**p,'title':offer.get('configuration_title',p['title']),'specs':offer['source_specs']}
                match,notes=classify(filters,candidate)
                if match=='incompatible':issue(row,'conflicting_grouped_offer',title=candidate['title'],notes=notes)
    for a in result.get('alternatives',[]):
        counts['alternatives']+=1
        p=a['product'];price=p.get('lowest_listed_price') or p.get('lowest_price')
        for field in ('min_price','max_price'):
            value=filters.get(field)
            if value is not None and (price is None or (price<value if field=='min_price' else price>value)):
                issue(row,'alternative_budget_conflict',title=p['title'])
        for key in ('brand','family'):
            if filters.get(key) and norm(filters[key])!=norm(p.get(key)) and not any(key in note for note in a.get('differences',[])):
                issue(row,'unexplained_alternative_identity',title=p['title'],field=key)
summary={'counts':counts,'issues':issues,'passed':not issues,'complete':len(report['queries'])==74,
         'browser_errors':report.get('browser_errors',[])}
(folder/'live-integrity.json').write_text(json.dumps(summary,indent=2)+'\n')
hashes=json.loads((folder/'deployed-code-hashes.json').read_text())
assert all(hashlib.sha256((root/'backend'/p).read_bytes()).hexdigest()==v for p,v in hashes.items())
print(json.dumps({'counts':counts,'issues':len(issues),'complete':summary['complete'],'deployed_code_matches_source':True}))
