import { chromium, expect } from '/home/zoroo/Desktop/pbs_class/capstone/project/frontend/node_modules/@playwright/test/index.mjs';
import { mkdir, writeFile } from 'node:fs/promises';

const base = 'http://127.0.0.1:8088';
const output = `/home/zoroo/Desktop/pbs_class/capstone/project/docs/flexible-search-check-${new Date().toISOString().replace(/[:.]/g, '-')}`;
const queries = [
  'ASUS TUF A15 ryzen 7 rtx 5060',
  'ASUS TUF A15 ryzen 7 rtx 4060',
  'macbook air m5 16gb 512gb',
  'asus tuf a15 ryzen 7 6800h 16gb 1tb',
  'asus tufa15 ryzen7 rtx4060',
  'macbookair m5 16/512',
  'asus tuf a 15 r7-6800h 16/1tb',
  'ASUS TUF A15 ryzen 7 rtx 9999',
];
await mkdir(output);
const report = { target: base, started_at: new Date().toISOString(), method: 'Real Chromium form submissions through Nginx, API and PostgreSQL; no retailer mocks', queries: [], browser_errors: [], equivalence: [] };
const save = () => writeFile(`${output}/results.json`, JSON.stringify(report, null, 2));
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
page.on('pageerror', error => report.browser_errors.push(error.message));
try {
  for (const [index, query] of queries.entries()) {
    if (index) await new Promise(resolve => setTimeout(resolve, 15000));
    const row = { query, started_at: new Date().toISOString() };
    const lookups = [];
    const listener = response => {
      if (new URL(response.url()).pathname === '/api/v1/search/live') {
        lookups.push(response.json().then(body => ({ http_status: response.status(), ...body })).catch(() => ({ http_status: response.status(), error: 'non-JSON response' })));
      }
    };
    try {
      await page.goto(base);
      page.on('response', listener);
      await page.getByRole('textbox', { name: 'Search electronics' }).fill(query);
      const firstLookup = page.waitForResponse(response => new URL(response.url()).pathname === '/api/v1/search/live', { timeout: 75000 });
      await page.getByRole('button', { name: 'Search', exact: true }).click();
      await firstLookup;
      await expect(page.getByRole('button', { name: 'Check retailers again', exact: true })).toBeEnabled({ timeout: 180000 });
      await page.waitForLoadState('networkidle');
      row.lookups = await Promise.all(lookups);
      const response = await page.request.get(`${base}/api/v1/products/search?${new URLSearchParams({ q: query, page_size: '48' })}`);
      row.catalog_http = response.status();
      row.catalog = await response.json();
      row.visible_cards = await page.locator('.product-card').count();
      row.ui_alerts = await page.getByRole('alert').allTextContents();
      row.screenshot = `search-${index + 1}.png`;
      await page.screenshot({ path: `${output}/${row.screenshot}`, fullPage: true });
      row.elapsed_ms = Date.now() - Date.parse(row.started_at);
      row.check_completed = row.catalog_http === 200 && row.lookups.at(-1)?.status === 'completed' && row.ui_alerts.length === 0;
    } catch (error) { row.error = error.message; }
    finally { page.off('response', listener); }
    report.queries.push(row);
    await save();
    console.log(JSON.stringify({ query, exact: row.catalog?.total, alternatives: row.catalog?.alternatives?.length, cards: row.visible_cards, completed: row.check_completed, ms: row.elapsed_ms, error: row.error, sources: row.lookups?.at(-1)?.sources?.map(s => ({ id: s.id, status: s.status, imported: s.imported, message: s.message })) }));
  }
  // Read both spellings against the same final catalog without another crawl.
  for (const [original, shorthand] of [[1,4], [2,5], [3,6]]) {
    const rows = [];
    for (const index of [original, shorthand]) {
      const response = await page.request.get(`${base}/api/v1/products/search?${new URLSearchParams({ q: queries[index], page_size: '48' })}`);
      rows.push(await response.json());
    }
    const ids = row => JSON.stringify(row.results.map(p => p.id).sort());
    const alternatives = row => JSON.stringify(row.alternatives.map(p => p.product.id).sort());
    report.equivalence.push({ original: queries[original], shorthand: queries[shorthand], same_results: ids(rows[0]) === ids(rows[1]), same_alternatives: alternatives(rows[0]) === alternatives(rows[1]) });
  }
  report.negative_query_excludes_wrong_gpu = report.queries[7].catalog?.total === 0;
  report.application_checks_passed = report.queries.every(row => row.check_completed) && !report.browser_errors.length && report.equivalence.every(row => row.same_results && row.same_alternatives) && report.negative_query_excludes_wrong_gpu;
} finally {
  report.finished_at = new Date().toISOString();
  await browser.close();
  await save();
}
console.log(JSON.stringify({ output, application_checks_passed: report.application_checks_passed, equivalence: report.equivalence }));
