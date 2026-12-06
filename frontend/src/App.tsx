import { useState } from "react";
import { ArrowUpRight, Scale } from "lucide-react";
import { BrowserRouter, Link, NavLink, Route, Routes } from "react-router-dom";
import { Home, MethodologyPage } from "./pages";
import { ComparePage } from "./ComparePage";
import { SearchPage } from "./SearchPage";
import { ProductPage } from "./ProductPage";
import { Brand } from "./Brand";
import "./App.css";

export function AppContent() {
  const [selected, setSelected] = useState<string[]>([]);
  const [message, setMessage] = useState("");
  const toggle = (id: string) => {
    if (selected.includes(id)) {
      setSelected(selected.filter((value) => value !== id));
      setMessage("Product removed from comparison.");
      return;
    }
    if (selected.length === 4) {
      setMessage(
        "You can compare up to four products. Remove one from your shortlist first.",
      );
      return;
    }
    setSelected([...selected, id]);
    setMessage("Product added to comparison.");
  };
  const selection = { selected, toggle };
  return (
    <>
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <div className="top-strip">
        <span>Built for smarter electronics shopping in Nepal</span>
        <span>NPR · Nepal</span>
      </div>
      <header className="site-header">
        <Link to="/" className="wordmark" aria-label="DealPal home">
          <Brand />
        </Link>
        <nav aria-label="Main navigation">
          <NavLink to="/search">Explore products</NavLink>
          <NavLink to="/methodology">How we compare</NavLink>
          <NavLink to="/compare" className="nav-compare">
            <Scale size={18} />
            Compare <b>{selected.length}</b>
          </NavLink>
        </nav>
      </header>
      <main id="main">
        <Routes>
          <Route path="/" element={<Home {...selection} />} />
          <Route path="/search" element={<SearchPage {...selection} />} />
          <Route
            path="/products/:id"
            element={<ProductPage {...selection} />}
          />
          <Route path="/compare" element={<ComparePage {...selection} />} />
          <Route path="/methodology" element={<MethodologyPage />} />
          <Route
            path="*"
            element={
              <div className="empty">
                <h1>Page not found</h1>
                <Link to="/">Return home</Link>
              </div>
            }
          />
        </Routes>
      </main>
      <div className="selection-status" role="status" aria-live="polite">
        {message}
        {selected.length > 0 && (
          <Link to="/compare">
            Compare {selected.length} selected <ArrowUpRight size={15} />
          </Link>
        )}
      </div>
      <footer>
        <div>
          <Link className="wordmark" to="/" aria-label="DealPal home">
            <Brand />
          </Link>
          <p>The right specs. A clearer choice.</p>
        </div>
        <div>
          <Link to="/methodology">Sources & methodology</Link>
          <Link to="/methodology">Privacy & terms</Link>
          <span>Capstone project · Nepal</span>
        </div>
      </footer>
    </>
  );
}
export default function App() {
  return (
    <BrowserRouter>
      <AppContent />
    </BrowserRouter>
  );
}
