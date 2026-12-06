import { Scale, ChevronRight } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { date, label, money, useApi } from "./api";
import { DataNotice, ProductCard, Status } from "./components";
import { RetailerOffers } from "./RetailerOffers";
import type { Selection } from "./components";
import type { History, Product, Recommendation } from "./types";

export function ProductPage(selection: Selection) {
  const { id } = useParams();
  const { data: product, error } = useApi<Product>(`/products/${id}`);
  const history = useApi<History>(`/products/${id}/price-history`);
  const alternatives = useApi<Recommendation[]>(`/products/${id}/alternatives`);
  if (!product) return <Status error={error} />;
  return (
    <section className="product-page">
      <div className="breadcrumbs">
        <Link to="/search">Catalog</Link>
        <ChevronRight size={12} />
        {product.brand}
      </div>
      <DataNotice mode={product.is_demo ? "demo" : "live"} />
      <h1>{product.title}</h1>
      <p className="muted">
        {product.model_number || "Model number unavailable"} ·{" "}
        {label(product.category)} · {product.condition}
      </p>
      <button
        className="secondary-button"
        aria-pressed={selection.selected.includes(product.id)}
        onClick={() => selection.toggle(product.id)}
      >
        <Scale size={17} />
        {selection.selected.includes(product.id)
          ? "Remove from comparison"
          : "Add to comparison"}
      </button>
      <div className="detail-grid">
        <section>
          <h2>Reference listing specifications</h2>
          <dl className="spec-table">
            {Object.entries(product.specs)
              .filter(([, value]) => value !== null)
              .map(([key, value]) => (
                <div key={key}>
                  <dt>{label(key)}</dt>
                  <dd>{String(value)}</dd>
                </div>
              ))}
          </dl>
          <p className="small muted">
            Unlisted attributes are unknown. Do not assume that missing
            specifications match.
          </p>
        </section>
        <RetailerOffers product={product} />
      </div>
      <section className="history">
        <h2>Price history</h2>
        {history.error ? (
          <p role="alert">{history.error}</p>
        ) : !history.data ? (
          <Status />
        ) : !history.data.sufficient_history ? (
          <p className="empty-small">{history.data.message}</p>
        ) : (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Observed</th>
                  <th>Source</th>
                  <th>Price</th>
                </tr>
              </thead>
              <tbody>
                {history.data.observations.map((o, i) => (
                  <tr key={`${o.listing_id}-${i}`}>
                    <td>{date(o.observed_at)}</td>
                    <td>{o.retailer_id}</td>
                    <td>{money(o.price, o.currency)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      <section className="alternatives">
        <h2>Compare with alternatives</h2>
        {alternatives.error ? (
          <p role="alert">{alternatives.error}</p>
        ) : !alternatives.data ? (
          <Status />
        ) : alternatives.data.length ? (
          alternatives.data.map((a) => (
            <ProductCard
              key={a.product.id}
              product={a.product}
              recommendation={a}
              {...selection}
            />
          ))
        ) : (
          <p>No supported alternatives in the catalog yet.</p>
        )}
      </section>
    </section>
  );
}
