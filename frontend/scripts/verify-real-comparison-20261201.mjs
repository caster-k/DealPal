import { chromium, expect, devices } from '@playwright/test';
import { readFile, writeFile } from 'node:fs/promises';
const root='../docs/full-verification-20261201';
const audit=JSON.parse(await readFile(root+'/live-74/browser-live.json','utf8'));
const product=audit.queries.find(r=>r.all_results?.length)?.all_results[0];
if(!product) throw new Error('No real product available');
const browser=await chromium.launch();
const results=[];
try {
 for(const [name,options] of [['desktop',{viewport:{width:1440,height:1000}}],['mobile',devices['Pixel 7']]]) {
  const context=await browser.newContext(options);
  const page=await context.newPage();
  const record={device:name,product_id:product.id,retailer_posts:0,errors:[]};
  page.on('pageerror',e=>record.errors.push(e.message));
  page.on('request',r=>{if(r.url().includes('/search/live')) record.retailer_posts++;});
  try {
   await page.goto('http://127.0.0.1:8088/products/'+product.id);
   await expect(page.getByRole('heading',{level:1,name:product.title})).toBeVisible();
   await expect(page.getByRole('heading',{name:'Price history',exact:true})).toBeVisible();
   await expect(page.locator('.retailer-price-table tbody tr')).toHaveCount(product.offers.length);
   for(const offer of product.offers) await expect(page.locator('.retailer-price-table a').filter({hasText:offer.retailer}).first()).toHaveAttribute('href',offer.source_url);
   await page.screenshot({path:root+`/real-detail-${name}.png`,fullPage:true});
   await page.getByRole('button',{name:'Add to comparison',exact:true}).click();
   const alternative=page.locator('.alternatives .product-card').first();
   await expect(alternative).toBeVisible();
   await alternative.getByRole('button',{name:'Add to compare',exact:true}).click();
   await page.locator('.nav-compare').click();
   await expect(page.getByRole('heading',{name:'Compare your shortlist'})).toBeVisible();
   await expect(page.locator('.comparison-table thead th')).toHaveCount(3);
   record.horizontal_overflow=await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1);
   await page.screenshot({path:root+`/real-comparison-${name}.png`,fullPage:true});
   await page.locator('.comparison-table thead button').first().click();
   await expect(page.locator('.comparison-table thead th')).toHaveCount(2);
   record.passed=record.retailer_posts===0 && record.errors.length===0 && !record.horizontal_overflow;
  } catch(e) {record.passed=false;record.error=e.message;}
  results.push(record);
  await context.close();
 }
} finally {await browser.close();}
await writeFile(root+'/real-comparison.json',JSON.stringify(results,null,2)+'\n');
console.log(JSON.stringify(results));
if(results.some(r=>!r.passed)) process.exitCode=1;
