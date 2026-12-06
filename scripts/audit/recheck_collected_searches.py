"""Read-only local catalog recheck after a matcher fix; never requests retailer work."""
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs/search-improvements/fifty/catalog-recheck.json"


def main():
    original = json.loads((OUT.parent / "browser-live.json").read_text())
    assert original.get("completed_at") and len(original["queries"]) == 50
    report = {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "method": "Read-only GET requests to the local catalog after the unknown-family matching fix. No retailer lookup POSTs, mocks or product imports.",
        "queries": [],
    }
    with OUT.open("x") as output:
        for row in original["queries"]:
            url = "http://127.0.0.1:8088/api/v1/products/search?" + urlencode({"q": row["query"]})
            with urlopen(url, timeout=30) as response:
                report["queries"].append({"number": row["number"], "query": row["query"],
                                          "http_status": response.status, "search": json.load(response)})
            time.sleep(0.25)
        json.dump(report, output, indent=2)
        output.write("\n")
    print(json.dumps({"queries": len(report["queries"]), "output": str(OUT)}))


if __name__ == "__main__":
    main()
