# Role-Based Development Prompt: DealPal — AI-Powered Electronic Price Comparison Platform

## Current operating requirement (2026-11-16)

This requirement supersedes earlier preload/scheduling suggestions: keep a new
application database empty, with only the four configured retailer seeds. Do not
search ahead, import product snapshots, prewarm popular queries or run timers.
Only an explicit shopper search may request retailer pages. Display matching
prices with brief available specifications and source links, including power banks
and other electronics. Preserve honest empty/blocked-source states. Provide an
explicit one-time reset for old catalogs, without deleting schema or seed config.
Keep test fixtures isolated from runtime images and production startup.

Assess the owned application for vulnerabilities, test fixes, and document exact
VAPT scope/results and unavailable deployed checks. Prepare GitHub/Compose server
deployment without claiming a public deployment or live retailer verification that
has not been performed. Do not probe retailers in advance unless the user explicitly authorizes a live
verification run. Such authorization was provided for the checks in docs/live-check/.

## 1. Your Role

Act as a **Senior Full-Stack Software Engineer, AI/ML Engineer, Web Scraping Specialist, UI/UX Designer, and Software Architect**.

Your responsibility is to design, develop, test, and document a complete, functional, locally runnable web application named **DealPal**.

Do not merely generate a plan, mockup, or demonstration. Inspect the existing workspace, make implementation decisions, write the actual code, run the application, test the functionality, and fix errors wherever possible.

Work incrementally and maintain a clean, understandable, production-minded codebase suitable for a university capstone project.

---

## 2. Project Overview

**Project name:** DealPal

**Project type:** AI-powered electronic product price comparison and recommendation platform.

**Core objective:** Help users find the lowest prices for electronic products across multiple e-commerce websites while discovering comparable alternatives from other brands.

Electronic products supported initially should include:

- Laptops
- Smartphones
- Tablets
- Earbuds and headphones
- Power banks
- Computer accessories
- Other electronic products that can be described using structured specifications

The application should be designed primarily for the Nepalese market, supporting prices in Nepalese rupees (NPR), Nepal-relevant retailers, and local product availability wherever reliable data sources are accessible.

## 3. Core User Scenarios

### Scenario A: Exact product price comparison

A user searches for:

`ASUS TUF A15 RTX 3060 16GB RAM 1TB SSD`

The system should:

1. Understand the user's search query.
2. Extract the product brand, product family, GPU, RAM, storage, and any identifiable processor or model information.
3. Search the supported retailer data sources.
4. Collect product listings from multiple websites using compliant scraping, official APIs, or other permitted data sources.
5. Normalize product titles and specifications.
6. Identify listings that represent the same product configuration.
7. Display matching listings ordered from cheapest to most expensive.
8. Show the retailer, product title, price, key specifications, product image when available, source link, and last-checked timestamp.
9. Allow users to open the original retailer listing to verify the price and purchase the product.

**Important:** Do not treat every laptop containing "ASUS TUF A15" as an exact match. Different GPUs, processors, RAM configurations, storage configurations, screen sizes, and model variants can represent substantially different products.

If a listing does not contain sufficient information to confirm an exact match, mark it as a possible match rather than presenting it as a verified exact match.

### Scenario B: AI-powered similar-product discovery

After the user searches for the ASUS TUF A15, the system should also recommend alternative products that offer similar specifications and value.

For example, possible alternatives could include an Acer Nitro V15, Lenovo LOQ, HP Victus, or another gaming laptop.

These are examples, not guaranteed compatible products. Recommendations must be based on actual retrieved product data.

The recommendation engine should compare:

- Processor model and performance class
- GPU model and performance class
- RAM capacity and memory configuration
- Storage capacity and storage type
- Display size, resolution, and refresh rate
- Product condition
- Warranty and seller information, when available
- Price and price difference
- Other category-specific specifications

The system should distinguish between exact specifications and comparable specifications.

For example, a laptop with an RTX 4050 should not automatically be described as having the same GPU as an RTX 3060. It can be recommended as an alternative only when the comparison logic determines that it is relevant, and its actual specifications must remain visible.

Display recommendations with:

- Product name and brand
- Key specifications
- Lowest known price
- Available retailer offers
- Similarity score or clearly explained compatibility rating
- Brief explanation of why it is recommended
- Differences from the original search product

