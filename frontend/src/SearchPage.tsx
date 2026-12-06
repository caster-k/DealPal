import { useState, type FormEvent } from "react";
import { ChevronRight, SlidersHorizontal } from "lucide-react";
import { Link, useSearchParams } from "react-router-dom";
import { label, useSearchResults } from "./api";
import {
  categories,
  DataNotice,
  ProductCard,
  SearchBox,
  Status,
} from "./components";
import type { Selection } from "./components";
import type { Interpretation } from "./types";

function Filters({
  interpreted,
  params,
  onApply,
}: {
  interpreted: Interpretation;
  params: URLSearchParams;
  onApply: (params: URLSearchParams) => void;
}) {
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const next = new URLSearchParams(params);
    new FormData(event.currentTarget).forEach((value, key) =>
      value ? next.set(key, String(value)) : next.delete(key),
    );
    next.delete("page");
    onApply(next);
  }
  const initial = (key: string) =>
    params.get(key) ?? String(interpreted[key] ?? "");
  return (
    <aside className="filters">
      <h2>
        <SlidersHorizontal size={17} /> Refine your search
      </h2>
      <form
        key={params.toString() + JSON.stringify(interpreted)}
        onSubmit={submit}
      >
        <label>
          Category
          <select name="category" defaultValue={initial("category")}>
            <option value="">All categories</option>
            {categories.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
        </label>
        <div className="filter-pair">
          <label>
            Min price (NPR)
            <input
              type="number"
              min="0"
              name="min_price"
              defaultValue={initial("min_price")}
              placeholder="Any"
            />
          </label>
          <label>
            Max price (NPR)
            <input
              type="number"
              min="0"
              name="max_price"
              defaultValue={initial("max_price")}
              placeholder="Any"
            />
          </label>
        </div>
        <label>
          Brand
          <input
            name="brand"
            defaultValue={initial("brand")}
            placeholder="Any brand"
          />
        </label>
        <label>
          Processor
          <input
            name="processor"
            defaultValue={initial("processor")}
            placeholder="e.g. RYZEN 7 6800H"
          />
        </label>
        <label>
          GPU
          <input
            name="gpu"
            defaultValue={initial("gpu")}
            placeholder="e.g. RTX 3060"
          />
        </label>
        <div className="filter-pair">
          <label>
            RAM (GB)
            <input
              name="ram_gb"
              type="number"
              min="1"
              max="2048"
              defaultValue={initial("ram_gb")}
            />
          </label>
          <label>
            Storage (GB)
            <input
              name="storage_gb"
              type="number"
              min="1"
              max="65536"
              defaultValue={initial("storage_gb")}
            />
          </label>
        </div>
        <div className="filter-pair">
          <label>
            Display (inches)
            <input
              name="display_inches"
              type="number"
              step="0.1"
              min="1"
              max="100"
              defaultValue={initial("display_inches")}
            />
          </label>
          <label>
            Refresh (Hz)
            <input
              name="refresh_hz"
              type="number"
              min="1"
              max="1000"
              defaultValue={initial("refresh_hz")}
            />
          </label>
        </div>
        <label>
          Condition
          <select name="condition" defaultValue={initial("condition")}>
            <option value="">Any condition</option>
            <option value="new">New</option>
            <option value="used">Used</option>
            <option value="refurbished">Refurbished</option>
          </select>
        </label>
        <label>
          Show
          <select name="mode" defaultValue={params.get("mode") || "all"}>
            <option value="all">Matches and alternatives</option>
            <option value="exact">Matching products only</option>
            <option value="similar">Alternatives only</option>
          </select>
        </label>
        <label>
          Recommendation priority
          <select
            name="priority"
            defaultValue={params.get("priority") || "specs"}
          >
            <option value="specs">Specifications</option>
            <option value="price">Price within budget</option>
          </select>
        </label>
        <button className="primary-button" type="submit">
          Apply filters
        </button>
        <Link
          className="reset-link"
          to={`/search?${new URLSearchParams({ q: params.get("q") || "" })}`}
        >
          Reset added filters
        </Link>
        <p className="small muted">
          To remove a requirement extracted from your words, edit the search
          query. Capacities act as minimums for alternatives.
        </p>
      </form>
    </aside>
  );
}

