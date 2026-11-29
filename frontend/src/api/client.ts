const API_BASE = (import.meta.env.VITE_API_BASE_URL || "http://localhost:8000").replace(/\/$/, "");

export type APIResponse<T = unknown> = {
  status?: string;
  result?: T;
  response?: string;
  message?: string;
  disclaimer?: string;
  [key: string]: unknown;
};

async function request<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(API_BASE + path, {
    method: body === undefined ? "GET" : "POST",
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!response.ok) {
    let detail = "";
    try { detail = await response.text(); } catch { /* empty */ }
    throw new Error(`API ${response.status}: ${detail || response.statusText}`);
  }
  return response.json() as Promise<T>;
}

export const api = {
  health: () => request<{status: string; mode: string; version: string}>("/health"),
  chat: (text: string, language = "English") => request<APIResponse>("/api/v1/chat", {text, language}),
  emi: (payload: {principal: number; annual_rate: number; tenure_months: number}) => request<APIResponse>("/api/v1/finance/emi", payload),
  sip: (payload: {monthly_investment: number; annual_return: number; years: number}) => request<APIResponse>("/api/v1/finance/sip", payload),
  compound: (payload: {principal: number; annual_rate: number; years: number; compounding_frequency: number}) => request<APIResponse>("/api/v1/finance/compound-interest", payload),
  portfolio: (payload: {assets: Array<{name: string; quantity: number; current_price: number; cost_basis?: number}>; periodic_returns?: number[]}) => request<APIResponse>("/api/v1/portfolio/analyze", payload),
};