Never invent products, specifications, prices, retailer names, or recommendation results.

### Scenario C: Product specification search

Allow users to search through natural language or structured filters.

Example:

`Gaming laptop, 16GB RAM, RTX 3060 or better, 1TB SSD, budget under NPR 150000`

Extract applicable filters and let users refine results by:

- Minimum and maximum price
- Brand
- Product category
- Processor
- GPU
- RAM
- Storage
- Display characteristics
- Exact-match or similar-product mode

When a query is ambiguous, show the interpreted filters so users can correct them.

---

## 4. Frontend Requirements

### Mandatory frontend initialization

Use Vite with React and TypeScript. Initialize the frontend using this exact command:

```bash
npm create vite@latest my-react-app -- --template react-ts
```

The generated folder may initially be named `my-react-app`, but the application and user-facing branding must be **DealPal**. Keep the repository structure clean and use a sensible final folder name if creating the project inside a parent workspace.

Do not replace React + TypeScript with Next.js, plain HTML, or another frontend framework.

### Frontend technology

Use:

- React
- TypeScript
- Vite
- React Router for routing when multiple pages are needed
- Tailwind CSS or a similarly maintainable styling system
- Lucide React for icons
- A suitable data-fetching library or a small, well-structured API client
- Reusable components and properly typed API responses

Select compatible dependency versions and verify that the project builds successfully.

### Required pages and features

**Home page**

- DealPal wordmark and navigation
- Prominent search bar
- Short, clear explanation of the service
- Product category navigation
- Only the search form and category navigation; keep retailer seeds out of the homepage UI
- No popular-search prefetch, featured-product load or advance retailer requests
- A useful empty state if no product data exists yet

**Search results page**

- Search query and interpreted specifications
- Exact product matches
- Similar-product recommendations in a separate section
- Price sorting
- Filters and result counts
- Loading, empty, error, and partial-results states
- Product cards with price and retailer details

**Product comparison page**

- Product specifications in a structured comparison table
- Prices from different retailers for the same product configuration
- Cheapest verified offer highlighted without hiding other offers
- Links to the original listings
- Similar alternatives and their specification differences
- Last-updated timestamps and price-data freshness indicators

**Product details page**

- Product title and images, when available
- Brand, model, and complete available specifications
- Price history if sufficient historical data exists
- Retailer offers
- Related products and alternatives

**Additional pages where useful**

- About DealPal
- Data sources and methodology
- Privacy policy
- Terms of use
- A basic administration or monitoring interface if needed for development

### Design direction: authentic, polished, and human-designed

The website must **not look like a generic AI-generated landing page or a copied SaaS template**.

Design it as a credible, practical Nepalese price-comparison website that real consumers would want to use.

Use these principles:

1. Establish a consistent visual identity for DealPal, with a distinctive wordmark and restrained color palette.
2. Make product search and price comparison the primary focus.
3. Use a clean, information-dense retail interface rather than oversized marketing sections.
4. Use realistic product cards with aligned prices, specification summaries, retailer labels, and clear actions.
5. Give typography, spacing, borders, shadows, and component dimensions a consistent system.
6. Use product imagery only when it comes from a legitimate source or a clearly identified local placeholder.
7. Use icons purposefully and avoid excessive gradients, glowing effects, glassmorphism, animated backgrounds, and decorative visual noise.
8. Avoid repetitive rounded cards for every single element.
9. Avoid fake testimonials, fake review counts, fabricated savings, made-up retailer logos, and invented product inventory.
10. Make desktop search and comparison efficient while maintaining excellent mobile usability.
11. Ensure keyboard accessibility, visible focus states, semantic HTML, and sufficient contrast.
12. Use thoughtful empty states and error messages instead of filling the interface with fake data.

The final design should feel like a real e-commerce comparison product, not a generic AI dashboard.

### Frontend behavior

- Search must submit a real query to the backend.
- Filters and sorting must affect displayed results.
- Product cards must navigate to functional detail or comparison views.
- Retailer links must open the corresponding source listing.
- Loading states must appear while requests are running.
- Errors must be displayed clearly.
- The frontend must never expose scraping credentials or API secrets.
- Do not leave nonfunctional buttons or fake interactions in the completed implementation.

If live data sources are not configured yet, provide an explicitly labeled development mode with realistic but clearly identified sample data. Never present sample prices as live market prices.

---