export function SearchPage(selection: Selection) {
  const [params, setParams] = useSearchParams();
  const [retryKey, setRetryKey] = useState(0);
  const { data, error, lookup, lookupError, checking, refreshing } = useSearchResults(params.toString(), retryKey);
  const query = params.get("q") || "";
  const correction = query.replace(/\b(lenvo|assus|acerr|macbok)\b/gi, (word) => ({
    lenvo: "Lenovo", assus: "ASUS", acerr: "Acer", macbok: "MacBook",
  })[word.toLowerCase()] || word);
  const refinements = (["ram_gb", "storage_gb"] as const).flatMap((field) =>
    [...new Set((data?.results || []).map((product) => product.specs[field]))]
      .filter((value): value is number => typeof value === "number" && Number.isFinite(value) && value > 0)
      .sort((left, right) => left - right)
      .filter((value) => String(value) !== String(params.get(field) ?? data?.interpreted[field] ?? ""))
      .slice(0, 6)
      .map((value) => ({ field, value })),
  );
  const availableSources = lookup?.sources.filter((source) => source.imported > 0).length || 0;
  return (
    <div className="search-page">
      <div className="breadcrumbs">
        <Link to="/">Home</Link>
        <ChevronRight size={12} /> Search
      </div>
      <SearchBox initial={params.get("q") || ""} />
      <div className="search-layout">
        <Filters
          interpreted={data?.interpreted || {}}
          params={params}
          onApply={setParams}
        />
        <section className="results">
          {checking && <p role="status">Checking retailer websites for your product. This may take a little while…{data?.results.length ? " Results update as retailers finish; check each offer’s timestamp." : ""}</p>}
          {!checking && refreshing && data && <p role="status">Updating the results after the retailer check…</p>}
          {lookupError && <p role="alert" className="notice">{lookupError} Results may include earlier observations or completed retailers; check their timestamps.</p>}
          {data && error && <p role="alert" className="notice">{error} The observations below could not be refreshed.</p>}
          {query && <button className="secondary-button" disabled={checking || refreshing} onClick={() => setRetryKey((key) => key + 1)}>Check retailers again</button>}
          {correction !== query && <p className="notice">Did you mean <button className="secondary-button" disabled={checking} onClick={() => setParams(new URLSearchParams({ q: correction }))}>{correction}</button>? Your current query has not been changed.</p>}
          {lookup && lookup.status !== "idle" && (
            <div className="notice" aria-label="Retailer check status">
              <p>{lookup.status === "busy" || lookup.status === "waiting" ? lookup.message : lookup.cache_hit && availableSources > 0
                ? "Recent retailer observations reused; check their timestamps."
                : availableSources ? `${availableSources} of ${lookup.sources.length} retailers supplied listings. Review configurations below.`
                : data?.total ? `No fresh listings were collected. Showing ${data.total} matching configurations from earlier observations; check their timestamps.`
                : "No matching listings found in the pages checked. See retailer details for access and coverage limits."}</p>
              {!!lookup.sources.length && <details open={lookup.sources.length === 1}>
                <summary>Retailer check details</summary>
                <ul>{lookup.sources.map((source) => (
                  <li key={source.id}><strong>{source.name}</strong>: {source.message}</li>
                ))}</ul>
              </details>}
            </div>
          )}
          {!data ? (
            <Status error={error} />
          ) : (
            <>
              <DataNotice mode={data.data_mode} />
              <div className="interpretation">
                <strong>We understood</strong>
                <div>
                  {Object.entries(data.interpreted)
                    .filter(
                      ([k, v]) =>
                        v !== null &&
                        v !== false &&
                        !(Array.isArray(v) && v.length === 0) &&
                        !["warnings", "gpu_or_better"].includes(k),
                    )
                    .map(([k, v]) => (
                      <span key={k}>
                        {label(k)}: <b>{String(v)}</b>
                      </span>
                    ))}
                </div>
                <p className="small muted">
                  Review these requirements and correct them in the filters or
                  search box.
                </p>
              </div>
              {data.warnings.map((w) => (
                <p className="notice" role="status" key={w}>
                  {w}
                </p>
              ))}
              {!!data.results.length && data.results.every((p) => p.offers.length > 0 && p.offers.every((o) => o.availability === "out_of_stock")) && (
                <p className="notice" role="status">All matching listings on this page are marked out of stock. Check retailer availability or review the alternatives below for other configurations.</p>
              )}
              {!data.total && data.interpreted.max_price != null && !checking && !refreshing && (
                <p className="notice">No verified available price meets your budget and specifications. Out-of-stock prices and over-budget listings are excluded; increase the maximum price to explore more options.</p>
              )}
              {!!refinements.length && <div className="notice" aria-label="Refine observed configurations">
                <p>Refine using specifications found on this page:</p>
                {refinements.map(({ field, value }) => <button
                  key={`${field}-${value}`} className="secondary-button"
                  onClick={() => {
                    const next = new URLSearchParams(params);
                    next.set(field, String(value));
                    next.delete("page");
                    setParams(next);
                  }}
                >{value}GB {field === "ram_gb" ? "RAM" : "storage"}</button>)}
              </div>}
              <div className="results-toolbar">
                <h1>
                  {!data.total && (checking || refreshing)
                    ? "Checking for matching configurations…"
                    : !data.total && lookupError
                    ? "Retailer check incomplete"
                    : params.get("mode") === "similar"
                    ? "Similar products"
                    : `${data.total} matching configurations`}
                </h1>
                <label>
                  Sort by{" "}
                  <select
                    aria-label="Sort by price"
                    value={params.get("sort") || "price_asc"}
                    onChange={(e) => {
                      const next = new URLSearchParams(params);
                      next.set("sort", e.target.value);
                      next.delete("page");
                      setParams(next);
                    }}
                  >
                    <option value="price_asc">Price: low to high</option>
                    <option value="price_desc">Price: high to low</option>
                  </select>
                </label>
              </div>
              {params.get("mode") !== "similar" && (
                <>
                  {data.results.map((p) => (
                    <ProductCard key={p.id} product={p} {...selection} />
                  ))}
                  {!data.results.length && (checking || refreshing
                    ? <p className="empty-small">No previous matching observations to show yet. The current check is still in progress.</p>
                    : lookupError
                    ? <p className="empty-small">No previous matching observations are available. Retry the retailer check to look for this product.</p>
                    : data.alternatives.length > 0 && params.get("mode") !== "exact"
                    ? <p className="empty-small">No exact configuration found. Related configurations are shown below with their differences.</p>
                    : <Status empty />)}
                  {!data.total && !checking && !refreshing && !lookupError && data.model_query && (
                    <div className="notice">
                      <p>No listing with all your requested specifications was verified. You can check other configurations of this model.</p>
                      <button className="secondary-button" onClick={() => setParams(new URLSearchParams({ q: data.model_query! }))}>
                        Search {data.model_query} without specifications
                      </button>
                    </div>
                  )}
                  {data.total > data.page_size && (
                    <nav className="pagination" aria-label="Results pages">
                      <button
                        disabled={data.page === 1}
                        onClick={() => {
                          const next = new URLSearchParams(params);
                          next.set("page", String(data.page - 1));
                          setParams(next);
                        }}
                      >
                        Previous
                      </button>
                      <span>
                        Page {data.page} of{" "}
                        {Math.ceil(data.total / data.page_size)}
                      </span>
                      <button
                        disabled={data.page * data.page_size >= data.total}
                        onClick={() => {
                          const next = new URLSearchParams(params);
                          next.set("page", String(data.page + 1));
                          setParams(next);
                        }}
                      >
                        Next
                      </button>
                    </nav>
                  )}
                </>
              )}
              {params.get("mode") !== "exact" && (
                <section className="alternatives">
                  <span className="eyebrow">ANOTHER WAY TO UPGRADE</span>
                  <h2>Similar products, visible differences</h2>
                  <p className="muted">
                    Phone and tablet alternatives must share a processor family, meet
                    memory requirements, and have a comparable screen size and listed price.
                    Other categories use available specifications and your filters.
                  </p>
                  {data.recommendation_reference && (
                    <p className="small muted">
                      Unstated specifications use{" "}
                      <Link
                        to={`/products/${data.recommendation_reference.id}`}
                      >
                        {data.recommendation_reference.title}
                      </Link>{" "}
                      as the reference.
                    </p>
                  )}
                  {data.alternatives.map((a) => (
                    <ProductCard
                      key={a.product.id}
                      product={a.product}
                      recommendation={a}
                      {...selection}
                    />
                  ))}
                  {!data.alternatives.length && !checking && !refreshing && (
                    <p className="empty-small">
                      No supported alternatives meet these requirements in the current catalog.
                    </p>
                  )}
                </section>
              )}
            </>
          )}
        </section>
      </div>
    </div>
  );
}
