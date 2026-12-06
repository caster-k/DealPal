import hashlib,json,re
from pathlib import Path
from urllib.request import urlopen
root=Path(__file__).resolve().parents[2]
base='http://127.0.0.1:8088'
with urlopen(base,timeout=10) as r: html=r.read().decode()
checks=[]
for asset in re.findall(r'(?:src|href)="(/assets/[^\"]+)"',html):
    with urlopen(base+asset,timeout=10) as r: deployed=r.read()
    local=(root/'frontend/dist'/asset.lstrip('/')).read_bytes()
    checks.append({'asset':asset,'sha256':hashlib.sha256(deployed).hexdigest(),'matches_build':deployed==local})
result={'passed':bool(checks) and all(x['matches_build'] for x in checks),'assets':checks}
Path(__file__).with_suffix('.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result))