## 5. Backend Architecture

Choose a maintainable backend stack. Prefer **Python with FastAPI** because it integrates well with scraping, data processing, and AI-based product matching.

Use a separate backend service rather than implementing scraping inside React.

Suggested backend responsibilities:

- Search query processing
- Product catalog management
- Retailer integrations
- Scraping jobs
- Product normalization
- Exact product matching
- AI-powered alternative discovery
- Price comparison
- Price-history collection
- API validation
- Error handling and logging

Use Pydantic models for API input and output validation.

Design versioned API routes where appropriate.

Suggested endpoints:

```text
GET  /api/v1/health
GET  /api/v1/products/search
GET  /api/v1/products/{product_id}
GET  /api/v1/products/{product_id}/offers
GET  /api/v1/products/{product_id}/alternatives
GET  /api/v1/products/{product_id}/price-history
POST /api/v1/search/live
POST /api/v1/search/interpret
POST /api/v1/admin/scraping-jobs
GET  /api/v1/admin/scraping-jobs/{job_id}
```

Adapt these endpoints to the final architecture. Do not create unnecessary endpoints simply to match this list.

Implement appropriate request validation, pagination, timeouts, logging, and useful error responses.

Do not let ordinary public search requests trigger unlimited, uncontrolled scraping of every retailer.

---

## 6. Web Scraping and Retailer Integration

Design scraping as a modular system with a separate adapter for each supported retailer.

Each adapter should implement a common interface for:

- Retrieving product listings
- Extracting product titles
- Extracting prices and currencies
- Extracting brands and model numbers
- Extracting available specifications
- Extracting product URLs
- Extracting product images when permitted
- Recording retrieval timestamps
- Reporting errors and incomplete extraction

### Scraping rules

1. Inspect the permitted access methods for each retailer.
2. Prefer official APIs, public product feeds, or other authorized sources when available.
3. Respect applicable terms of service, enforce robots.txt rules before fetching any seed or discovered page, and honor rate limits and copyright restrictions. Robots permission alone does not establish permission under a retailer's terms.
4. Do not bypass CAPTCHAs, authentication, paywalls, or anti-bot protections.
5. Use reasonable request timeouts and per-domain concurrency limits.
6. Implement retry handling with backoff for transient failures.
7. Cache results and avoid repeatedly fetching unchanged information.
8. Normalize prices into NPR only when a valid conversion rate and original currency are known.
9. Record the original currency and retrieval time.
10. Clearly identify stale, missing, or unverified information.
11. Keep retailer adapters isolated so one site's HTML changes do not break the entire system.
12. Never claim that all websites have been scraped. Display the actual supported data sources and their retrieval status.

Start with a small number of accessible, permitted sources and demonstrate the entire pipeline before expanding coverage.

Do not invent retailer integrations that have not been implemented or tested.

### Required retailer seed URLs (updated 2026-11-20)

Use these canonical homepages as discovery seeds in `docs/sources.json`:

| Source ID | Retailer | Seed URL |
| --- | --- | --- |
| `hukut` | Hukut | https://hukut.com/ |
| `maxell` | Maxell Computer | https://www.maxell.com.np/ |
| `itti` | ITTI | https://itti.com.np/ |
| `oliz` | Oliz Store | https://www.olizstore.com/ |
| `bigbyte` | Bigbyte IT World | https://bigbyte.com.np/ |
| `mudita` | Mudita Store | https://mudita.com.np/ |
| `nagmani` | Nagmani | https://nagmani.com.np/ |
| `neostore` | NeoStore | https://www.neostore.com.np/ |
| `megatech` | Megatech | https://www.megatech.com.np/ |
| `infotechs` | InfoTechs Nepal | https://infotechsnepal.com.np/ |

The supplied Maxell URL contains advertising parameters (`gad_source`,
`gad_campaignid`, `gbraid`, `gclid`). Store the clean homepage above. Remove known
tracking parameters and fragments from discovered links, but preserve functional
query parameters such as product variants.

Keep homepage `seed_urls` separate from product-page `urls`. The operational manifest
contains exactly the ten requested sources, each with an empty product-page list. Seeds identify discovery starting points; they are
not product listings, retailer partnerships, or proof of a functioning integration.

Required collection behavior:

