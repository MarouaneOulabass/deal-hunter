import axios from "axios";

const api = axios.create({
  baseURL: process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000",
  timeout: 15000,
});

export interface Signal {
  type: string;
  label: string;
  confidence: number;
  description?: string;
}

export interface Deal {
  id: string;
  title: string;
  price: number;
  estimated_value: number;
  gap_percentage: number;
  score: number;
  platform: string;
  url: string;
  images: string[];
  signals: Signal[];
  category?: string;
  description?: string;
  seller_type?: string;
  detected_at: string;
  raw_data?: Record<string, unknown>;
}

export interface DealFilters {
  score_min?: number;
  score_max?: number;
  platforms?: string[];
  price_min?: number;
  price_max?: number;
  date_from?: string;
  date_to?: string;
  search?: string;
  sort_by?: string;
  sort_order?: "asc" | "desc";
  page?: number;
  per_page?: number;
}

export interface DealsResponse {
  deals: Deal[];
  total: number;
  page: number;
  per_page: number;
  total_pages: number;
}

export interface Stats {
  total_deals_today: number;
  total_deals_today_change: number;
  average_score: number;
  average_score_change: number;
  best_deal_score: number;
  active_platforms: number;
  deals_over_time: { date: string; count: number; high: number; medium: number; low: number }[];
}

export async function getDeals(filters: DealFilters = {}): Promise<DealsResponse> {
  const params = new URLSearchParams();
  if (filters.score_min !== undefined) params.set("score_min", String(filters.score_min));
  if (filters.score_max !== undefined) params.set("score_max", String(filters.score_max));
  if (filters.platforms?.length) params.set("platforms", filters.platforms.join(","));
  if (filters.price_min !== undefined) params.set("price_min", String(filters.price_min));
  if (filters.price_max !== undefined) params.set("price_max", String(filters.price_max));
  if (filters.date_from) params.set("date_from", filters.date_from);
  if (filters.date_to) params.set("date_to", filters.date_to);
  if (filters.search) params.set("search", filters.search);
  if (filters.sort_by) params.set("sort_by", filters.sort_by);
  if (filters.sort_order) params.set("sort_order", filters.sort_order);
  if (filters.page) params.set("page", String(filters.page));
  if (filters.per_page) params.set("per_page", String(filters.per_page));

  const { data } = await api.get<DealsResponse>(`/api/deals?${params.toString()}`);
  return data;
}

export async function getDeal(id: string): Promise<Deal> {
  const { data } = await api.get<Deal>(`/api/deals/${id}`);
  return data;
}

export async function getStats(): Promise<Stats> {
  const { data } = await api.get<Stats>("/api/stats");
  return data;
}

export async function triggerScrape(platform: string): Promise<{ status: string; message: string }> {
  const { data } = await api.post(`/api/scrape/${platform}`);
  return data;
}
