import type { FormEvent } from "react";
import {
  ArrowRight,
  Check,
  Headphones,
  Laptop,
  Mouse,
  Search,
  Smartphone,
  Tablet,
  BatteryCharging,
  Scale,
} from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { date, label, money } from "./api";
import type { Product, Recommendation } from "./types";
import { RetailerOffers } from "./RetailerOffers";

export const categories = [
  { id: "laptop", name: "Laptops", icon: Laptop },
  { id: "smartphone", name: "Smartphones", icon: Smartphone },
  { id: "tablet", name: "Tablets", icon: Tablet },
  { id: "headphones", name: "Audio", icon: Headphones },
  { id: "power_bank", name: "Power banks", icon: BatteryCharging },
  { id: "accessory", name: "Accessories", icon: Mouse },
  { id: "electronics", name: "Other electronics", icon: Scale },
];

export function SearchBox({ initial = "" }: { initial?: string }) {
  const navigate = useNavigate();
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const query = String(
      new FormData(event.currentTarget).get("q") || "",
    ).trim();
    navigate(`/search?${new URLSearchParams({ q: query })}`);
  }
  return (
    <form className="search-box" onSubmit={submit} role="search">
      <Search size={21} aria-hidden="true" />
      <label className="sr-only" htmlFor="main-search">
        Search electronics
      </label>
      <input
        key={initial}
        id="main-search"
        name="q"
        defaultValue={initial}
        maxLength={150}
        minLength={2}
        required
        placeholder="enter product"
      />
      <button type="submit">
        Search <ArrowRight size={17} aria-hidden="true" />
      </button>
    </form>
  );
}

export function Status({
  error,
  empty = false,
}: {
  error?: string;
  empty?: boolean;
}) {
  if (error)
    return (
      <div className="notice error" role="alert">
        <strong>We couldn’t load the catalog.</strong>
        <p>{error}</p>
        <button onClick={() => window.location.reload()}>Try again</button>
      </div>
    );
  if (empty)
    return (
      <div className="empty">
        <Search size={32} aria-hidden="true" />
        <h2>No matching products yet</h2>
        <p>
          No accessible matching listing was found. This does not mean the product
          is unavailable at retailers. Check the retailer statuses above or try a
          more specific product name.
        </p>
        <Link to="/search">
          Browse the catalog <ArrowRight size={15} />
        </Link>
      </div>
    );
  return (
    <div className="loading" role="status">
      <span className="spinner" /> Checking the local catalog…
    </div>
  );
}

export function DataNotice({ mode }: { mode: string }) {
  return mode === "demo" ? (
    <div className="demo-notice">
      <strong>Development sample catalog</strong>
      <span>
        All products, specification combinations, stores and prices shown are
        test fixtures. They are not live offers.
      </span>
    </div>
  ) : (
    <div className="live-note">
      Prices come from accessible retailer pages checked after a search. Coverage
      varies by store. Check the observation time and confirm specifications,
      stock and final price with the retailer.
    </div>
  );
}

export type Selection = { selected: string[]; toggle: (id: string) => void };