- Fetch `https://<configured-domain>/robots.txt` first using the same identifiable
  `DealPalBot/0.1` user agent used for content requests. Check every seed and
  discovered URL before fetching it. Enforce applicable user-agent groups,
  merged groups, longest matching Allow/Disallow rules, `*` wildcards and `$` anchors.
- Fail closed on unavailable, redirected, or invalid robots responses, including
  HTTP errors and HTML challenge pages. Record failures; do not assume permission.
- Honor Crawl-delay and Request-rate with sequential requests at least two seconds
  apart, including retries. If the required interval exceeds 60 seconds or cannot
  be interpreted, stop the interactive job rather than shortening the interval.
- Restrict discovery to the exact configured HTTPS host and public IP addresses.
  Do not follow redirects automatically or cross into API/CDN/other subdomains.
- Bound each job to eight content pages (including seeds and failed page attempts),
  two link hops from a seed, and 200 candidates. Each page retains bounded retries,
  a five-second request timeout and a two-megabyte response limit. Skip nofollow,
  cart, checkout, account, login and obvious asset links; prioritize product links.
- Parse only supported product markup. Do not turn homepage/category prices or
  unselected variant ranges into verified offers. Report missing supported data.
  JavaScript-only content may require a separately reviewed adapter; do not bypass
  access protections or invent extracted products.
- Only an explicit `POST /api/v1/search/live` initiates lookup. GET search, filters,
  sorting, homepage visits and health checks never crawl. Discover actual GET search
  forms and query-related links at request time; do not guess retailer endpoints.
- Use one active lookup, up to four concurrent sources, a twenty-second source
  budget checked before waits/while streaming, and per-source cooldowns. Successful
  query checks cache for five minutes and empty checks for thirty seconds, with a
  bounded 128-entry cache. Honor longer retailer Retry-After across different queries.
- Store only matching product observations. Display price, brief supported specs,
  source link, checked time and per-source failure/partial status. General electronics
  may use a short factual description; never claim unknown attributes are verified.
- Disable production bulk collection and remove scheduled collection units. Do not
  import fixtures into runtime. Run one worker/replica until coordination is shared.

Current implementation: all four seeds are enabled for shopper-triggered attempts;
this is not proof of a working live integration or a grant of retailer permission.
Robots must pass on every attempt. Subsequently authorized live tests verified
Maxell laptop and Oliz power-bank prices. Generic parsing uses accessible links and
Product JSON-LD; a scoped Oliz adapter also reads public HTML-embedded product data.
Unresolved variants are rejected, and collection prices are not used as product
offers. Hukut/ITTI did not return products for the tested queries; restricted or
unsupported JavaScript-only paths remain unavailable. Earlier Hukut terms review
recorded public-display restrictions; operators must arrange permitted access or
disable sources whose terms exclude the intended use. No access controls are bypassed.

Test this behavior using deterministic mocked HTTP responses, including blocked
seeds and discovered links, wildcard/query rules, unavailable robots, retry timing,
domain restrictions, tracking deduplication, discovery limits and successful
product ingestion. Do not depend on retailer availability in automated tests.

---

## 7. Product Data Model and Database

Use PostgreSQL as the preferred persistent database.

Use a migration tool such as Alembic and an appropriate Python database layer.

Design normalized tables or equivalent well-structured models for:

- Products
- Product specifications
- Retailers
- Product listings
- Price observations
- Scraping jobs
- Search queries, if useful
- Product matching and recommendation results, if caching is useful

Distinguish between:

**Canonical product:** The normalized identity of a particular product configuration.

**Retailer listing:** A retailer's representation of that product on its website.

**Price observation:** A price captured at a specific point in time.

**Alternative product:** A different product that may offer similar functionality or specifications.

A single canonical product may have multiple retailer listings, and each listing may have multiple historical price observations.

Store relevant provenance, including source URL, retrieval timestamp, matching confidence, and data-quality status.

Use database constraints and indexes where appropriate. Avoid duplicating canonical products simply because different retailers use slightly different titles.

If PostgreSQL is not available in the development environment, document the dependency and provide a convenient local development setup using Docker Compose. Do not silently substitute a temporary in-memory database for the real implementation.

---

## 8. AI-Powered Product Understanding

Implement AI-assisted product parsing and matching as a real component of the system.

Do not treat the presence of an LLM API call as sufficient evidence that the project has a useful AI feature.

### 8.1 Natural-language query interpretation

