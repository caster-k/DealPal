import { useEffect, useState } from "react";
import { ArrowRight, Scale } from "lucide-react";
import { Link } from "react-router-dom";
import { api, date, label, money } from "./api";
import { DataNotice, Status } from "./components";
import type { Selection } from "./components";
import type { Product } from "./types";

export function ComparePage({ selected, toggle }: Selection) {
  const [state, setState] = useState<{
    key: string;
    products?: Product[];
    error?: string;
  }>({ key: "" });
  const key = selected.join(",");
  useEffect(() => {
    const controller = new AbortController();
    Promise.all(
      key
        .split(",")
        .filter(Boolean)
        .map((id) => api<Product>(`/products/${id}`, controller.signal)),
    )
      .then((products) => setState({ key, products }))
      .catch((e: Error) => {
        if (!controller.signal.aborted) setState({ key, error: e.message });
      });
    return () => controller.abort();
  }, [key]);
  if (!selected.length)
    return (
      <section className="empty">
        <Scale size={36} />
        <h1>Put your options side by side</h1>
        <p>
          Add up to four products from search results to compare their
          specifications and prices.
        </p>
        <Link to="/search">
          Find products <ArrowRight size={16} />
        </Link>
      </section>
    );
  if (state.key !== key || !state.products)
    return <Status error={state.key === key ? state.error : undefined} />;
  const products = state.products;
  const keys = Array.from(
    new Set(
      products.flatMap((p) =>
        Object.keys(p.specs).filter((k) => p.specs[k] !== null),
      ),
    ),
  );
  return (
    <section className="comparison-page">
      <span className="eyebrow">MAKE AN INFORMED CHOICE</span>
      <h1>Compare your shortlist</h1>
      <p className="muted">
        Each configuration retains its own specifications and source offers.
      </p>
      <DataNotice mode={products.some((p) => p.is_demo) ? "demo" : "live"} />
      {new Set(products.map((p) => p.category)).size > 1 && (
        <p className="notice">
          You selected different categories. Their attributes may not be
          directly comparable.
        </p>
      )}
      <div className="table-scroll">
        <table className="comparison-table">
          <thead>
            <tr>
              <th>Product</th>
              {products.map((p) => (
                <th key={p.id}>
                  <Link to={`/products/${p.id}`}>{p.title}</Link>
                  <button
                    aria-label={`Remove ${p.title}`}
                    onClick={() => toggle(p.id)}
                  >
                    Remove
                  </button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            <tr>
              <th>Lowest reported in-stock price</th>
              {products.map((p) => (
                <td key={p.id}>
                  <strong>{money(p.lowest_price)}</strong>
                  {p.offers.some((o) => o.quality === "web_snapshot") && (
                    <p className="small">
                      Web snapshot · confirm current price and stock
                    </p>
                  )}
                </td>
              ))}
            </tr>
            <tr>
              <th>Condition</th>
              {products.map((p) => (
                <td key={p.id}>{p.condition}</td>
              ))}
            </tr>
            {keys.map((k) => (
              <tr
                key={k}
                className={
                  new Set(products.map((p) => String(p.specs[k] ?? "Unknown")))
                    .size > 1
                    ? "difference-row"
                    : ""
                }
              >
                <th>{label(k)}</th>
                {products.map((p) => (
                  <td key={p.id}>{String(p.specs[k] ?? "Unknown")}</td>
                ))}
              </tr>
            ))}
            <tr>
              <th>Offers & freshness</th>
              {products.map((p) => (
                <td key={p.id}>
                  {p.offers.map((o) => (
                    <p key={o.id}>
                      {o.retailer}
                      <br />
                      <strong>{money(o.price, o.currency)}</strong>
                      <br />
                      {label(o.availability)} · {label(o.freshness)}
                      <br />
                      <small>{date(o.checked_at)}</small>
                    </p>
                  ))}
                  <Link to={`/products/${p.id}`}>View all source details</Link>
                </td>
              ))}
            </tr>
          </tbody>
        </table>
      </div>
      <p className="small muted">
        Tinted rows contain differences. “Unknown” does not mean equivalent.
      </p>
    </section>
  );
}
