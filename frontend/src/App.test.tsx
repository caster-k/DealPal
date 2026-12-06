import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";
import { AppContent } from "./App";
import type { Product, SearchResponse } from "./types";

const product: Product = {
  id: "test-product",
  title: "ASUS TUF A15 test fixture",
  brand: "ASUS",
  family: "TUF A15",
  model_number: "FA507RM",
  category: "laptop",
  condition: "new",
  is_demo: true,
  specs: { ram_gb: 16, gpu: "RTX 3060", storage_gb: 1024 },
  lowest_price: 142000,
  match: "likely",
  match_notes: ["Matches stated requirements."],
  offers: [
    {
      id: "o1",
      retailer: "Sample Store A",
      source_url: "https://demo-a.invalid/1",
      image_url: null,
      price: 142000,
      currency: "NPR",
      availability: "in_stock",
      warranty: null,
      quality: "fixture",
      checked_at: "2026-10-01T00:00:00Z",
      freshness: "sample",
      is_demo: true,
    },
  ],
};
const result: SearchResponse = {
  query: "ASUS",
  interpreted: { brand: "ASUS", ram_gb: 16 },
  results: [product],
  alternatives: [
    {
      product: {
        ...product,
        id: "alternative",
        title: "Acer alternative test fixture",
        brand: "Acer",
      },
      score: 80,
      reasons: ["Same RAM: 16GB"],
      differences: ["GPU differs: RTX 4050 vs RTX 3060"],
    },
  ],
  total: 1,
  page: 1,
  page_size: 12,
  data_mode: "demo",
  warnings: [],
};
const mockFetch = vi.fn();
const mockLookup = vi.fn();
function response(body: unknown) {
  return { ok: true, json: async () => body };
}
function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((complete) => { resolve = complete; });
  return { promise, resolve };
}
const completedLookup = {
  status: "completed", cache_hit: false, sources: [], message: "Retailer checks finished.",
};
function renderApp(route = "/") {
  return render(
    <MemoryRouter initialEntries={[route]}>
      <AppContent />
    </MemoryRouter>,
  );
}

beforeEach(() => {
  vi.stubGlobal("fetch", (url: string, options: RequestInit) =>
    url === "/api/v1/search/live" ? mockLookup(url, options) : mockFetch(url, options),
  );
  mockLookup.mockReset();
  mockLookup.mockResolvedValue({ ok: true, json: async () => ({
    status: "completed", cache_hit: false, sources: [], message: "Retailer checks finished.",
  }) });
  mockFetch.mockReset();
  mockFetch.mockImplementation(async (url: string) => ({
    ok: true,
    json: async () => (url.includes("/products/search") ? result : product),
  }));
});

afterEach(() => vi.useRealTimers());