Shopper regression requirements: support ordinary phrases such as "price in Nepal",
"best phone under 80000" and "cheap laptop" without turning shopping words into
required model tokens. Disclose supported spelling corrections. Never fuzzy-correct
model numbers. Extract capacities before laptop families so "LOQ 16GB RAM" is not
misread as a LOQ 16 model. Match remaining title terms as complete tokens: the
model number "12" must not match the storage capacity "512GB".

Convert a query such as:

`ASUS TUF A15 RTX 3060 16GB RAM 1TB SSD`

into a structured representation similar to:

```json
{
  "category": "laptop",
  "brand": "ASUS",
  "model_family": "TUF A15",
  "gpu": "RTX 3060",
  "ram_gb": 16,
  "storage_gb": 1024,
  "processor": null
}
```

The exact schema may be improved during implementation.

Important requirements:

- Extract only details supported by the query.
- Use `null` for missing or ambiguous specifications.
- Do not invent a processor model when the user has not specified one.
- Distinguish model families from exact model numbers.
- Allow the user to review and correct extracted specifications.

The parser can use deterministic rules for well-defined specifications, with an optional LLM for ambiguous language. Provide a usable fallback if no external AI API key is configured.

### 8.2 Exact product matching

Implement a matching pipeline that combines:

- Brand normalization
- Model and model-number matching
- Specification extraction
- Structured attribute comparisons
- Title similarity
- Optional embedding similarity
- Confidence thresholds

A matching score must not override critical specification mismatches.

For example, two laptops with the same product-family name but different GPUs should not automatically be treated as identical.

Use separate match categories such as:

- Verified exact match
- Likely match
- Possible match
- Incompatible configuration

Make the classification logic understandable and testable.

### 8.3 Similar-product recommendation engine

The system must identify alternatives from other brands or product families.

For a laptop search, compare processor, GPU, RAM, storage, display, price, and other relevant characteristics.

For smartphones, compare processor chipset, RAM, storage, display, camera characteristics, battery, and other available specifications.

For earbuds and power banks, use suitable category-specific attributes rather than applying laptop matching logic to every category.

Implement a hybrid recommendation approach:

1. Retrieve candidate products from the local catalog.
2. Apply category and compatibility filters.
3. Calculate specification-based similarity.
4. Consider price and user-defined priorities.
5. Rank suitable alternatives.
6. Explain the main similarities and differences.
7. Display the original source listings and current known prices.

An LLM may help interpret queries or generate concise explanations, but product eligibility and numerical comparisons must be grounded in structured data.

Do not claim that products have identical performance merely because their names or specifications look similar.

### 8.4 Explainability

Each recommendation should include an explanation such as:

- Same RAM and storage capacity.
- Comparable GPU performance class.
- Different processor generation.
- Lower price than the searched product.
- Display refresh rate differs.
- Important specification unavailable for verification.

Only show explanations supported by the stored data and the implemented comparison logic.

### 8.5 AI reliability and evaluation

Create a small test dataset containing exact matches, near matches, and clear mismatches.

Test:

- Different retailer titles for the same product
- Similar model names with different configurations
- Missing specifications
- Incorrect or conflicting specifications
- Alternatives from different brands
- Ambiguous user queries

Measure useful metrics where appropriate, such as precision of exact-match classification and relevance of the top-ranked alternatives.

Document the limitations of the matching algorithm. Do not invent evaluation results.

---

## 9. Search Ranking and Price Comparison

For exact product results:

- Group offers by canonical product identity.
- Sort offers by normalized price in ascending order.
- Make currency, product condition, and listing status visible.
- Handle unavailable prices and out-of-stock products separately.
- Avoid comparing refurbished products directly with new products without clearly labeling their condition.
- Avoid ranking different configurations as equivalent merely because their titles are similar.

For similar products:

- Rank by relevance to the user's requirements.
- Consider hard constraints such as minimum RAM, GPU requirement, and maximum budget.
- Allow price and specification priorities to influence ranking.
- Explain why each recommendation appears.

If the requested product cannot be found, show similar verified products rather than fabricated exact matches.

---

## 10. Price History and Data Freshness

Store price observations with timestamps so the system can eventually show historical price trends.

Implement price history only when sufficient observations exist.

Do not fabricate historical prices to make a chart look complete.

For newly discovered products, show a clear message when historical data is not yet available.

