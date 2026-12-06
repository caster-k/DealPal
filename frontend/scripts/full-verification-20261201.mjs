// Explicit local-only browser audit of the user's 74 report queries (or a selected correction pass).
// Uses the real shopper form; no mocks, seed imports or scraper bypasses.
import { chromium, expect } from '@playwright/test';
import { access, mkdir, writeFile, readFile } from 'node:fs/promises';
import path from 'node:path';

// Collect responses before submitting, and identify the final catalog response
// by request order after the UI has finished its post-lookup refresh. Response
// arrival order alone is unsafe: an older request can finish late.
async function submitAndObserve(page, query) {
  const started = Date.now();
  const catalogRequests = new Map();
  const catalogResponses = [];
  const lookupResponses = [];
  const partialReads = [];
  const isCatalog = (request) => {
    const url = new URL(request.url());
    return url.pathname === '/api/v1/products/search' && url.searchParams.get('q') === query;
  };
  const onRequest = (request) => {
    if (isCatalog(request)) catalogRequests.set(request, catalogRequests.size);
  };
  const onResponse = (response) => {
    const request = response.request();
    const elapsed = Date.now() - started;
    if (isCatalog(request)) {
      catalogResponses.push({ response, order: catalogRequests.get(request) ?? -1, elapsed });
      partialReads.push(response.json().then(data => ({
        elapsed, total: data.total, status: response.status(),
        priced: (data.results || []).some(p => (p.offers || []).some(o => o.price > 0 && o.currency === 'NPR')),
        fresh: (data.results || []).some(p => !p.is_demo && (p.offers || []).some(o => o.price > 0 && o.currency === 'NPR' && Date.parse(o.checked_at) >= started)),
      })).catch(() => ({ elapsed, status: response.status(), error: 'Non-JSON catalog response' })));
    } else if (new URL(response.url()).pathname === '/api/v1/search/live' && request.method() === 'POST') {
      lookupResponses.push({ response, elapsed });
    }
  };
  page.on('request', onRequest);
  page.on('response', onResponse);
  try {
    await page.getByRole('button', { name: 'Search', exact: true }).click();
    // This button remains disabled until lookup AND final catalog refresh finish.
    await expect(page.getByRole('button', { name: 'Check retailers again', exact: true })).toBeEnabled({ timeout: 150000 });
    await page.waitForLoadState('networkidle');
    const first = catalogResponses[0];
    const final = [...catalogResponses].sort((left, right) => right.order - left.order)[0];
    const lookup = lookupResponses.at(-1);
    if (!first || !final || !lookup) throw new Error('Missing completed lookup or catalog response');
    if (catalogRequests.size < 2) throw new Error('Expected initial catalog read and post-lookup refresh');
    if (final.order !== catalogRequests.size - 1) throw new Error('Final catalog request did not produce a response');
    const partial = await Promise.all(partialReads);
    return {
      lookup: lookup.response,
      search: final.response,
      timings: {
        first_catalog_response_ms: first.elapsed,
        first_priced_result_ms: partial.find(p => p.priced)?.elapsed ?? null,
        first_fresh_price_ms: partial.find(p => p.fresh)?.elapsed ?? null,
        progressive_reads: partial,
        final_catalog_response_ms: final.elapsed,
        lookup_response_ms: lookup.elapsed,
        ui_settled_ms: Date.now() - started,
        catalog_requests: catalogRequests.size,
      },
    };
  } finally {
    page.off('request', onRequest);
    page.off('response', onResponse);
  }
}