export function ProductCard({
  product,
  selected,
  toggle,
  recommendation,
}: { product: Product; recommendation?: Recommendation } & Selection) {
  const Icon =
    categories.find((c) => c.id === product.category)?.icon || Laptop;
  const primary = product.offers.find(o => o.availability === "in_stock") || product.offers[0];
  const shortTitle = product.title.split(/\s*[([|]\s*|\s+[–—]\s+|\b(?:Intel Core|AMD Ryzen|\d+(?:st|nd|rd|th) Gen)\b/)[0].trim();
  const observed = product.offers.find(
    (o) => o.price !== null && o.currency === "NPR" && o.availability !== "out_of_stock",
  );
  const snapshot = product.offers.some((o) => o.quality === "web_snapshot");
  const priced = product.offers.filter((o) => o.price !== null && o.currency === "NPR");
  const allOutOfStock = product.offers.length > 0 && product.offers.every(o => o.availability === "out_of_stock");
  const soldOutPrice = priced.length && priced.every((o) => o.availability === "out_of_stock")
    ? Math.min(...priced.map((o) => o.price!)) : null;
  const names: Record<string, string> = {
    verified_exact: "Verified configuration",
    likely: "Matches stated specs",
    possible: "Possible match — check specs",
  };
  return (
    <article className="product-card">
      <div className="product-visual" aria-label="Product image unavailable">
        <Icon strokeWidth={1.2} size={61} aria-hidden="true" />
        <span>Image unavailable</span>
      </div>
      <div className="product-info">
        <div className="card-eyebrow">
          <span>{product.brand}</span>
          <span>{product.condition}</span>
          {product.is_demo && <span className="sample-label">Sample</span>}
          {snapshot && <span className="sample-label">Web snapshot</span>}
          {product.category === "accessory" && (
            <span className="sample-label">Accessory · not a device</span>
          )}
        </div>
        <Link className="product-title" to={`/products/${product.id}`} aria-label={product.title}>
          {shortTitle || product.title}
        </Link>
        {recommendation && <div className="match-label possible">Alternative — check differences</div>}
        {!recommendation && product.match && (
          <div className={`match-label ${product.match}`}>
            <Check size={13} aria-hidden="true" />
            {names[product.match] || product.match}
          </div>
        )}
        <div className="spec-tags">
          {Object.entries(product.specs)
            .filter(
              ([key, value]) =>
                value !== null &&
                [
                  "processor",
                  "gpu",
                  "ram_gb",
                  "storage_gb",
                  "capacity_mah",
                  "output_watts",
                  "connection",
                  "display_inches",
                  "accessory_type",
                  "compatible_with",
                ].includes(key),
            )
            .slice(0, 4)
            .map(([key, value]) => (
              <span key={key}>
                {label(key)}: <b>{String(value)}</b>
              </span>
            ))}
        </div>
        <details className="small muted">
          <summary>Full listing and specification evidence</summary>
          <p>{product.title}</p>
          {product.specs.evidence && <p>{String(product.specs.evidence)}</p>}
        </details>
        {product.match_notes?.map((note) => (
          <p className="muted small" key={note}>
            {note}
          </p>
        ))}
        {recommendation && (
          <div className="recommendation">
            <strong>Why this alternative qualifies</strong>
            <p>
              Based on listed specifications. Review the differences; equal performance is not claimed.
            </p>
            <ul>
              {recommendation.reasons.slice(0, 3).map((reason) => (
                <li key={reason}>{reason}</li>
              ))}
            </ul>
            <details>
              <summary>
                View differences ({recommendation.differences.length})
              </summary>
              <ul>
                {recommendation.differences.map((d) => (
                  <li key={d}>{d}</li>
                ))}
              </ul>
            </details>
          </div>
        )}
      </div>
      <div className="card-price">
        <span className="muted small">
          {product.is_demo
            ? "Lowest sample price"
            : allOutOfStock
              ? "Listed price · out of stock"
            : snapshot
              ? "Observed retailer price"
              : product.lowest_price === null && observed
                ? "Listed price · stock unconfirmed"
                : "Lowest known in-stock price"}
        </span>
        <strong>
          {money(product.lowest_price ?? product.lowest_listed_price ?? observed?.price ?? soldOutPrice ?? null)}
        </strong>
        <span className="muted small">
          {product.offers.length} source{" "}
          {product.offers.length === 1 ? "listing" : "listings"}
        </span>
        {primary && (
          <span className="freshness">
            {primary.freshness === "sample"
              ? "Sample observation"
              : primary.freshness === "unverified_snapshot"
                ? "Cached source · confirm price and stock"
                : `Data: ${primary.freshness}`}
          </span>
        )}
        {primary && <span className="small muted">Checked {date(primary.checked_at)}</span>}
        {primary && <a href={primary.source_url} target="_blank" rel="noopener noreferrer">Visit {primary.retailer}</a>}
        <Link className="offer-link" to={`/products/${product.id}`}>
          See offers <ArrowRight size={16} />
        </Link>
        <button
          className={`compare-toggle ${selected.includes(product.id) ? "selected" : ""}`}
          aria-pressed={selected.includes(product.id)}
          onClick={() => toggle(product.id)}
        >
          <Scale size={15} />
          {selected.includes(product.id)
            ? "Added to compare"
            : "Add to compare"}
        </button>
      </div>
      <details className="offer-details">
        <summary>All retailer offers ({product.offers.length})</summary>
        <RetailerOffers product={product} />
      </details>
    </article>
  );
}