Display:

- Last checked time
- Data source
- Price currency
- Availability when known
- Whether the price is current, stale, or unverified

Record history only as a consequence of shopper-requested checks. Do not schedule scraping.

---

## 11. Security and Reliability

Implement sensible baseline security practices:

- Keep API keys in environment variables.
- Provide a `.env.example` without real credentials.
- Validate incoming request data.
- Use safe HTTP request handling.
- Apply timeouts and bounded retries.
- Protect administrative scraping endpoints.
- Avoid exposing internal errors and secrets to the frontend.
- Prevent arbitrary user-submitted URLs from becoming unrestricted server-side fetch requests.
- Restrict scraping to configured retailer domains.
- Add appropriate logging and error handling.
- Avoid collecting unnecessary personal information.

Document any functionality that requires credentials or external services.

---

## 12. Testing Requirements

Add meaningful automated tests.

### Backend tests

Test:

- Product specification parsing
- Product normalization
- Exact product matching
- Near-match classification
- Alternative ranking
- Price sorting
- Currency handling
- API validation
- Scraper parsing using saved HTML fixtures
- Missing and malformed product data

### Frontend tests

Test important interactions such as:

- Search submission
- Displaying API results
- Price sorting
- Specification filters
- Alternative recommendations
- Loading and error states

Use mocked retailer responses for deterministic tests. Automated tests should not depend on live retailer websites.

Run the available tests and fix failures before declaring completion.

---

## 13. Suggested Repository Structure

Adapt the structure to the existing workspace rather than overwriting unrelated files.

A possible layout is:

```text
dealpal/
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── features/
│   │   ├── hooks/
│   │   ├── services/
│   │   ├── types/
│   │   └── utils/
│   ├── public/
│   ├── package.json
│   └── vite.config.ts
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── scrapers/
│   │   ├── matching/
│   │   └── main.py
│   ├── tests/
│   └── requirements.txt
├── database/
│   └── migrations/
├── docs/
│   ├── architecture.md
│   ├── database_schema.md
│   ├── ai_matching.md
│   └── data_sources.md
├── docker-compose.yml
├── .env.example
├── .gitignore
└── README.md
```

Keep configuration, business logic, scraping, matching, API routes, and presentation separate.

---

## 14. Implementation Phases

Complete the project in the following order.

### Phase 1: Workspace inspection and setup

- Inspect the current directory, Git status, and existing files.
- Preserve useful existing work.
- Confirm Node.js, npm, Python, and Docker availability.
- Initialize the React + TypeScript frontend using the required Vite command.
- Set up the backend and configuration.
- Document missing dependencies.

### Phase 2: Frontend foundation

- Establish the DealPal visual identity.
- Implement responsive navigation, search, results, filters, product cards, and comparison layouts.
- Use typed API interfaces.
- Make all visible controls functional.
- Build the frontend.

### Phase 3: Backend and database

- Implement the FastAPI application.
- Define the product, retailer, listing, and price-history models.
- Add migrations and API schemas.
- Integrate the frontend with the backend.
- Implement health checks and error handling.

### Phase 4: Scraping pipeline

- Implement the common retailer adapter interface.
- Configure exactly the ten required homepage seeds above, without preselected products.
- Implement bounded discovery with mandatory robots enforcement before content requests.
- Choose accessible and permitted data sources.
- Build and test the first working adapter.
- Normalize scraped products and save offers.
- Add timeouts, caching, and job monitoring.
- Add further adapters only after the initial pipeline works reliably.

### Phase 5: Product matching and AI

- Implement natural-language query interpretation.
- Normalize brand, model, and specification data.
- Implement exact-match classification.
- Implement similar-product retrieval and ranking.
- Add recommendation explanations.
- Test with positive, negative, and ambiguous examples.

### Phase 6: End-to-end integration

Verify the complete flow:

1. User searches for a product.
2. The backend interprets the query.
3. The system retrieves available product data.
4. The matching engine identifies exact products.
5. The application groups retailer offers for each exact product.
6. The results are sorted by price.
7. The recommendation engine identifies similar alternatives.
8. The frontend displays both groups with their specifications, prices, source links, and confidence indicators.

### Phase 7: Testing and documentation

- Run backend tests.
- Run frontend tests.
- Run production builds.
- Fix integration and type errors.
- Document setup, environment variables, database migrations, data-source limitations, and test commands.
- Provide a concise architecture explanation suitable for a capstone demonstration.

