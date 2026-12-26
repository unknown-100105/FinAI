import { API_BASE_URL } from "./base";

export type FinAIModel = {
  model_id: string;
  model_name: string;
  role: string;
  capabilities: string[];
  enabled: boolean;
  configuration_note: string;
};

export async function getFinAIModels(capability = "financial_qa") {
  const response = await fetch(API_BASE_URL + "/api/v1/models?capability=" + encodeURIComponent(capability));
  if (!response.ok) throw new Error("Model registry API error " + response.status + ": " + await response.text());
  return response.json() as Promise<{models: FinAIModel[]}>;
}

export type ModelProfileId = "FAST" | "BALANCED" | "RESEARCH" | "OFFLINE";
export type ModelTaskId =
  | "RISK_SIZING"
  | "TECHNICAL_SCREENING"
  | "VOLATILITY_ESTIMATION"
  | "FORECASTING"
  | "RETRIEVAL"
  | "PORTFOLIO_OPTIMIZATION"
  | "SYSTEMIC_RISK"
  | "MULTILINGUAL_EXPLANATION"
  | "FRAUD_ANOMALY_RESEARCH"
  | "STRATEGY_SUITABILITY"
  | "OPTIONS_RISK_ANALYSIS"
  | "ARBITRAGE_SCREENING"
  | "BACKTEST_VALIDATION"
  | "EVENT_CONTEXT";

export type ModelTechnologyCategory = {
  category: string;
  status: string;
  rationale: string;
};

export type ModelFamilyCatalogEntry = {
  family: string;
  status: string;
  rationale: string;
};

export type ModelTechnologyTaxonomy = {
  catalogue_only: boolean;
  implementation_rule: string;
  categories: ModelTechnologyCategory[];
  model_families: ModelFamilyCatalogEntry[];
  unresolved_terms: Record<string, string>;
};

export type TradingModelSelection = {
  task: string;
  profile: string;
  profile_label: string;
  selected_engine: string;
  engine_family: string;
  evidence_level: string;
  model_vs_strategy: {
    selected_engine_is_computational_family: boolean;
    trading_strategy_is_separate_registry: boolean;
    strategy_selection_authority: string;
  };
  availability: string;
  primary_engine: string;
  alternatives: string[];
  override_policy: {
    allowed: boolean;
    choices: string[];
    requires_server_side_validation: boolean;
    may_bypass_policy_or_risk_controls: boolean;
    note: string;
  };
  selection_criteria: string[];
  profile_tradeoff: { priority: string; tradeoff: string };
  reason: string;
  validation_required: string;
  hardware_policy: {
    device: string;
    client_model_downloads: boolean;
    local_inference_runtime_required: boolean;
    remote_inference_optional: boolean;
    cpu_fallback: string;
  };
  resource_measurement: {
    status: string;
    cpu: number | null;
    ram_mb: number | null;
    vram_mb: number | null;
    latency_ms: number | null;
    note: string;
  };
  evidence: string;
  live_trading_enabled: boolean;
};

async function modelApiGet<T>(path: string): Promise<T> {
  const response = await fetch(API_BASE_URL + path);
  if (!response.ok) {
    throw new Error("Model technology API error " + response.status + ": " + await response.text());
  }
  return response.json() as Promise<T>;
}

export function getModelTechnologyTaxonomy() {
  return modelApiGet<ModelTechnologyTaxonomy>("/api/v1/models/taxonomy");
}

export function getTradingModelSelection(task: ModelTaskId, profile: ModelProfileId) {
  const query = "?task=" + encodeURIComponent(task) + "&profile=" + encodeURIComponent(profile);
  return modelApiGet<TradingModelSelection>("/api/v1/trading-intelligence/model-selection" + query);
}



export type AmioRouteDecision = TradingModelSelection & {
  orchestrator: "AMIO";
  provider_eligibility: {
    status: "CONFIGURED_CIRCUIT_CLOSED" | "NO_ELIGIBLE_PROVIDER";
    eligible_provider_ids: string[];
    is_live_health_proof: false;
    note: string;
  };
  remote_data_consent_required: boolean;
  inference_performed: false;
};

export function getAmioRoute(task: ModelTaskId, profile: ModelProfileId = "BALANCED") {
  const query = "?task=" + encodeURIComponent(task) + "&profile=" + encodeURIComponent(profile);
  return modelApiGet<AmioRouteDecision>("/api/v1/models/amio/route" + query);
}