describe("Search and comparison interactions", () => {
  it("shows completed retailers before the slow lookup finishes and stops polling afterward", async () => {
    vi.useFakeTimers();
    const lookup = deferred<ReturnType<typeof response>>();
    mockLookup.mockReturnValue(lookup.promise);
    mockFetch.mockResolvedValueOnce(response({ ...result, total: 0, results: [], alternatives: [] }))
      .mockResolvedValue(response({ ...result, alternatives: [] }));
    await act(async () => { renderApp('/search?q=ASUS+progressive'); });
    expect(screen.queryByRole('link', { name: product.title })).not.toBeInTheDocument();
    await act(async () => { await vi.advanceTimersByTimeAsync(1500); });
    expect(screen.getByRole('link', { name: product.title })).toBeVisible();
    expect(screen.getByRole('button', { name: 'Check retailers again' })).toBeDisabled();
    expect(mockLookup).toHaveBeenCalledTimes(1);
    await act(async () => { lookup.resolve(response(completedLookup)); });
    const reads = mockFetch.mock.calls.length;
    await act(async () => { await vi.advanceTimersByTimeAsync(5000); });
    expect(mockFetch).toHaveBeenCalledTimes(reads);
    expect(screen.getByRole('button', { name: 'Check retailers again' })).toBeEnabled();
  });
  it("does not fetch products or retailers before a user searches", () => {
    renderApp();
    expect(mockFetch).not.toHaveBeenCalled();
    expect(mockLookup).not.toHaveBeenCalled();
    expect(screen.queryByText("Retailer seeds")).not.toBeInTheDocument();
    expect(screen.queryByText("Hukut")).not.toBeInTheDocument();
    expect(screen.getAllByRole("link", { name: "DealPal home" })).toHaveLength(2);
    expect(document.querySelector(".site-header .wordmark")).toHaveTextContent("DealPal");
    expect(document.body.textContent).not.toMatch(/sastodeals/i);
    expect(screen.queryByText(product.title)).not.toBeInTheDocument();
  });
  it("submits the query to the backend and renders labeled results", async () => {
    renderApp();
    fireEvent.change(
      screen.getByRole("textbox", { name: "Search electronics" }),
      { target: { value: "ASUS TUF A15" } },
    );
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    await screen.findByRole("heading", { name: "1 matching configurations" });
    expect(mockLookup).toHaveBeenCalledWith("/api/v1/search/live", expect.objectContaining({
      method: "POST", body: JSON.stringify({ query: "ASUS TUF A15" }),
    }));
    expect(mockFetch).toHaveBeenCalledWith(
      expect.stringContaining("q=ASUS+TUF+A15"),
      expect.anything(),
    );
    expect(screen.getByText("Development sample catalog")).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: product.title }),
    ).toBeInTheDocument();
  });

  it("sends the selected price sort and specification filters", async () => {
    renderApp("/search?q=ASUS");
    await screen.findByRole("heading", { name: "1 matching configurations" });
    fireEvent.change(screen.getByLabelText("Sort by price"), {
      target: { value: "price_desc" },
    });
    await waitFor(() =>
      expect(mockFetch).toHaveBeenCalledWith(
        expect.stringContaining("sort=price_desc"),
        expect.anything(),
      ),
    );
    await screen.findByRole("heading", { name: "1 matching configurations" });
    fireEvent.change(screen.getByLabelText("RAM (GB)"), {
      target: { value: "32" },
    });
    fireEvent.change(screen.getByLabelText("Max price (NPR)"), {
      target: { value: "150000" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Apply filters" }));
    await waitFor(() =>
      expect(mockFetch).toHaveBeenCalledWith(
        expect.stringContaining("ram_gb=32"),
        expect.anything(),
      ),
    );
    expect(mockFetch).toHaveBeenCalledWith(
      expect.stringContaining("max_price=150000"),
      expect.anything(),
    );
    expect(mockLookup).toHaveBeenCalledTimes(1);
  });

  it("shows previous observations during a check and refreshes them before allowing retry", async () => {
    const lookup = deferred<ReturnType<typeof response>>();
    const fresh = { ...product, id: "refreshed-product", title: "Refreshed ASUS TUF listing" };
    mockLookup.mockReturnValue(lookup.promise);
    mockFetch.mockResolvedValueOnce(response({ ...result, alternatives: [] }))
      .mockResolvedValue(response({ ...result, results: [fresh], alternatives: [] }));
    renderApp("/search?q=ASUS+cached");

    expect(await screen.findByRole("link", { name: product.title })).toBeVisible();
    expect(screen.getByText(/Results update as retailers finish/)).toBeVisible();
    const retry = screen.getByRole("button", { name: "Check retailers again" });
    expect(retry).toBeDisabled();
    fireEvent.click(retry);
    expect(mockLookup).toHaveBeenCalledTimes(1);

    await act(async () => { lookup.resolve(response(completedLookup)); });
    expect(await screen.findByRole("link", { name: fresh.title })).toBeVisible();
    expect(screen.queryByRole("link", { name: product.title })).not.toBeInTheDocument();
    await waitFor(() => expect(retry).toBeEnabled());
    expect(mockFetch).toHaveBeenCalledTimes(2);
  });

  it("does not let a late initial catalog response replace post-check results", async () => {
    const initialCatalog = deferred<ReturnType<typeof response>>();
    const lookup = deferred<ReturnType<typeof response>>();
    const fresh = { ...product, id: "new-observation", title: "Fresh retailer observation" };
    mockLookup.mockReturnValue(lookup.promise);
    mockFetch.mockReturnValueOnce(initialCatalog.promise)
      .mockResolvedValue(response({ ...result, results: [fresh], alternatives: [] }));
    renderApp("/search?q=ASUS+response+race");
    await waitFor(() => expect(mockFetch).toHaveBeenCalledTimes(1));

    await act(async () => { lookup.resolve(response(completedLookup)); });
    expect(await screen.findByRole("link", { name: fresh.title })).toBeVisible();
    // This mock deliberately ignores AbortSignal, simulating a response already
    // queued when the newer catalog request starts.
    await act(async () => { initialCatalog.resolve(response({ ...result, alternatives: [] })); });
    expect(screen.getByRole("link", { name: fresh.title })).toBeVisible();
    expect(screen.queryByRole("link", { name: product.title })).not.toBeInTheDocument();
  });

  it("keeps a busy search pending and automatically refreshes the exact query after retry", async () => {
    vi.useFakeTimers();
    const query = "ASUS TUF A15 ryzen 7 rtx 5060";
    mockLookup.mockResolvedValueOnce(response({ ...completedLookup, status: "busy" }))
      .mockResolvedValue(response(completedLookup));
    mockFetch.mockResolvedValueOnce(response({ ...result, results: [], alternatives: [], total: 0 }))
      .mockResolvedValue(response({ ...result, alternatives: [] }));
    await act(async () => { renderApp(`/search?q=${encodeURIComponent(query)}`); });

    expect(screen.getByRole("button", { name: "Check retailers again" })).toBeDisabled();
    expect(screen.getByText(/Your search will retry automatically/)).toBeVisible();
    expect(screen.queryByRole("heading", { name: "0 matching configurations" })).not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "No matching products yet" })).not.toBeInTheDocument();
    expect(mockFetch).toHaveBeenCalledTimes(1);
    await act(async () => { await vi.advanceTimersByTimeAsync(15_000); });

    expect(mockLookup).toHaveBeenCalledTimes(2);
    expect(JSON.parse(mockLookup.mock.lastCall![1].body).query).toBe(query);
    expect(mockFetch.mock.calls.length).toBeGreaterThan(2);
    expect(screen.getByRole("link", { name: product.title })).toBeVisible();
    expect(screen.getByRole("button", { name: "Check retailers again" })).toBeEnabled();
  });

  it("retries a short retailer cooldown after a preceding search", async () => {
    vi.useFakeTimers();
    mockLookup.mockResolvedValueOnce(response({ ...completedLookup, sources: [{
      id: "store", name: "Store", status: "cooldown", imported: 0,
      retry_after_seconds: 10, message: "Retailer cooldown; please try again later.",
    }] })).mockResolvedValue(response(completedLookup));
    mockFetch.mockResolvedValue(response({ ...result, results: [], alternatives: [], total: 0 }));
    await act(async () => { renderApp("/search?q=ASUS+cooldown"); });
    expect(screen.getByRole("button", { name: "Check retailers again" })).toBeDisabled();
    expect(screen.queryByRole("heading", { name: "No matching products yet" })).not.toBeInTheDocument();
    await act(async () => { await vi.advanceTimersByTimeAsync(15_000); });
    expect(mockLookup).toHaveBeenCalledTimes(2);
    expect(screen.getByRole("button", { name: "Check retailers again" })).toBeEnabled();
    expect(screen.getByRole("heading", { name: "No matching products yet" })).toBeVisible();
  });

  it("stops busy retries after two minutes and reports an incomplete check", async () => {
    vi.useFakeTimers();
    mockLookup.mockResolvedValue(response({ ...completedLookup, status: "busy" }));
    mockFetch.mockResolvedValue(response({ ...result, results: [], alternatives: [], total: 0 }));
    await act(async () => { renderApp("/search?q=ASUS+always+busy"); });
    await act(async () => { await vi.advanceTimersByTimeAsync(120_000); });
    expect(mockLookup).toHaveBeenCalledTimes(9);
    expect(screen.getByRole("alert")).toHaveTextContent(/could not finish/);
    expect(screen.getByRole("button", { name: "Check retailers again" })).toBeEnabled();
    expect(screen.queryByRole("heading", { name: "No matching products yet" })).not.toBeInTheDocument();
    await act(async () => { await vi.advanceTimersByTimeAsync(60_000); });
    expect(mockLookup).toHaveBeenCalledTimes(9);
  });

  it("does not retry a long retailer-requested cooldown", async () => {
    vi.useFakeTimers();
    mockLookup.mockResolvedValue(response({ ...completedLookup, sources: [{
      id: "store", name: "Store", status: "cooldown", imported: 0,
      retry_after_seconds: 900, message: "Retailer cooldown; please try again later.",
    }] }));
    await act(async () => { renderApp("/search?q=ASUS+long+cooldown"); });
    await act(async () => { await vi.advanceTimersByTimeAsync(120_000); });
    expect(mockLookup).toHaveBeenCalledTimes(1);
    expect(screen.getByText(/Retailer cooldown; please try again later/)).toBeVisible();
    expect(screen.getByRole("button", { name: "Check retailers again" })).toBeEnabled();
  });

  it("cancels scheduled busy retries when the shopper submits a different query", async () => {
    vi.useFakeTimers();
    mockLookup.mockResolvedValueOnce(response({ ...completedLookup, status: "busy" }))
      .mockResolvedValue(response(completedLookup));
    await act(async () => { renderApp("/search?q=ASUS+cancel+retry"); });
    await act(async () => {
      fireEvent.change(screen.getByRole("textbox", { name: "Search electronics" }), { target: { value: "Dell XPS" } });
      fireEvent.click(screen.getByRole("button", { name: "Search" }));
    });
    await act(async () => { await vi.advanceTimersByTimeAsync(120_000); });
    expect(mockLookup).toHaveBeenCalledTimes(2);
    expect(JSON.parse(mockLookup.mock.lastCall![1].body).query).toBe("Dell XPS");
  });

  it("ignores both lookup and catalog responses from a previous query", async () => {
    const oldLookup = deferred<ReturnType<typeof response>>();
    const oldCatalog = deferred<ReturnType<typeof response>>();
    const current = { ...product, id: "dell-current", title: "Dell XPS current query", brand: "Dell" };
    mockLookup.mockReturnValueOnce(oldLookup.promise).mockResolvedValue(response(completedLookup));
    mockFetch.mockImplementation((url: string) =>
      new URL(url, "https://local.invalid").searchParams.get("q") === "ASUS previous"
        ? oldCatalog.promise
        : Promise.resolve(response({ ...result, query: "Dell XPS", interpreted: { brand: "Dell" }, results: [current], alternatives: [] })),
    );
    renderApp("/search?q=ASUS+previous");
    await waitFor(() => expect(mockLookup).toHaveBeenCalledTimes(1));
    fireEvent.change(screen.getByRole("textbox", { name: "Search electronics" }), { target: { value: "Dell XPS" } });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    expect(await screen.findByRole("link", { name: current.title })).toBeVisible();
    await waitFor(() => expect(screen.getByRole("button", { name: "Check retailers again" })).toBeEnabled());
    const currentReadCount = mockFetch.mock.calls.length;

    await act(async () => {
      oldLookup.resolve(response({ ...completedLookup, status: "busy", message: "Obsolete query status" }));
      oldCatalog.resolve(response({ ...result, alternatives: [] }));
    });
    expect(screen.getByRole("link", { name: current.title })).toBeVisible();
    expect(screen.queryByRole("link", { name: product.title })).not.toBeInTheDocument();
    expect(screen.queryByText("Obsolete query status")).not.toBeInTheDocument();
    expect(mockFetch).toHaveBeenCalledTimes(currentReadCount);
    expect(mockLookup).toHaveBeenCalledTimes(2);
  });

  it("offers only observed RAM and storage refinements without another retailer lookup", async () => {
    const larger = { ...product, id: "larger-memory", title: "ASUS larger memory", specs: { ram_gb: 32, storage_gb: 512 } };
    const unselectedAlternative = {
      ...result.alternatives[0],
      product: { ...result.alternatives[0].product, specs: { ram_gb: 64, storage_gb: 2048 } },
    };
    mockFetch.mockImplementation(async (url: string) => {
      const filtered = new URL(url, "https://local.invalid").searchParams.has("ram_gb");
      return response({ ...result,
        interpreted: filtered ? { brand: "ASUS", ram_gb: 32 } : { brand: "ASUS" },
        results: filtered ? [larger] : [product, larger], total: filtered ? 1 : 2,
        alternatives: [unselectedAlternative],
      });
    });
    renderApp("/search?q=ASUS&page=2");
    await waitFor(() => expect(screen.getByRole("button", { name: "Check retailers again" })).toBeEnabled());
    expect(screen.getByRole("button", { name: "16GB RAM" })).toBeVisible();
    expect(screen.getByRole("button", { name: "32GB RAM" })).toBeVisible();
    expect(screen.getByRole("button", { name: "512GB storage" })).toBeVisible();
    expect(screen.getByRole("button", { name: "1024GB storage" })).toBeVisible();
    expect(screen.queryByRole("button", { name: "64GB RAM" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "2048GB storage" })).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "32GB RAM" }));
    await screen.findByRole("heading", { name: "1 matching configurations" });
    expect(screen.getByLabelText("RAM (GB)")).toHaveValue(32);
    const filteredUrl = new URL(mockFetch.mock.lastCall![0], "https://local.invalid");
    expect(filteredUrl.searchParams.get("ram_gb")).toBe("32");
    expect(filteredUrl.searchParams.has("page")).toBe(false);
    expect(mockLookup).toHaveBeenCalledTimes(1);
  });

  it("shows recommendation explanations and visible differences", async () => {
    renderApp("/search?q=ASUS");
    expect(
      await screen.findByText("Why this alternative qualifies"),
    ).toBeInTheDocument();
    expect(screen.getByText("Same RAM: 16GB")).toBeInTheDocument();
    fireEvent.click(screen.getByText("View differences (1)"));
    expect(screen.getByText("GPU differs: RTX 4050 vs RTX 3060")).toBeVisible();
  });

  it("shows related configurations clearly when no exact configuration matches", async () => {
    mockFetch.mockResolvedValue(response({ ...result, results: [], total: 0 }));
    renderApp("/search?q=ASUS+TUF+A15+ryzen7+rtx5060");
    expect(await screen.findByText("No exact configuration found. Related configurations are shown below with their differences.")).toBeVisible();
    expect(screen.getByText("Alternative — check differences")).toBeVisible();
    expect(screen.queryByRole("heading", { name: "No matching products yet" })).not.toBeInTheDocument();
  });

  it("adds a product to a functional comparison table", async () => {
    renderApp("/search?q=ASUS");
    await screen.findByRole("heading", { name: "1 matching configurations" });
    fireEvent.click(
      screen.getAllByRole("button", { name: "Add to compare" })[0],
    );
    fireEvent.click(screen.getByRole("link", { name: "Compare 1 selected" }));
    expect(
      await screen.findByRole("heading", { name: "Compare your shortlist" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("table")).toHaveTextContent("RTX 3060");
    fireEvent.click(
      screen.getByRole("button", { name: `Remove ${product.title}` }),
    );
    expect(
      screen.getByRole("heading", { name: "Put your options side by side" }),
    ).toBeInTheDocument();
  });

  it("displays a loading state while waiting", () => {
    mockFetch.mockImplementation(() => new Promise(() => {}));
    renderApp("/search");
    expect(screen.getByText("Checking the local catalog…")).toBeInTheDocument();
  });

  it("shows retailer failures without fabricating prices", async () => {
    mockLookup.mockResolvedValue({ ok: true, json: async () => ({
      status: "completed", cache_hit: false, message: "Checks finished.", sources: [{
        id: "hukut", name: "Hukut", status: "unavailable", imported: 0,
        message: "Retailer access is unavailable.",
      }],
    }) });
    mockFetch.mockResolvedValue({ ok: true, json: async () => ({ ...result, results: [], alternatives: [], total: 0 }) });
    renderApp("/search?q=powerbank");
    expect(await screen.findByText(/Retailer access is unavailable/)).toBeVisible();
    expect(await screen.findByRole("heading", { name: "No matching products yet" })).toBeVisible();
    expect(screen.queryByText("NPR 0")).not.toBeInTheDocument();
  });

  it("explains earlier observations when no fresh listings arrive", async () => {
    renderApp("/search?q=thinkpad");
    expect(await screen.findByText(/No fresh listings were collected. Showing 1 matching configurations from earlier observations/)).toBeVisible();
  });

  it("explains out-of-stock exact configurations", async () => {
    mockFetch.mockResolvedValue(response({ ...result, results: [{ ...product,
      lowest_price: null,
      offers: product.offers.map((offer) => ({ ...offer, availability: "out_of_stock" })),
    }] }));
    renderApp("/search?q=asus+tuf+a15+ryzen+7+6800h");
    expect(await screen.findByText(/All matching listings on this page are marked out of stock/)).toBeVisible();
  });

  it("explains empty budget results without offering an out-of-budget price", async () => {
    mockFetch.mockResolvedValue(response({ ...result, total: 0, results: [], alternatives: [],
      interpreted: { category: "laptop", max_price: 150000 },
    }));
    renderApp("/search?q=gaming+laptop+under+150k+rtx+4050");
    expect(await screen.findByText(/No verified available price meets your budget and specifications/)).toBeVisible();
  });

  it("renders untrusted retailer titles as text", async () => {
    const attack = '<img src=x onerror="alert(1)">';
    mockFetch.mockResolvedValue({ ok: true, json: async () => ({
      ...result, results: [{ ...product, title: attack }], alternatives: [],
    }) });
    renderApp("/search?q=powerbank");
    expect(await screen.findByRole("link", { name: attack })).toBeInTheDocument();
    expect(document.querySelector("img[onerror]")).toBeNull();
  });

  it("displays an API error without sample fallbacks", async () => {
    mockFetch.mockResolvedValue({
      ok: false,
      status: 503,
      json: async () => ({ detail: "Catalog unavailable." }),
    });
    renderApp("/search");
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Catalog unavailable.",
    );
    expect(screen.queryByText(product.title)).not.toBeInTheDocument();
  });

  it("handles an empty catalog honestly", async () => {
    mockFetch.mockResolvedValue({
      ok: true,
      json: async () => ({
        ...result,
        results: [],
        alternatives: [],
        total: 0,
      }),
    });
    renderApp("/search");
    expect(
      await screen.findByRole("heading", { name: "No matching products yet" }),
    ).toBeInTheDocument();
  });

  it("only broadens a configuration search after the shopper clicks", async () => {
    mockFetch.mockResolvedValue(response({ ...result, results: [], alternatives: [], total: 0,
      model_query: "ASUS TUF A15" }));
    renderApp("/search?q=ASUS+TUF+A15+Ryzen+7+16GB+RAM+512GB+SSD+RTX+4050");
    const button = await screen.findByRole("button", { name: "Search ASUS TUF A15 without specifications" });
    expect(mockLookup).toHaveBeenCalledTimes(1);
    expect(JSON.parse(mockLookup.mock.calls[0][1].body).query).toContain("512GB SSD");
    fireEvent.click(button);
    await waitFor(() => expect(mockLookup).toHaveBeenCalledTimes(2));
    expect(JSON.parse(mockLookup.mock.calls[1][1].body).query).toBe("ASUS TUF A15");
  });

  it("labels a cached accessory price without claiming live stock", async () => {
    const accessory = {
      ...product,
      title: "ESR iPad A16 case",
      category: "accessory",
      is_demo: false,
      lowest_price: null,
      specs: { accessory_type: "case", compatible_with: "Check selected size" },
      offers: [
        {
          ...product.offers[0],
          is_demo: false,
          price: 4499,
          availability: "unknown",
          quality: "web_snapshot",
          freshness: "unverified_snapshot",
        },
      ],
    };
    mockFetch.mockResolvedValue({
      ok: true,
      json: async () => ({
        ...result,
        data_mode: "live",
        results: [accessory],
        alternatives: [],
      }),
    });
    renderApp("/search?q=iPad+cover");
    expect(
      await screen.findByText("Accessory · not a device"),
    ).toBeInTheDocument();
    expect(screen.getByText("Web snapshot")).toBeInTheDocument();
    expect(screen.getByText("Observed retailer price")).toBeInTheDocument();
    expect(screen.getAllByText("NPR 4,499")[0]).toBeInTheDocument();
    expect(
      screen.getByText("Cached source · confirm price and stock"),
    ).toBeInTheDocument();
    expect(
      screen.queryByText("Lowest known in-stock price"),
    ).not.toBeInTheDocument();
  });

  it("shows an unresolved variant as price unavailable", async () => {
    const tablet = {
      ...product,
      title: "Apple iPad A16",
      category: "tablet",
      is_demo: false,
      lowest_price: null,
      offers: [
        {
          ...product.offers[0],
          is_demo: false,
          price: null,
          availability: "unknown",
          quality: "web_snapshot",
          freshness: "unverified_snapshot",
        },
      ],
    };
    mockFetch.mockResolvedValue({
      ok: true,
      json: async () => ({
        ...result,
        data_mode: "live",
        results: [tablet],
        alternatives: [],
      }),
    });
    renderApp("/search?q=iPad+A16");
    expect((await screen.findAllByText("Price unavailable"))[0]).toBeInTheDocument();
    expect(screen.queryByText("NPR 0")).not.toBeInTheDocument();
  });
  it("shows every retailer price and URL directly in search results", async () => {
    const multi = {
      ...product, is_demo: false, lowest_listed_price: 182800,
      comparison_notes: ["Confirm each retailer's regional model and warranty."],
      offers: [
        { ...product.offers[0], id: "mission", retailer: "Mission Technologies", is_demo: false,
          price: 182800, source_url: "https://missiontechnologies.com.np/products/s25", quality: "web_snapshot", availability: "unknown" },
        { ...product.offers[0], id: "absolute", retailer: "Absolute Computer", is_demo: false,
          price: 184999, source_url: "https://absolutecomputer.com.np/catalogue/s25", quality: "web_snapshot", availability: "out_of_stock" },
      ],
    };
    mockFetch.mockResolvedValue({ ok: true, json: async () => ({ ...result, results: [multi], alternatives: [], data_mode: "live" }) });
    renderApp("/search?q=s25");
    const table = await screen.findByRole("table");
    expect(table).toHaveTextContent("NPR 182,800");
    expect(table).toHaveTextContent("NPR 184,999");
    expect(table).toHaveTextContent("Stock unconfirmed");
    expect(table).toHaveTextContent("Out of stock");
    expect(screen.getByRole("link", { name: "Mission Technologies" })).toHaveAttribute("href", multi.offers[0].source_url);
    expect(screen.getByRole("link", { name: "Absolute Computer" })).toHaveAttribute("href", multi.offers[1].source_url);
    expect(table).toHaveTextContent("Cached page");
  });

});