---

## 15. Development Rules

Follow these rules throughout the project:

1. **Implement real functionality.** Do not stop after generating frontend screens.
2. **Do not fabricate live data.** Label development fixtures clearly.
3. **Do not fake AI.** Implement testable matching and recommendation logic, with clearly documented fallbacks.
4. **Do not scrape indiscriminately.** Use configured, permitted sources and reasonable request limits.
5. **Do not overengineer.** Build the smallest reliable end-to-end system first.
6. **Do not silently ignore errors.** Investigate and fix them or document the blocker.
7. **Do not overwrite unrelated files.** Inspect before changing the workspace.
8. **Do not hardcode secrets.**
9. **Do not claim a test passed unless it was run successfully.**
10. **Keep the code maintainable.** Use descriptive names, type annotations, reusable modules, and comments where they clarify non-obvious logic.
11. **Keep the interface honest.** Clearly distinguish verified exact matches, possible matches, recommendations, and unavailable data.
12. **Make reasonable decisions autonomously.** Ask questions only when a missing decision blocks meaningful implementation.

## 16. Definition of Done

The first complete milestone is achieved when:

- The DealPal React + TypeScript frontend builds successfully.
- The FastAPI backend starts successfully.
- The database schema and migrations are documented and usable.
- A fresh deployment has zero product rows and never fetches retailer pages before search.
- A user can submit a product query and receive available prices/specifications or honest source statuses.
- Multiple retailer offers can be grouped under the same canonical product.
- Exact offers can be sorted by price.
- Similar products can be recommended using actual stored specifications.
- Recommendation explanations reflect real specification differences.
- Missing or unavailable data is handled honestly.
- Tests cover core matching, sorting, and recommendation behavior.
- The ten requested retailer seeds are configured, and offline tests prove robots enforcement and bounded discovery. Unavailable or unverified retailer checks remain clearly labeled.
- The README explains how to run the application locally.
- All incomplete integrations and external-service requirements are documented.

If live retailer access is not available, complete and test the architecture using explicitly labeled fixtures, then explain exactly what is needed to activate real data collection.

## 17. Final Instructions

Start by inspecting the overall existing workspace. Extend the existing React,
FastAPI, PostgreSQL and collection architecture in manageable phases. Use the
frontend initialization command above only when creating a missing frontend;
do not reinitialize or overwrite the existing application for seed configuration changes.

Do not respond with only a proposed architecture or a long implementation plan. Proceed to create the actual files and working code, run the relevant commands, verify the results, and resolve errors.

At the end, report:

- What has actually been implemented
- The final project directory structure
- Commands to start the frontend, backend, and database
- Tests and builds that were actually run
- Which retailer sources work and which remain unconfigured
- How exact matching and AI-based alternative recommendations work
- Any remaining blockers or limitations

The goal is a functional, well-designed, academically defensible **DealPal AI-powered electronic product comparison platform**, not merely a visual prototype.

## Branding update

Use DealPal consistently in the UI and active code identifiers. Include the custom
D/lightning vector logo in the header, footer and favicon. Do not display the
retailer-seed configuration section on the homepage. Preserve existing database
connections via private environment overrides when changing default names.


## Search reliability and local lifecycle

Implement model-identity matching independently of specification words, conservative
variant-aware URL identity, and explicit extraction evidence. Never substitute a
CPU model word for a laptop family or classify a built-in keyboard as the sold item.
Source failures must retain safe stage/reason diagnostics. ITTI may be read from
public server-rendered data; Oliz named variants retain their own prices and
configuration identity on the original public retailer URL. No private endpoints,
robots bypass or ahead-of-search crawling is allowed.

After a user submits a query, show already observed matches with timestamps while
the bounded live refresh runs. Ignore stale responses after navigation. Refinement
chips use only actual observed specs, and alternatives remain separately labelled.
Keep cards compact; full retailer titles and offer details may be expanded.

`./run.sh` runs attached by default. Ctrl+C stops the selected Compose stack and
preserves its volumes. `--detach` is an explicit opt-in for background operation.
Production is selected only with `--production` and is not part of local audits.

See `docs/search-improvements/README.md` for implementation evidence and remaining
retailer limitations. Existing baseline audits must not be overwritten.
