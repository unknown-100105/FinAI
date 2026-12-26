import { API_BASE_URL } from "./base";

async function getJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(API_BASE_URL + path, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!response.ok) {
    let detail = "";
    try { detail = await response.text(); } catch { /* empty */ }
    throw new Error(`FinAI causal-risk API error ${response.status}: ${detail || response.statusText}`);
  }
  return response.json() as Promise<T>;
}

export type CausalGraph = {
  nodes: Array<{ node_id: string; label: string; kind: string }>;
  edges: Array<{ source: string; target: string; weight: number; lag?: number; modality?: string }>;
  engine: string;
  semantics: string;
  learned_components_status: Record<string, string>;
};

export type CounterfactualResult = {
  systemic_stress: number;
  channels: { liquidity: number; equity: number; debt: number; portfolio: number };
  interventions: Record<string, number>;
  allocation: Record<string, number>;
  structural_model: {
    method: string;
    intervention_operator: string;
    node_values: Record<string, number>;
    edge_contributions: Array<{ source: string; target: string; input: number; weight: number; contribution: number }>;
  };
  explanation: {
    primary_path: string[];
    paths: Array<{ path: string[]; strength: number; type: string }>;
    statement: string;
  };
  validation: {
    allocation: { passed: boolean; errors: string[]; total_percent: number };
    shocks: { passed: boolean; errors: string[] };
    graph_errors: string[];
  };
  research_status: Record<string, string>;
  assumptions: string;
  tail_dependence?: { requested_empirical: boolean; used_empirical: boolean; status: string; reason: string | null };
  disclaimer?: string;
  tail_scenarios?: {
    status?: string;
    method: string;
    gfnets_status: string;
    draws?: number;
    tail_quantile?: number;
    scenario_count: number;
    scenarios: Array<{ scenario_id: string; shock: Record<string, number>; tail_score: number }>;
  };
  tail_evaluation?: {
    status: string;
    scenario_count: number;
    summary: {
      mean_systemic_stress: number;
      max_systemic_stress: number;
      systemic_stress_p90: number;
      systemic_stress_p95: number;
      systemic_stress_p99: number;
      systemic_stress_cvar90: number;
      systemic_stress_cvar95: number;
      mean_portfolio_impact: number;
      absolute_portfolio_impact_p90: number;
      absolute_portfolio_impact_p95: number;
      absolute_portfolio_impact_p99: number;
      absolute_portfolio_impact_cvar90: number;
      absolute_portfolio_impact_cvar95: number;
      highest_stress_scenario_id: string | null;
    };
    scenarios: Array<{
      scenario_id: string;
      shock: Record<string, number>;
      tail_score: number;
      systemic_stress: number;
      portfolio_impact: number;
      channels: { liquidity: number; equity: number; debt: number };
      primary_path: string[];
    }>;
  };
};

export function getCausalGraph() {
  return getJson<CausalGraph>("/api/v1/causal-risk/graph");
}

export function getCausalArchitecture() {
  return getJson<Record<string, unknown>>("/api/v1/causal-risk/architecture");
}

export function runCounterfactual(body: {
  shock: Record<string, number>;
  allocation: Record<string, number>;
  include_tail_scenarios?: boolean;
  use_empirical_tail_dependence?: boolean;
  tail_distribution?: "gaussian" | "student_t_copula";
  tail_degrees_of_freedom?: number;
}) {
  return getJson<CounterfactualResult>("/api/v1/causal-risk/counterfactual", {
    method: "POST",
    body: JSON.stringify(body),
  });
}


export type CausalGraphDiscoveryPayload = {
  samples: number[][];
  node_ids?: string[];
  lambda1?: number;
  threshold?: number;
  lags?: number;
  alpha?: number;
};

export type CausalGraphDiscoveryResult = {
  status: string;
  n_samples: number;
  n_variables: number;
  node_ids: string[];
  contemporaneous: {
    method: string;
    status: string;
    acyclicity: number;
    edges: Array<{source: string; target: string; weight: number; lag: number; modality: string}>;
  };
  temporal: {
    method: string;
    status: string;
    lags: number;
    edges: Array<{source: string; target: string; weight: number; lag: number; modality: string}>;
  };
  semantics: string;
};

export function discoverCausalGraph(body: CausalGraphDiscoveryPayload) {
  return getJson<CausalGraphDiscoveryResult>("/api/v1/causal-risk/discover/graph", {
    method: "POST",
    body: JSON.stringify(body),
  });
}
