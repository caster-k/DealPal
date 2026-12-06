// Explicit, opt-in real shopper verification. No retailer mocks or default queries.
import { chromium, expect } from '@playwright/test';
import { access, mkdir, writeFile } from 'node:fs/promises';
import path from 'node:path';

// Collect responses before submitting, and identify the final catalog response
// by request order after the UI has finished its post-lookup refresh. Response
// arrival order alone is unsafe: an older request can finish late.
async function submitAndObserve(page, query) {
  const started = Date.now();
  const catalogRequests = new Map();
  const catalogResponses = [];
  const lookupResponses = [];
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
    } else if (new URL(response.url()).pathname === '/api/v1/search/live' && request.method() === 'POST') {
      lookupResponses.push({ response, elapsed });
    }
  };
  page.on('request', onRequest);
  page.on('response', onResponse);
  try {
    await page.getByRole('button', { name: 'Search', exact: true }).click();
    // This button remains disabled until lookup AND final catalog refresh finish.
    await expect(page.getByRole('button', { name: 'Check retailers again', exact: true })).toBeEnabled({ timeout: 75000 });
    await page.waitForLoadState('networkidle');
    const first = catalogResponses[0];
    const final = [...catalogResponses].sort((left, right) => right.order - left.order)[0];
    const lookup = lookupResponses.at(-1);
    if (!first || !final || !lookup) throw new Error('Missing completed lookup or catalog response');
    if (catalogRequests.size < 2) throw new Error('Expected initial catalog read and post-lookup refresh');
    if (final.order !== catalogRequests.size - 1) throw new Error('Final catalog request did not produce a response');
    return {
      lookup: lookup.response,
      search: final.response,
      timings: {
        first_catalog_response_ms: first.elapsed,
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

const queries = process.argv.slice(2);
if (!queries.length) throw new Error('Supply explicit product queries; no searches run by default.');
const minimumRetailers = Number(process.env.DEALPAL_MIN_RETAILERS || 0);
if (!Number.isInteger(minimumRetailers) || minimumRetailers < 0 || minimumRetailers > 10) {
  throw new Error('DEALPAL_MIN_RETAILERS must be an integer from 0 to 10.');
}
const baseURL = process.env.DEALPAL_BASE_URL || 'http://127.0.0.1:8088';
const output = path.resolve(process.env.DEALPAL_LIVE_OUTPUT || `../docs/live-check-${new Date().toISOString().replace(/[:.]/g, '-')}`);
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
page.setDefaultTimeout(70000);
const errors = [];
page.on('pageerror', error => errors.push(error.message));
const report = { checked_at: new Date().toISOString(), target: baseURL, method: 'Real Chromium shopper form submission through Nginx/API/PostgreSQL; no mocked responses', queries: [], browser_errors: errors };
const save = () => writeFile(reportPath, JSON.stringify(report, null, 2) + '\n');
try {
  const startupRequests = [];
  const watch = request => { if (request.url().includes('/api/v1/')) startupRequests.push(request.url()); };
  page.on('request', watch);
  await page.goto(baseURL);
  await page.waitForLoadState('networkidle');
  page.off('request', watch);
  report.homepage_api_requests = startupRequests;
  await save();
  for (const [index, query] of queries.entries()) {
    if (index) await new Promise(resolve => setTimeout(resolve, 12000));
    const row = { query, started_at: new Date().toISOString() };
    try {
      await page.goto(baseURL);
      await page.getByRole('textbox', { name: 'Search electronics' }).fill(query);
      const observed = await submitAndObserve(page, query);
      row.lookup_http = observed.lookup.status();
      row.lookup = await observed.lookup.json().catch(() => ({ error: 'Non-JSON lookup response' }));
      row.http_status = observed.search.status();
      const data = await observed.search.json();
      Object.assign(row, observed.timings);
      row.total = data.total;
      row.visible_cards = await page.locator('.product-card').count();
      row.screenshot = `search-${index + 1}.png`;
      await page.screenshot({ path: path.join(output, row.screenshot), fullPage: true });
      row.has_recent_price = !!data.results?.some(p => !p.is_demo && p.offers.some(o => o.price !== null && o.currency === 'NPR' && o.freshness === 'recent' && ['incomplete', 'verified_configuration'].includes(o.quality)));
      row.results = data.results || [];
      row.coverage_results = [...row.results];
      row.coverage_catalog_pages = 1;
      // The UI shows one page. Audit subsequent catalog pages without triggering
      // another retailer lookup, so a retailer on page two is not missed.
      const pageCount = Math.min(10, Math.ceil(data.total / data.page_size));
      for (let number = 2; number <= pageCount; number++) {
        const url = new URL('/api/v1/products/search', baseURL);
        url.searchParams.set('q', query);
        url.searchParams.set('page', String(number));
        const response = await page.request.get(url.toString());
        if (!response.ok()) throw new Error(`Coverage catalog page ${number} returned ${response.status()}`);
        const next = await response.json();
        row.coverage_results.push(...(next.results || []));
        row.coverage_catalog_pages++;
      }
      // Coverage is independent from the existing UI smoke test. Only direct
      // results with a price observed during this submission count as fresh.
      const freshRetailers = new Set(row.coverage_results.flatMap(product => product.offers || [])
        .filter(offer => offer.price !== null && offer.currency === 'NPR'
          && Date.parse(offer.checked_at) >= Date.parse(row.started_at)
          && ['incomplete', 'verified_configuration'].includes(offer.quality))
        .map(offer => offer.retailer));
      row.coverage = {
        direct_results: data.total,
        sources_reported: row.lookup.sources?.length || 0,
        sources_attempted: row.lookup.sources?.filter(source => !source.cache_hit
          && ['completed', 'partial', 'unavailable'].includes(source.status)).map(source => source.id) || [],
        fresh_price_sources: row.lookup.sources?.filter(source => !source.cache_hit
          && freshRetailers.has(source.name)).map(source => source.id) || [],
      };
    } catch (error) {
      row.error = error.message;
    }
    report.queries.push(row);
    await save();
    console.log(JSON.stringify({ query, total: row.total, visible_cards: row.visible_cards, has_recent_price: row.has_recent_price, first_catalog_response_ms: row.first_catalog_response_ms, final_catalog_response_ms: row.final_catalog_response_ms, sources: row.lookup?.sources, error: row.error }));
  }
  report.passed = !errors.length && !report.homepage_api_requests.length && report.queries.every(q => q.lookup_http === 200 && q.http_status === 200 && !q.error && q.has_recent_price && q.visible_cards > 0);
  report.coverage = {
    minimum_retailers_per_query: minimumRetailers || null,
    passed: minimumRetailers ? report.queries.every(row => row.lookup?.cache_hit === false
      && row.coverage?.sources_attempted.length === 10
      && row.coverage.fresh_price_sources.length >= minimumRetailers) : null,
  };
} catch (error) {
  report.error = error.message;
  report.passed = false;
} finally {
  await browser.close();
  await save();
}
console.log(JSON.stringify({ passed: report.passed, output, error: report.error }));
process.exitCode = report.passed && report.coverage?.passed !== false ? 0 : 1;
