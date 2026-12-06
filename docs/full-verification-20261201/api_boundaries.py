import json,time
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from urllib.parse import urlencode
from pathlib import Path
base='http://127.0.0.1:8098'
checks=[]
def request(path,method='GET',body=None):
    try:
        response=urlopen(Request(base+path, data=json.dumps(body).encode() if body is not None else None, method=method, headers={'Content-Type':'application/json'}),timeout=15)
    except HTTPError as error:
        response=error
    with response:
        return response.status,response.read().decode()
for params in [{'page':0},{'page_size':49},{'category':'invalid'},{'sort':'invalid'}, {'min_price':-1},{'max_price':'NaN'},{'ram_gb':2049},{'storage_gb':65537}]:
    status,_=request('/api/v1/products/search?'+urlencode(params))
    checks.append({'case':params,'status':status,'passed':status==422})
    time.sleep(.15)
for path in ['/api/v1/products/nonexistent','/api/v1/products/nonexistent/offers','/api/v1/products/nonexistent/price-history']:
    status,_=request(path)
    checks.append({'case':path,'status':status,'passed':status==404})
    time.sleep(.15)
statuses=[]
for _ in range(8):
    status,_=request('/api/v1/search/live','POST',{'query':''})
    statuses.append(status)
checks.append({'case':'bounded invalid requests are rate limited without a valid crawl','statuses':statuses,'passed':429 in statuses and all(s in (422,429) for s in statuses)})
status,body=request('/api/v1/health')
checks.append({'case':'healthy after boundary and rate checks','passed':status==200 and json.loads(body)['status']=='ok'})
report={'target':base,'checks':checks,'passed':all(c['passed'] for c in checks)}
Path(__file__).with_suffix('.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'passed':report['passed'],'checks':len(checks),'failed':[c for c in checks if not c['passed']]}))
