import { ExternalLink } from "lucide-react";
import { date, label, money } from "./api";
import type { Product } from "./types";

export function RetailerOffers({ product }: { product: Product }) {
  return (
    <section className="retailer-prices" aria-label={`Retailer prices for ${product.title}`}>
      <h3>Prices by retailer</h3>
      {product.comparison_notes?.map((note) => <p className="small muted" key={note}>{note}</p>)}
      <div className="table-scroll">
        <table className="retailer-price-table">
          <thead><tr><th>Retailer / original listing</th><th>Listed price</th><th>Stock & source</th></tr></thead>
          <tbody>
            {product.offers.map((offer) => (
              <tr key={offer.id}>
                <td>
                  {offer.is_demo ? <strong>{offer.retailer} (sample)</strong> : (
                    <a href={offer.source_url} target="_blank" rel="noopener noreferrer">
                      {offer.retailer} <ExternalLink size={13} aria-hidden="true" />
                    </a>
                  )}
                  <span className="retailer-url">{offer.source_url}</span>
                  {offer.source_note?.includes("WARNING:") && <p className="listing-warning">Specification conflict — verify this listing</p>}
                  <details>
                    <summary>Listing details</summary>
                    <p>{offer.configuration_title || product.title}</p>
                    <p>{offer.warranty || "Warranty unconfirmed"}</p>
                    {offer.source_note && <p>{offer.source_note}</p>}
                    {offer.source_specs && <dl>
                      {Object.entries(offer.source_specs).filter(([, v]) => v !== null).map(([key, value]) => (
                        <div key={key}><dt>{label(key)}</dt><dd>{String(value)}</dd></div>
                      ))}
                    </dl>}
                  </details>
                </td>
                <td><strong>{money(offer.price, offer.currency)}</strong></td>
                <td>
                  <strong>{offer.availability === "unknown" ? "Stock unconfirmed" : offer.availability === "in_stock" ? "In stock (listed)" : "Out of stock"}</strong>
                  <span>{offer.quality === "web_snapshot" ? "Cached page · confirm current price and stock" : label(offer.freshness)}</span>
                  <span>{offer.quality === "web_snapshot" ? "Recorded" : "Checked"} {date(offer.checked_at)}</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="small muted">Prices exclude any unreported delivery charges. Open each listing to confirm the selected variant and final total.</p>
    </section>
  );
}
