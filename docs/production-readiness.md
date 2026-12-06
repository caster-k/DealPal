# Current release status — 2026-11-20

The local Docker application now passes real shopper checks. A fresh or reset catalog
starts empty, and retailers are contacted only after a shopper submits a query.
The website is running at http://localhost:8088 in this workspace.

## Implemented and verified

- Ten seeds: Hukut, Maxell, ITTI, Oliz, Bigbyte, Mudita, Nagmani, NeoStore,
  Megatech and InfoTechs Nepal. All participate in shopper-triggered checks, with
  four concurrent checks. The six additions use the generic parser; live product
  retrieval from them has not been verified. No startup products or timers.
- Actual browser searches returned Oliz power banks with price/capacity/output and
  three Maxell Lenovo LOQ listings with distinct configurations and prices.
- Robots remains mandatory. Hukut/ITTI returned no matching products for the tested
  queries; complete integration or inventory coverage is not claimed.
- Oliz's scoped parser reads public embedded page data, follows matching product
  links and rejects ambiguous variants/currencies. No private API or JS bypass.
- 219 backend tests passed on isolated PostgreSQL; eight desktop/mobile browser
  journeys passed; three real browser shopper searches passed. Existing frontend
  unit/build checks remain passing with no UI-code changes in this follow-up.
- Fifteen HTTP security probes passed on the running local proxy/API. Both npm and
  the patched Python image audit report no known vulnerabilities.
- The original snapshot catalog was privately backed up and cleared. Live-test
  products were removed afterward, leaving an empty catalog with the original four seeds at that time.

See [live evidence and screenshots](live-check/README.md) and [VAPT](vapt.md).
The earlier sandbox restrictions are resolved; historical failed attempts remain
labeled as history rather than current blockers.

## Remaining launch work

Configure the public server, domain/TLS, trusted proxy client-IP handling, monitoring
and tested backup restoration using [deployment.md](deployment.md). A full external
penetration test and broad retailer coverage are not established by these local
checks. Keep one API worker/replica; never bypass robots or access controls to fill
gaps. Do not add scheduled collection or fixture imports.