const queryPath = process.env.DEALPAL_VERIFY_QUERIES || new URL('../../docs/full-verification-20261201/queries.json', import.meta.url);
const queries = JSON.parse(await readFile(queryPath, 'utf8'));
if (queries.some(query => query.startsWith('#'))) throw new Error('A table cross-reference was extracted instead of a product query.');
const base = process.env.DEALPAL_BASE_URL || 'http://127.0.0.1:8088';
if (!base || !['127.0.0.1', 'localhost'].includes(new URL(base).hostname) || new URL(base).port !== '8088') {
  throw new Error('Set DEALPAL_BASE_URL=http://127.0.0.1:8088 for this local-only audit.');
}
const output = path.resolve(process.env.DEALPAL_LIVE_OUTPUT || '../docs/full-verification-20261201/live-74');
await mkdir(output, { recursive: true });
const reportPath = path.join(output, 'browser-live.json');
try {
  await access(reportPath);
  throw new Error('Output already contains an audit; choose a new DEALPAL_LIVE_OUTPUT to preserve the baseline.');
} catch (error) {
  if (error.code !== 'ENOENT') throw error;
}
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
page.setDefaultTimeout(150000);
const report = {
  started_at: new Date().toISOString(), target: base,
  method: 'Sequential real Chromium shopper form submissions through local run.sh deployment; no mocks. 12-second pauses between searches. Retailer robots/cooldowns enforced by the app.',
  scope: `${queries.length} report queries, including exact specifications. Live browser submissions; empty results do not prove market unavailability.`,
  homepage_api_requests: [], browser_errors: [], queries: [],
};
page.on('pageerror', error => report.browser_errors.push(error.message));
const save = () => writeFile(reportPath, JSON.stringify(report, null, 2) + '\n');
try {
  const watch = req => { if (req.url().includes('/api/v1/')) report.homepage_api_requests.push(req.url()); };
  page.on('request', watch);
  await page.goto(base);
  await page.waitForLoadState('networkidle');
  page.off('request', watch);
  const baseline = await page.request.get(base + '/api/v1/products/search?page_size=1');
  report.initial_catalog_total = (await baseline.json()).total;
  await save();
  for (const [index, query] of queries.entries()) {
    if (index) await new Promise(resolve => setTimeout(resolve, 12000));
    const row = { number: index + 1, query, started_at: new Date().toISOString() };
    const started = Date.now();
    try {
      await page.goto(base);
      await page.getByRole('textbox', { name: 'Search electronics' }).fill(query);
      const { lookup, search, timings } = await submitAndObserve(page, query);
      Object.assign(row, timings);
      row.lookup_http = lookup.status();
      row.lookup = await lookup.json().catch(() => ({ error: 'Non-JSON response' }));
      row.search_http = search.status();
      row.search = await search.json();
      row.all_results = [];
      for (let number = 1; number <= Math.ceil(row.search.total / 48); number++) {
        const url = new URL('/api/v1/products/search', base);
        url.searchParams.set('q', query);
        url.searchParams.set('page_size', '48');
        url.searchParams.set('page', String(number));
        const response = await page.request.get(url.toString());
        if (!response.ok()) throw new Error('Catalog pagination HTTP ' + response.status());
        row.all_results.push(...(await response.json()).results);
        await new Promise(resolve => setTimeout(resolve, 150));
      }
      await page.waitForLoadState('networkidle');
      row.visible_cards = await page.locator('.product-card').count();
      row.visible_text = await page.locator('main').innerText();
      row.priced_results = (row.search.results || []).filter(p => !p.is_demo && p.offers.some(o => o.price > 0 && o.currency === 'NPR')).length;
      row.outcome = row.lookup_http !== 200 || row.search_http !== 200 ? 'http_error' : row.search.total > 0 ? 'results_need_identity_review' : 'no_results';
      row.screenshot = `search-${String(index + 1).padStart(2, '0')}.png`;
      await page.screenshot({ path: path.join(output, row.screenshot), fullPage: true });
    } catch (error) {
      row.outcome = 'test_error';
      row.error = error.message;
    }
    row.elapsed_ms = Date.now() - started;
    report.queries.push(row);
    await save();
    console.log(JSON.stringify({ number: row.number, query, outcome: row.outcome, total: row.search?.total, cards: row.visible_cards, elapsed_ms: row.elapsed_ms, sources: row.lookup?.sources, error: row.error }));
  }
  report.completed_at = new Date().toISOString();
  report.summary = {
    attempted: report.queries.length,
    with_results: report.queries.filter(r => r.search?.total > 0).length,
    with_prices: report.queries.filter(r => r.priced_results > 0).length,
    empty: report.queries.filter(r => r.outcome === 'no_results').length,
    errors: report.queries.filter(r => ['http_error', 'test_error'].includes(r.outcome)).length,
  };
} finally {
  await save();
  await browser.close();
}
console.log(JSON.stringify(report.summary));
