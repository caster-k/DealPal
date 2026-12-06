import { ArrowRight, ChevronRight, ShieldCheck } from "lucide-react";
import { Link } from "react-router-dom";
import { date, useApi } from "./api";
import {
  categories,
  DataNotice,
  SearchBox,
  Status,
} from "./components";
import type { Selection } from "./components";
import type { Sources } from "./types";

export function Home(_selection: Selection) {
  return (
    <>
      <section className="home-hero">
        <div className="eyebrow">ELECTRONICS PRICES IN NEPAL</div>
        <h1>Search a product.<br /><span>Check its price.</span></h1>
        <p>Find your next power bank, phone, laptop or everyday essential.<br className="desktop" /> Compare prices and key specs, then choose where to buy.</p>
        <SearchBox />
        <div className="hero-note"><ShieldCheck size={18} /> Prices, a few specifications, and a link to the retailer.</div>
      </section>
      <nav className="category-nav" aria-label="Product categories">
        {categories.map(({ id, name, icon: Icon }) => (
          <Link key={id} to={`/search?${new URLSearchParams({ q: id === "power_bank" ? "power bank" : name.toLowerCase() })}`}>
            <Icon size={25} strokeWidth={1.5} />{name}<ChevronRight size={14} />
          </Link>
        ))}
      </nav>
    </>
  );
}

export function MethodologyPage() {
  const { data, error } = useApi<Sources>("/sources");
  return (
    <article className="prose">
      <span className="eyebrow">TRANSPARENCY FIRST</span>
      <h1>How DealPal compares</h1>
      <p>
        Price means little without the right configuration. DealPal is a
        Nepal-focused capstone project that compares electronics using
        structured specifications and traceable source records.
      </p>
      <h2>Our data sources</h2>
      {!data ? (
        <Status error={error} />
      ) : (
        <>
          <DataNotice mode={data.data_mode} />
          <p>{data.notice}</p>
          {data.sources.length ? (
            <ul>
              {data.sources.map((s) => (
                <li key={s.id}>
                  <strong>{s.name}</strong> — {s.domain}
                  {s.is_demo && " (saved fixture only)"}
                </li>
              ))}
            </ul>
          ) : (
            <p>No retailers are available yet.</p>
          )}
          {data.jobs.length > 0 && (
            <>
              <h3>Recent collection status</h3>
              <ul>
                {data.jobs.map((j, i) => (
                  <li key={i}>
                    {j.source}: {j.status}; {j.imported} listings
                    {j.finished_at && `, ${date(j.finished_at)}`}
                  </li>
                ))}
              </ul>
            </>
          )}
        </>
      )}
      <h2>Understanding your search</h2>
      <p>
        A deterministic natural-language parser recognizes supported brands,
        product families, processors, GPU names, capacities, displays and
        budgets. Missing information stays unknown. Review the interpretation
        and correct it using filters.
      </p>
      <h2>Matching configurations</h2>
      <p>
        Conflicting critical attributes rule out an exact match. Incomplete
        configurations remain possible matches. Phone and tablet prices can be
        compared by the named model, RAM and storage when known attributes do
        not conflict. Each retailer retains its own specifications; check the
        regional model, color, condition and warranty for each offer. A named
        configuration comparison does not verify every unspecified attribute.
      </p>
      <p>
        Cases, covers, screen guards and keyboard cases are classified as
        accessories, even when their titles mention a phone or tablet. They do
        not appear as cheaper alternatives to devices. Accessory compatibility
        must be checked against the exact device model and selected retailer
        option.
      </p>
      <h2>Explained recommendations</h2>
      <p>
        Phone and tablet alternatives must share the reference processor family,
        have at least its RAM and storage, and have a display within 0.6 inches
        and a listed price between 65% and 150% of its price. These conservative
        checks prevent unrelated devices qualifying through shared storage or
        battery size. Listed attributes rank the eligible choices; differences
        remain visible. Equal performance is not claimed. Other categories use
        available specifications and your filters. A GPU marked “or better”
        currently requires the named GPU.
      </p>
      <h2>Prices and freshness</h2>
      <p>
        We check configured retailers only after you submit a search. There are no
        preloaded products or scheduled checks. Results include available prices
        and brief specifications; robots restrictions and unsupported pages may
        prevent a retailer from returning results.
      </p>
      <p>
        In-stock NPR offers determine the in-stock minimum. Listed-price sorting
        also includes offers with unconfirmed stock, with that status shown.
        Out-of-stock prices stay visible but are excluded from that minimum. Other
        currencies remain in their original units. Observations older than 24
        hours are marked stale. Samples are always labeled samples. Price
        history requires observations of the same listing at two or more different times.
      </p>
      <p>
        Previously requested observations may be shown from the catalog, with
        their checked time. A listed price with unknown stock is shown with that limitation; a price range
        without a selected configuration is not treated as an exact offer.
      </p>
      <h2>Privacy</h2>
      <p>
        No account or tracking analytics is required. A bounded, short-lived lookup cache avoids repeating the same retailer requests. Your
        comparison shortlist exists only in the current page session. Server
        request logs may contain search terms; deployment operators should limit
        retention. Retailer links are subject to the retailer’s privacy policy.
      </p>
      <h2>Terms of use</h2>
      <p>
        This research application provides informational comparisons. Confirm
        final price, availability, configuration and warranty with the retailer.
        Sample fixtures are not offers for sale. No affiliate or sponsored
        placements are active.
      </p>
      <Link to="/search">
        Explore the catalog <ArrowRight size={16} />
      </Link>
    </article>
  );
}
