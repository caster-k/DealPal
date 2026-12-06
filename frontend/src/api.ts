import { useEffect, useState } from "react";
import type { LookupStatus, SearchResponse } from "./types";

export async function api<T>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`/api/v1${path}`, { signal });
  if (!response.ok) {
    let detail = `Request failed (${response.status}). Please try again.`;
    try {
      const body = await response.json();
      if (typeof body.detail === "string") detail = body.detail;
      else if (Array.isArray(body.detail))
        detail =
          "Some search filters are invalid. Check the values and try again.";
    } catch {
      /* Preserve the HTTP status when a proxy returns HTML. */
    }
    throw new Error(detail);
  }
  return response.json() as Promise<T>;
}

export function useApi<T>(path: string) {
  const [state, setState] = useState<{
    path: string;
    data?: T;
    error?: string;
  }>({ path });
  useEffect(() => {
    const controller = new AbortController();
    api<T>(path, controller.signal)
      .then((data) => setState({ path, data }))
      .catch((error: Error) => {
        if (!controller.signal.aborted)
          setState({ path, error: error.message });
      });
    return () => controller.abort();
  }, [path]);
  return state.path === path ? state : { path };
}

const pendingLookups = new Map<string, Promise<LookupStatus>>();

function requestLookup(query: string): Promise<LookupStatus> {
  const key = query.toLocaleLowerCase().replace(/\s+/g, " ").trim();
  const pending = pendingLookups.get(key);
  if (pending) return pending;
  const request = fetch("/api/v1/search/live", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query }),
  }).then(async (response) => {
    if (!response.ok) {
      throw new Error(response.status === 429
        ? "Too many retailer checks. Please wait a minute before searching again."
        : "Retailer checks could not finish. Please retry shortly.");
    }
    return response.json() as Promise<LookupStatus>;
  }).finally(() => pendingLookups.delete(key));
  pendingLookups.set(key, request);
  return request;
}

export function useSearchResults(params: string, retryKey = 0) {
  const query = new URLSearchParams(params).get("q")?.trim() || "";
  const [lookup, setLookup] = useState<{ query: string; retryKey: number; value?: LookupStatus; error?: string }>({ query: "", retryKey: -1 });
  const [revision, setRevision] = useState(0);
  const [state, setState] = useState<{ params: string; revision: number; data?: SearchResponse; error?: string }>({ params: "", revision: -1 });

  useEffect(() => {
    let active = true;
    let retryTimer: ReturnType<typeof setTimeout> | undefined;
    const deadline = Date.now() + 120_000;
    if (!query) {
      setLookup({ query, retryKey, value: { status: "idle", cache_hit: false, sources: [], message: "Enter a product to check retailer prices." } });
      return () => { active = false; };
    }
    setLookup({ query, retryKey });
    // A lookup belongs to a submitted query. Sorting/filtering the returned
    // catalog does not fetch retailer pages, and matching in-flight checks share
    // one promise. Navigation must not publish the old query's completion.
    const run = async () => {
      try {
        const value = await requestLookup(query);
        if (!active) return;
        const shortCooldown = value.sources.some((source) => source.status === "cooldown"
          && source.retry_after_seconds !== undefined && source.retry_after_seconds <= 15);
        if (value.status === "busy" || shortCooldown) {
          // Keep a submitted search pending; a busy response has not checked
          // this query. Space retries below the proxy's five-per-minute limit.
          // Long retailer Retry-After periods remain terminal source statuses.
          if (Date.now() + 15_000 > deadline) {
            throw new Error("Retailer checks could not finish because other checks or retailer cooldowns are still active. Please try again shortly.");
          }
          setLookup({ query, retryKey, value: { ...value, status: "waiting", message:
            value.status === "busy"
              ? "Another retailer check is running. Your search will retry automatically."
              : "Retailers are briefly cooling down. Your search will retry automatically.",
          } });
          retryTimer = setTimeout(() => { void run(); }, 15_000);
          return;
        }
        setLookup({ query, retryKey, value });
        setRevision((current) => current + 1);
      } catch (error) {
        if (active) {
          setLookup({ query, retryKey, error: (error as Error).message });
          setRevision((current) => current + 1);
        }
      }
    };
    void run();
    return () => { active = false; clearTimeout(retryTimer); };
  }, [query, retryKey]);

  const currentLookup = lookup.query === query && lookup.retryKey === retryKey;
  const ready = currentLookup && ((lookup.value && lookup.value.status !== "waiting") || lookup.error);
  const checking = !!query && !ready;

  useEffect(() => {
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout> | undefined;
    // Each retailer commits separately. Poll saved results while the submitted
    // check runs; polling never starts another crawl or overlaps its own reads.
    const read = async () => {
      try {
        const data = await api<SearchResponse>(`/products/search?${params}`, controller.signal);
        if (!controller.signal.aborted) setState({ params, revision, data });
      } catch (error) {
        if (!controller.signal.aborted) {
          setState((previous) => ({
            params, revision, error: (error as Error).message,
            data: previous.params === params ? previous.data : undefined,
          }));
        }
      } finally {
        if (!controller.signal.aborted && checking) timer = setTimeout(() => { void read(); }, 1500);
      }
    };
    void read();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [params, revision, checking]);

  return {
    data: state.params === params ? state.data : undefined,
    error: state.params === params ? state.error : undefined,
    lookup: currentLookup ? lookup.value : undefined,
    lookupError: currentLookup ? lookup.error : undefined,
    checking,
    refreshing: state.params !== params || state.revision !== revision,
  };
}

export const money = (price: number | null, currency = "NPR") =>
  price === null
    ? "Price unavailable"
    : `${currency} ${price.toLocaleString("en-NP", { maximumFractionDigits: 0 })}`;
export const label = (key: string) =>
  key
    .replaceAll("_", " ")
    .replace(/\bgb\b/g, "GB")
    .replace(/\bhz\b/g, "Hz")
    .replace(/\bram\b/g, "RAM")
    .replace(/\bgpu\b/g, "GPU");
export const date = (value: string) =>
  new Date(value).toLocaleString("en-NP", {
    dateStyle: "medium",
    timeStyle: "short",
  });
