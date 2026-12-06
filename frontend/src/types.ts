export type Specs = Record<string, string | number | boolean | null>;
export type Interpretation = Record<
  string,
  string | number | boolean | null | string[]
>;
export interface Offer {
  id: string;
  retailer: string;
  source_url: string;
  image_url: string | null;
  price: number | null;
  currency: string;
  availability: string;
  warranty: string | null;
  quality: string;
  checked_at: string;
  freshness: string;
  is_demo: boolean;
  source_note?: string | null;
  source_specs?: Specs;
  configuration_title?: string | null;
  configuration_match?: string;
  product_id?: string | null;
}
export interface Product {
  id: string;
  title: string;
  brand: string;
  family: string | null;
  model_number: string | null;
  category: string;
  condition: string;
  is_demo: boolean;
  specs: Specs;
  offers: Offer[];
  lowest_price: number | null;
  lowest_listed_price?: number | null;
  source_product_ids?: string[];
  comparison_basis?: string;
  comparison_notes?: string[];
  match?: string;
  match_notes?: string[];
}
export interface Recommendation {
  product: Product;
  score: number;
  reasons: string[];
  differences: string[];
}
export interface SearchResponse {
  query: string;
  model_query?: string | null;
  interpreted: Interpretation;
  results: Product[];
  alternatives: Recommendation[];
  total: number;
  page: number;
  page_size: number;
  data_mode: string;
  warnings: string[];
  recommendation_reference?: { id: string; title: string } | null;
}
export interface LookupStatus {
  status: string;
  cache_hit: boolean;
  lookup_id?: string;
  message: string;
  sources: { id: string; name: string; status: string; imported: number; message: string;
    cache_hit?: boolean; duration_ms?: number; verified_prices?: number; job_id?: string; retry_after_seconds?: number }[];
}
export interface History {
  observations: {
    listing_id: string;
    retailer_id: string;
    price: number;
    currency: string;
    observed_at: string;
  }[];
  sufficient_history: boolean;
  message: string | null;
}
export interface Sources {
  data_mode: string;
  notice: string;
  sources: { id: string; name: string; domain: string; is_demo: boolean }[];
  jobs: {
    source: string;
    status: string;
    finished_at: string | null;
    imported: number;
  }[];
}
