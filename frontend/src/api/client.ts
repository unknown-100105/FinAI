import { API_BASE_URL } from "./base";

export type PaperPosition = {symbol:string;quantity:string;average_cost:string;last_simulated_price:string;market_value:string;cost_basis:string;unrealized_pl:string;sector?:string|null;issuer?:string|null};
export type PaperOrder = {order_id:number;created_at:string;symbol:string;side:"BUY"|"SELL";quantity:string;price:string;gross_value:string;fees:string;realized_pl:string;client_order_id?:string|null};
export type PaperPortfolio = {mode:string;cash_balance:string;total_market_value:string;equity:string;total_cost_basis:string;total_unrealized_pl:string;positions:PaperPosition[];price_source:string;disclaimer:string};
export type PaperDrawdownGuard = {
  enabled:boolean;status:"DISABLED"|"ARMED"|"TRIGGERED";max_drawdown_percent:string;
  high_water_equity:string|null;current_equity:string|null;current_drawdown_percent:string;
  triggered_at:string|null;last_marked_at:string|null;last_mark_source:string;
  open_positions:number;allow_risk_reducing_sells:boolean;valuation_note:string;
};
export type PaperConcentrationLimits = {
  max_sector_exposure_percent:string;max_issuer_exposure_percent:string;
  sector_limit_enabled:boolean;issuer_limit_enabled:boolean;open_positions:number;
  classified_sector_positions:number;classified_issuer_positions:number;
  unclassified_sector_positions:number;unclassified_issuer_positions:number;
  classification_required_for_new_buys:boolean;
  current_sector_exposure_percent:Record<string,string>;
  current_issuer_exposure_percent:Record<string,string>;
  max_observed_sector_exposure_percent:string;max_observed_issuer_exposure_percent:string;
  existing_breaches:Array<{dimension:"SECTOR"|"ISSUER";label:string;exposure_percent:string;limit_percent:string}>;
  currency:"INR";classification_source:"USER_SUPPLIED";valuation_note:string
};
export type PaperTradingControl = {
  mode:"PAPER_TRADING";enabled:boolean;status:"ACTIVE"|"PAUSED";reason:string|null;updated_at:string|null;
  risk_reducing_sells:boolean;drawdown_guard:PaperDrawdownGuard;concentration_limits:PaperConcentrationLimits;
  max_order_notional:string|null;max_order_notional_currency:"INR";limit_enabled:boolean;
  max_position_notional:string|null;max_position_notional_currency:"INR";position_limit_enabled:boolean
};
export type PaperSymbolStatistics = {
  symbol: string;
  order_count: number;
  buy_count: number;
  sell_count: number;
  quantity_bought: string;
  quantity_sold: string;
  open_quantity: string;
  gross_buy_value: string;
  gross_sell_value: string;
  gross_turnover: string;
  fees: string;
  realized_pl: string;
};
export type PaperStatistics = {
  mode: string;
  starting_cash: string;
  cash_balance: string;
  equity: string;
  total_unrealized_pl: string;
  total_return: string;
  total_return_percent: string;
  order_count: number;
  buy_count: number;
  sell_count: number;
  winning_sells: number;
  losing_sells: number;
  breakeven_sells: number;
  win_rate_percent: string;
  gross_buy_value: string;
  gross_sell_value: string;
  gross_turnover: string;
  total_fees: string;
  total_realized_pl: string;
  gross_profit: string;
  gross_loss: string;
  profit_factor: string | null;
  per_symbol: PaperSymbolStatistics[];
};

export type PaperJournalOrderSnapshot = {
  order_id:number;created_at:string;symbol:string;side:"BUY"|"SELL";quantity:string;price:string;
  gross_value:string;fees:string;realized_pl:string
};
export type PaperJournalEntry = {
  journal_id:number;symbol:string;strategy_id:string;setup:string;thesis:string;entry_reason:string;
  exit_reason:string;emotional_state:string;lesson:string;rating:number|null;tags:string[];
  created_at:string;updated_at:string;status:"OPEN"|"PARTIALLY_CLOSED"|"CLOSED"|"REVIEW_REQUIRED";
  order_ids:number[];orders:PaperJournalOrderSnapshot[];buy_order_count:number;sell_order_count:number;
  buy_quantity:string;sell_quantity:string;open_quantity:string;average_entry_price:string;
  average_exit_price:string;total_realized_pl:string;total_fees:string;gross_turnover:string
};
export type PaperJournalResponse = {entries:PaperJournalEntry[];disclaimer:string};
export type PaperJournalGroup = {
  label:string;trade_count:number;winning_trades:number;losing_trades:number;breakeven_trades:number;
  win_rate_percent:string;total_realized_pl:string;average_realized_pl:string;gross_profit:string;
  gross_loss:string;profit_factor:string|null;total_fees:string;gross_turnover:string
};
export type PaperJournalAttribution = {
  status:"ANALYZED";journaled_trade_count:number;open_journal_entry_count:number;
  partially_closed_journal_entry_count:number;partially_closed_realized_pl:string;journaled_realized_pl:string;current_ledger_sell_order_count:number;journaled_current_sell_order_count:number;
  unlinked_sell_order_count:number;unlinked_realized_pl:string;journal_coverage_percent:string;
  by_strategy:PaperJournalGroup[];by_setup:PaperJournalGroup[];by_exit_reason:PaperJournalGroup[];
  by_tag:PaperJournalGroup[];disclaimer:string
};
export type PaperJournalPayload = {
  order_ids:number[];strategy_id:string;setup?:string;thesis?:string;entry_reason?:string;
  exit_reason?:string;emotional_state?:string;lesson?:string;rating?:number|null;tags?:string[]
};
export type PaperJournalUpdatePayload = Partial<Omit<PaperJournalPayload,"order_ids">> & {order_ids?:number[]};

export type BudgetCategory = {
  key: string;
  label: string;
  expense: number;
  percent_of_income: number;
  percent_of_expenses: number;
  classification: "essential" | "discretionary";
};
export type BudgetResult = {
  status: "DEFICIT" | "BALANCED" | "SURPLUS";
  monthly_income: number;
  total_monthly_expenses: number;
  monthly_surplus: number;
  savings_rate_percent: number;
  total_expense_ratio_percent: number;
  essential_expenses_total: number;
  essential_expense_ratio_percent: number;
  discretionary_expenses_total: number;
  discretionary_expense_ratio_percent: number;
  debt_payments: number;
  debt_to_income_percent: number;
  savings_goal_monthly: number;
  savings_goal_gap: number;
  categories: BudgetCategory[];
  recommendations: string[];
  xai: Record<string, unknown>;
  disclaimer: string;
};

export type APIResponse<T = unknown> = {
  status?: string;
  result?: T;
  response?: string;
  message?: string;
  disclaimer?: string;
  [key: string]: unknown;
};

export type ConceptResearchResponse = {
  status: "ANALYZED";
  analysis: {
    model: string;
    mode: "english" | "multilingual";
    concepts: Array<{
      concept_id: string;
      label: string;
      category: string;
      confidence_score: number;
      polarity: "affirmed" | "negated" | "mixed";
      matched_terms: Array<{language: string; phrase: string; polarity: "affirmed" | "negated"}>;
    }>;
    rule_inferences: Array<{rule_id: string; supporting_concepts: string[]; explanation: string}>;
    confidence_semantics: string;
    polarity_semantics?: string;
    limitations: string[];
  };
  disclaimer: string;
};

async function request<T>(
  path: string,
  body?: unknown,
  method?: "GET" | "POST" | "PUT" | "DELETE",
): Promise<T> {
  const resolvedMethod = method ?? (body === undefined ? "GET" : "POST");
  const response = await fetch(API_BASE_URL + path, {
    method: resolvedMethod,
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

export type RebalanceCostAssumptions = {commission_bps:number;slippage_bps:number;sell_tax_bps:number};
export type RebalancePlanResponse = {status:"PLANNED";total_market_value:number;target_weight_total_percent:number;buy_notional_total:number;sell_notional_total:number;gross_trade_notional:number;net_buy_notional:number;cost_assumptions_bps:RebalanceCostAssumptions;estimated_buy_cost_total:number;estimated_sell_cost_total:number;estimated_cost_total:number;estimated_net_cash_outflow:number;estimated_cash_required:number;estimated_cash_released:number;positions:Array<{name:string;quantity:number;current_price:number;current_market_value:number;current_weight_percent:number;target_weight_percent:number;target_market_value:number;weight_drift_percent:number;action:"BUY"|"SELL"|"HOLD";indicative_trade_value:number;indicative_trade_units:number;estimated_commission:number;estimated_slippage:number;estimated_sell_tax:number;estimated_total_cost:number}>;xai:Record<string,unknown>;disclaimer:string};
export type RebalancePlanApiResponse = {status:"PLANNED";result:RebalancePlanResponse;disclaimer:string};
export type StressTestPosition = {name:string;sector:string|null;asset_class:string|null;baseline_value:number;applied_shock_percent:number;stressed_value:number;change:number;gross_loss_contribution_percent:number};
export type StressTestResult = {status:"ANALYZED";scenario_name:string;market_shock_percent:number;baseline_total_value:number;stressed_total_value:number;net_change:number;net_change_percent:number;gross_losses:number;gross_gains:number;positions:StressTestPosition[];xai:Record<string,unknown>;disclaimer:string};
export type CyclicStressPayload = {
  scenario_name?: string;
  nodes: Array<{id: string; value: number}>;
  edges?: Array<{source: string; target: string; transmission_percent: number; relation?: string}>;
  direct_shocks?: Record<string, number>;
  max_iterations?: number;
  tolerance_percent?: number;
};
export type CyclicStressResponse = {
  status: "SIMULATED";
  analysis: {
    scenario_name: string;
    status: "CONVERGED";
    iterations: number;
    tolerance_percent: number;
    final_max_delta_percent: number;
    inbound_weight_limit_percent: number;
    baseline_total_value: number;
    stressed_total_value: number;
    net_change: number;
    net_change_percent: number;
    gross_losses: number;
    gross_gains: number;
    positions: Array<{
      id: string;
      baseline_value: number;
      final_shock_percent: number;
      stressed_value: number;
      change: number;
      gross_loss_contribution_percent: number;
      propagation_trace: {
        direct_shock_percent: number;
        propagated_shock_percent: number;
        pre_cap_shock_percent: number;
        final_shock_percent: number;
        incoming_contributions: Array<{source: string; source_final_shock_percent: number; transmission_percent: number; contribution_percent: number; relation: string}>;
        cap_applied: boolean;
      };
    }>;
    xai: {method: string; convergence_condition: string; calculation: string; source: string; limitations: string[]};
  };
  disclaimer: string;
};
export type ProvenanceEvidenceRecord = {
  evidence_id: string;
  source_uri: string;
  source_title: string;
  retrieved_at: string;
  content_sha256: string;
  excerpt: string;
  reliability: number;
  evidence_kind: "document"|"dataset"|"quote"|"rule"|"calculation";
};
export type ProvenanceRankResponse = {
  status: "RANKED";
  input_count: number;
  unique_count: number;
  duplicates_removed: number;
  freshness_window_days: number;
  ranking: Array<{rank:number;score:number;record:ProvenanceEvidenceRecord}>;
  method: string;
  disclaimer: string;
};
export type ProvenanceRankPayload = {
  records: Array<{content:string;source_uri:string;source_title:string;retrieved_at:string;reliability?:number;excerpt?:string|null;evidence_kind?:"document"|"dataset"|"quote"|"rule"|"calculation"}>;
  now?: string;
  freshness_window_days?: number;
};
export type TemporalCheckPayload = {
  now?: string;
  records: Array<{
    label: string;
    source_uri?: string | null;
    published_at?: string | null;
    valid_from?: string | null;
    valid_until?: string | null;
    freshness_window_days?: number;
  }>;
};
export type TemporalEvidenceAssessment = {
  label: string;
  source_uri: string | null;
  as_of: string;
  published_at: string | null;
  age_days: number | null;
  freshness_window_days: number;
  freshness_score: number | null;
  freshness_state: "FRESH"|"AGING"|"STALE"|"FUTURE"|"UNKNOWN";
  valid_from: string | null;
  valid_until: string | null;
  validity_state: "CURRENT"|"NOT_YET_VALID"|"EXPIRED"|"UNSPECIFIED";
  warnings: string[];
};
export type TemporalCheckResponse = {
  status: "ASSESSED";
  as_of: string;
  count: number;
  results: TemporalEvidenceAssessment[];
  method: string;
  disclaimer: string;
};
export type ProvenanceStoreResponse = {
  status: "STORED" | "EXISTS";
  input_count: number;
  unique_count: number;
  stored_count: number;
  duplicates_removed: number;
  records: ProvenanceEvidenceRecord[];
  storage: string;
  disclaimer: string;
};
export type ProvenanceStoredListResponse = {
  status: "LISTED";
  query: string;
  count: number;
  limit: number;
  freshness_window_days: number;
  records: Array<{record: ProvenanceEvidenceRecord; score: number}>;
  disclaimer: string;
};
export type ProvenanceStoredDetailResponse = {
  status: "FOUND";
  record: ProvenanceEvidenceRecord;
  content: string;
  freshness_score: number;
  disclaimer: string;
};
export type SystemCapabilities = {
  offline: boolean;
  api_keys_required_for_core: boolean;
  live_market_data: boolean;
  banking_connectors: boolean;
  features: string[];
  research_features: string[];
};

export type ReverseStressResult = {
  status: "SOLVED"; scenario_name: string; target_loss_percent: number; target_portfolio_value: number;
  required_market_shock_percent: number; achieved_portfolio_value: number; achieved_loss_percent: number;
  baseline_total_value: number; market_shock_bounds: number[];
  fixed_shocks: {sector: Record<string,number>;asset_class:Record<string,number>;holding:Record<string,number>};
  xai: {method:string;target_definition:string;shock_combination:string;loss_floor:string;precision:string;assumptions:string[];limitations:string[]};
  disclaimer: string;
};
export type ChatResponse = APIResponse & {
  response_language?: "en"|"ta"|"te"|"kn"|"ml";
  model?: {provider:string;model_id:string;api_key_required:boolean};
  local_model_status?: string;
  retrieval_status?: "RETRIEVED"|"NO_MATCH"|"UNAVAILABLE";
  rag?: {
    query: string;
    retrieval_method: string;
    retrieval_warning?: string | null;
    evidence_count: number;
    documents: KnowledgeDocument[];
  };
};
export type TradingAssetClass = "EQUITY"|"ETF"|"INDEX"|"COMMODITY"|"FX"|"CRYPTO"|"FUTURES"|"OPTIONS";
export type TradingCandle = {open:number;high:number;low:number;close:number;volume:number;timestamp?:string|null};
export type TradingPairsAnalysisPayload = {
  leg_a:{symbol:string;bars:TradingCandle[]};leg_b:{symbol:string;bars:TradingCandle[]};
  asset_class:"EQUITY"|"ETF"|"INDEX"|"COMMODITY"|"FX"|"CRYPTO";
  timeframe:string;source:"user_provided"|"synthetic_demo";calibration_bars:number;
  entry_z:number;exit_z:number;transaction_cost_bps:number;slippage_bps:number;
};
export type TradingPairsCointegrationResult = {
  method:string;status:"REJECTS_NULL"|"FAILS_TO_REJECT"|"UNAVAILABLE"|"INVALID";
  statistic:number|null;p_value:number|null;
  critical_values:{one_percent:number;five_percent:number;ten_percent:number}|null;
  significance_level:number;sample_bars:number;deterministic_terms:string;lag_selection:string;
  implementation:string;package_version:string|null;warnings:string[];null_hypothesis:string;
  error_type?:string;
};
export type TradingPairsAnalysisResponse = {
  status:"RESEARCH_DIAGNOSTIC"|"NO_TRADE";strategy_id:"pairs_statistical_arbitrage";
  recommendation:"LONG_SPREAD"|"SHORT_SPREAD"|"NO_TRADE";
  candidate_direction:"LONG_SPREAD"|"SHORT_SPREAD"|null;
  symbols:{leg_a:string;leg_b:string};asset_class:string;timeframe:string;
  data_source:"USER_PROVIDED"|"SYNTHETIC_DEMO";live_market_data:false;broker_execution:false;orders_created:false;
  model:{
    id:string;family:string;parameters_fitted_on:string;formal_cointegration_test:"ENGLE_GRANGER_RESIDUAL_ADF";
    cointegration:TradingPairsCointegrationResult;p_value:number|null;
    parameter_stability_test:{
      method:"HAC_ROBUST_FIXED_MIDPOINT_WALD";status:"BREAK_EVIDENCE"|"NO_BREAK_EVIDENCE"|"UNAVAILABLE"|"INVALID";
      statistic:number|null;p_value:number|null;p_value_underflow:boolean;significance_level:number;sample_bars:number;break_index:number;
      break_timestamp:string;maxlags:number|null;covariance:"NEWEY_WEST_HAC";null_hypothesis:string;
      lag_selection:string;implementation:string;package_version:string|null;error_type?:string;
    };
    multivariate_johansen_test:"NOT_PERFORMED";
  };
  calibration:{bars:number;start:string;end:string;alpha:number;hedge_ratio_beta:number;beta_stability:{method:string;first_window_bars:number;second_window_bars:number;first_window_beta:number|null;second_window_beta:number|null;relative_drift_percent:number|null;caution_threshold_percent:number;no_trade_threshold_percent:number;sign_changed:boolean|null;status:"STABLE"|"CAUTION"|"UNSTABLE"|"UNAVAILABLE";formal_structural_break_test:"HAC_ROBUST_FIXED_MIDPOINT_WALD"};spread_mean:number;spread_standard_deviation:number;ar1_phi:number|null;half_life_bars:number|null};
  holdout:{bars:number;start:string;end:string;parameters_refit:false;current_spread_zscore:number;mean_spread_zscore:number;spread_zscore_standard_deviation:number;threshold_excursions:number;mean_absolute_zscore_change_per_bar:number};
  data_quality:{status:"FRESH"|"STALE"|"FUTURE";timestamps_aligned:true;bar_count:number;age_seconds:number;freshness_threshold_seconds:number;time_gap_count:number;warnings:string[]};
  signal:{entry_z_threshold:number;exit_z_threshold:number;exit_zone_reached:boolean;candidate_direction:"LONG_SPREAD"|"SHORT_SPREAD"|null;leg_directions:{leg_a:"LONG"|"SHORT";leg_b:"LONG"|"SHORT"}|null;notional_hedge_ratio_leg_b_to_leg_a:number|null;share_quantity_ratio_leg_b_to_leg_a:number|null;signal_semantics:string};
  cost_assumptions:{transaction_cost_bps_per_leg_round_trip:number;slippage_bps_per_leg_round_trip:number;estimated_pair_round_trip_cost_bps:number;convergence_proxy_bps_per_gross_pair_notional:number;proxy_is_forward_forecast:false;requires_cost_buffer_multiple:number};
  no_trade_reasons:string[];warnings:string[];disclaimer:string;
};
export type TradingPairsDiscoveryPayload = {
  pairs:TradingPairsAnalysisPayload[];
  false_discovery_rate?:number;
};
export type TradingPairsDiscoveryItem = TradingPairsAnalysisResponse & {
  multiple_testing:{
    status:"APPLIED"|"UNAVAILABLE";method:"BENJAMINI_YEKUTIELI";
    comparison_method:"BENJAMINI_HOCHBERG";family_size:number;false_discovery_rate:number;
    raw_p_value:number|null;bh_adjusted_p_value:number|null;by_adjusted_p_value:number|null;
    fdr_significant:boolean;reason?:string;
  };
};
export type TradingPairsDiscoveryResponse = {
  status:"DISCOVERED"|"NO_TRADE";strategy_id:"pairs_statistical_arbitrage";
  correction_method:"BENJAMINI_YEKUTIELI";comparison_method:"BENJAMINI_HOCHBERG";
  false_discovery_rate:number;analysis_as_of:string;asset_class:string;timeframe:string;data_source:"USER_PROVIDED"|"SYNTHETIC_DEMO";
  input_pair_count:number;family_complete:boolean;tested_hypothesis_count:number;raw_five_percent_rejections:number;
  fdr_significant_count:number;candidate_count:number;
  universe_manifest:{
    schema:"FINAI_PAIRS_UNIVERSE_V1";membership_sha256:string;request_sha256:string;
    pair_ids:[string,string][];pair_count:number;selection_provenance:"USER_SUPPLIED_UNVERIFIED";
    pre_registration_verified:false;disclaimer:string;
  };
  results:TradingPairsDiscoveryItem[];live_market_data:false;broker_execution:false;orders_created:false;
  warnings:string[];disclaimer:string;
};
export type TradingPairsBacktestPayload = TradingPairsAnalysisPayload & {
  short_borrow_available:boolean;annual_borrow_rate_bps:number;stop_z:number;
  max_holding_bars:number;initial_equity:number;
};
export type TradingPairsBacktestTrade = {
  direction:"LONG_SPREAD"|"SHORT_SPREAD";entry_signal_time:string;entry_time:string;
  exit_signal_time:string;exit_time:string;entry_fill_method:"NEXT_BAR_OPEN";
  exit_fill_method:"NEXT_BAR_OPEN"|"FINAL_BAR_CLOSE";entry_zscore:number;exit_zscore:number|null;
  entry_price_a:number;entry_price_b:number;exit_price_a:number;exit_price_b:number;
  holding_bars:number;gross_pnl:number;entry_fees:number;exit_fees:number;
  entry_slippage:number;exit_slippage:number;borrow_cost:number;net_pnl:number;
  net_return_percent_on_pair_notional:number;exit_reason:string;
};
export type TradingPairsBacktestResponse = {
  status:"RESEARCH_BACKTEST"|"NO_TRADES";strategy_id:"pairs_statistical_arbitrage";
  symbols:{leg_a:string;leg_b:string};asset_class:string;timeframe:string;
  data_source:"USER_PROVIDED"|"SYNTHETIC_DEMO";live_market_data:false;
  broker_execution:false;orders_created:false;
  model:{
    id:string;family:string;parameters_fitted_on:string;parameters_refit_during_holdout:false;formal_cointegration_test:"ENGLE_GRANGER_RESIDUAL_ADF";
    cointegration:TradingPairsCointegrationResult;p_value:number|null;
    parameter_stability_test:TradingPairsAnalysisResponse["model"]["parameter_stability_test"];
    multivariate_johansen_test:"NOT_PERFORMED";
  };
  assumptions:{signal_timing:string;entry_and_signal_exits:string;end_of_sample_liquidation:string;intrabar_execution:false;simultaneous_two_leg_fills_assumed:true;short_borrow_available_assumed:boolean;annual_short_borrow_rate_bps:number;costs_per_side_bps_of_gross_pair_notional:{fees:number;slippage:number};gross_pair_notional_per_entry:string;margin_and_collateral_modeled:false;market_impact_and_legging_risk_modeled:false};
  calibration:{bars:number;alpha:number;hedge_ratio_beta:number;beta_stability:TradingPairsAnalysisResponse["calibration"]["beta_stability"];parameter_stability_test:TradingPairsAnalysisResponse["model"]["parameter_stability_test"];spread_mean:number;spread_standard_deviation:number;ar1_phi:number|null;half_life_bars:number|null};
  holdout:{bars:number;start:string;end:string;parameters_refit:false};
  metrics:{initial_equity:number;final_equity:number;net_pnl:number;total_return_percent:number;trade_count:number;win_rate_percent:number;net_profit_factor:number|null;max_mark_to_market_drawdown_percent:number;total_fees:number;total_slippage:number;total_borrow_cost:number;average_holding_bars:number;exposure_percent_of_holdout_bars:number;cost_gate_rejections:number};
  trades:TradingPairsBacktestTrade[];equity_curve:Array<{timestamp:string;equity:number;zscore:number;position:string}>;
  no_trade_reasons:string[];disclaimer:string;
};
export type TradingStrategyInfo = {
  id:string;name:string;status:string;description:string;requirements?:string[];
  category?:string;styles?:string[];asset_classes?:TradingAssetClass[];horizons?:string[];prerequisites?:string[];risk_disclosure?:string;
};
export type TradingMarketInfo = {
  id:TradingAssetClass;label:string;market_types:string[];instrument_types:string[];
  tradable_directly:boolean;contract_metadata_required:boolean;additional_metadata:string[];notes:string;
};
export type TradingStyleInfo = {id:string;label:string;status:string;strategy_ids:string[]};
export type TradingCatalogResponse = {
  catalog_version:string;market_taxonomy:TradingMarketInfo[];trading_styles:TradingStyleInfo[];
  strategies:TradingStrategyInfo[];status_definitions:Record<string,string>;
  unresolved_terms:Record<string,string>;
  execution_policy:{live_brokerage_enabled:boolean;scalping_live_execution_enabled:boolean;arbitrage_realtime_enabled:boolean;market_data_live:boolean;data_policy:string};
  disclaimer:string;
};
export type TradingIntelligenceResponse = {
 status:"ANALYZED"|"NO_TRADE";symbol:string;asset_class:string;timeframe:string;data_source:"USER_PROVIDED"|"SYNTHETIC_DEMO";live_data:false;
 recommendation:"LONG"|"SHORT"|"NO_TRADE";selected_strategy:string|null;selected_strategy_id:string|null;confidence_score:number|null;confidence_semantics:string;
 data_quality:{status:"FRESH"|"STALE"|"FUTURE"|"UNKNOWN";bar_count:number;last_bar_timestamp:string|null;age_seconds:number|null;freshness_threshold_seconds:number;issues:string[];warnings:string[]};
 indicators:{last_close:number|null;ema20:number|null;ema50:number|null;rsi14:number|null;atr14:number|null;atr_percent:number|null;momentum20_percent:number|null;zscore20:number|null;realized_volatility_percent_per_bar:number|null;ema_spread_percent:number|null;market_regime:string};
 strategy_candidates:Array<{strategy_id:string;strategy:string;side:"LONG"|"SHORT";score:number;score_semantics:string;rationale:string}>;
 risk_sizing:{entry_reference_price:number;atr14:number;stop_distance:number;stop_reference_price:number;target_reference_price:number;risk_budget:number;estimated_risk:number;risk_percent_of_equity:number;max_position_notional:number;quantity:number;position_notional:number;position_cap_applied:boolean;assumptions:string[]}|null;
 no_trade_reasons:string[];cost_assumptions:{transaction_cost_bps_round_trip:number;slippage_bps_round_trip:number;total_round_trip_bps:number;signal_edge_proxy_percent:number;edge_proxy_is_forward_forecast:false};disclaimer:string;
};

export type TradingScannerInstrumentInput = {
  symbol:string;asset_class:TradingAssetClass;timeframe:string;bars:TradingCandle[];
  sector?:string|null;issuer?:string|null;
  confirmation_timeframe?:string|null;confirmation_bars?:TradingCandle[]|null;
};
export type TradingScannerExposureInput = {symbol:string;market_value:number;sector?:string|null;issuer?:string|null};
export type TradingScannerCandidate = {
  symbol:string;asset_class:TradingAssetClass;timeframe:string;
  recommendation:"LONG"|"SHORT"|"NO_TRADE";
  pre_portfolio_recommendation:"LONG"|"SHORT"|"NO_TRADE";
  strategy_id:string|null;ranking_score:number|null;score_semantics:string;market_regime:string;
  data_quality:TradingIntelligenceResponse["data_quality"];
  risk_sizing:TradingIntelligenceResponse["risk_sizing"];
  no_trade_reasons:string[];
  multi_timeframe_confirmation:{status:string;timeframe:string|null;recommendation:string|null;selected_strategy_id:string|null;reason:string};
  portfolio_selection:{status:"SELECTED"|"NO_TRADE"|"BLOCKED";reason:string;correlations_to_selected:Array<{symbol:string;correlation:number|null;observations:number;status:"COMPUTED"|"NOT_COMPARABLE"}>};
  risk_control:{status:"PASSED"|"BLOCKED"|"NOT_CONFIGURED"|"NOT_EVALUATED";reason:string;sector_exposure_percent?:number|null;issuer_exposure_percent?:number|null};
  analysis:TradingIntelligenceResponse;
};
export type TradingScannerResponse = {
  status:"SCAN_COMPLETE"|"NO_TRADE";recommendation:"CANDIDATES_SELECTED"|"NO_TRADE";
  data_source:"USER_PROVIDED"|"SYNTHETIC_DEMO";live_data:false;broker_execution:false;
  summary:{universe_size:number;actionable_before_portfolio_constraints:number;selected_count:number;no_trade_or_blocked_count:number;correlation_blocked_count:number;concentration_blocked_count:number;risk_control_blocked_count:number};
  risk_budget_allocation:{total_risk_budget_percent_of_equity:number;selected_risk_budget_percent_of_equity:number;total_position_cap_percent_of_equity:number;per_preliminary_position_risk_budget_percent:number;per_preliminary_position_cap_percent:number;max_active_positions:number};
  portfolio_risk_controls:{status:string;kill_switch_active:boolean;current_drawdown_percent:number|null;max_drawdown_percent:number;max_sector_exposure_percent:number;max_issuer_exposure_percent:number;existing_exposures_supplied:boolean;existing_exposure_count:number;global_block_reasons:string[];exposure_basis:string};
  context_availability:{multi_timeframe:string;correlation:string;event_news:string;live_quotes:string;existing_portfolio_exposure:string};
  correlation_policy:{positive_correlation_threshold:number;negative_correlation_is_not_penalized:boolean;unavailable_correlation:string;limitations:string};
  candidates:TradingScannerCandidate[];disclaimer:string;
};
export type TradingOptionLegInput={instrument_type:"OPTION"|"UNDERLYING";side:"LONG"|"SHORT";quantity:number;multiplier:number;option_type?:"CALL"|"PUT";strike?:number;implied_volatility_percent?:number;market_premium?:number;days_to_expiry?:number};
export type TradingOptionStrategyCatalogEntry = {
  id: string;
  name: string;
  status: "supported" | "supported_limited" | "custom_legs" | string;
  legs: string;
};

export type TradingOptionAnalysisResponse={status:"ANALYZED";symbol:string;strategy_classification:string;expiry_days:number;valuation_horizon_days:number;payoff_curve_kind:"AT_EXPIRY"|"AT_NEAREST_EXPIRY";payoff_curve_note:string;underlying_spot:number;pricing_model:"BLACK_SCHOLES_MERTON_EUROPEAN";theoretical_value_source:string;net_initial_cashflow:number;net_debit:number;net_credit:number;estimated_fees:number;aggregate_greeks:{delta:number|null;gamma:number|null;vega_per_vol_point:number|null;theta_per_day:number|null;rho_per_rate_point:number|null};greeks_note:string;legs:Array<{leg:number;instrument_type:"OPTION"|"UNDERLYING";side:"LONG"|"SHORT";quantity:number;multiplier:number;option_type:"CALL"|"PUT"|null;strike:number|null;implied_volatility_percent:number|null;days_to_expiry:number|null;entry_premium:number;theoretical_value:number;model_minus_entry:number;greeks_per_leg:Record<string,number|null>}>;breakeven_estimates:number[];display_range:{low:number;high:number;points:number};expiry_payoff_curve:Array<{terminal_spot:number;profit_loss:number}>;display_range_summary:{best_profit_in_display_range:number;worst_loss_in_display_range:number;best_terminal_spot_in_display_range:number;worst_terminal_spot_in_display_range:number;warning:string};assumptions:string[];live_quotes:false;broker_execution:false;disclaimer:string};
export type TradingBacktestStrategy = "trend_following"|"momentum"|"mean_reversion"|"breakout";
export type TradingBacktestTrade = {side:"LONG"|"SHORT";entry_timestamp:string;exit_timestamp:string;entry_price:number;exit_price:number;quantity:number;entry_equity:number;entry_notional:number;position_cap_notional:number;risk_budget:number;risk_distance:number;entry_slippage:number;exit_slippage:number;trade_costs:number;gross_pnl:number;entry_fee:number;exit_fee:number;net_pnl:number;return_percent_on_entry_notional:number;holding_bars:number;exit_reason:"STOP"|"TARGET"|"STRATEGY_EXIT"|"END_OF_DATA"};
export type TradingBacktestMetrics = {total_trades:number;winning_trades:number;losing_trades:number;win_rate_percent:number;net_pnl:number;total_return_percent:number;gross_profit:number;gross_loss:number;profit_factor:number|null;expectancy_per_trade:number;max_drawdown_percent:number;total_costs:number;exposure_percent:number;average_holding_bars:number;buy_hold_return_percent:number};
export type TradingBacktestResponse = {status:"BACKTESTED";symbol:string;strategy:TradingBacktestStrategy;asset_class:string;timeframe:string;data_source:"USER_PROVIDED"|"SYNTHETIC_DEMO";bar_count:number;first_timestamp:string;last_timestamp:string;initial_capital:number;ending_equity:number;metrics:TradingBacktestMetrics;trades:TradingBacktestTrade[];equity_curve:Array<{timestamp:string;equity:number}>;assumptions:string[];disclaimer:string};
export type TradingWalkForwardFold = {fold:number;warmup_start:string;test_start:string;test_end:string;out_of_sample_bars:number;trade_count:number;first_trade_entry:string|null;last_trade_exit:string|null;net_pnl:number;return_percent:number;win_rate_percent:number;profit_factor:number|null;max_drawdown_percent:number;exposure_percent:number;total_costs:number;buy_hold_return_percent:number};
export type TradingWalkForwardResponse = {status:"WALK_FORWARD_RESEARCH";symbol:string;strategy:TradingBacktestStrategy;asset_class:string;timeframe:string;data_source:"USER_PROVIDED"|"SYNTHETIC_DEMO";bar_count:number;initial_capital_per_fold:number;warmup_bars:number;folds:TradingWalkForwardFold[];summary:{fold_count:number;total_trades:number;winning_trades:number;net_pnl_sum_independent_folds:number;aggregate_return_percent_independent_folds:number;mean_fold_return_percent:number;median_fold_return_percent:number;positive_fold_rate_percent:number;worst_fold_return_percent:number;worst_fold_max_drawdown_percent:number;total_costs_sum_independent_folds:number;aggregate_gross_profit:number;aggregate_gross_loss:number;aggregate_profit_factor:number|null};methodology:string;disclaimer:string};
export type TradingSensitivityOverrides = {risk_percent?:number;max_position_percent?:number;transaction_cost_bps?:number;slippage_bps?:number};
export type TradingSensitivityMetrics = Pick<TradingBacktestMetrics,"total_trades"|"win_rate_percent"|"net_pnl"|"total_return_percent"|"profit_factor"|"max_drawdown_percent"|"total_costs"|"exposure_percent"|"buy_hold_return_percent">;
export type TradingExecutionSensitivityResponse = {status:"EXECUTION_SENSITIVITY_RESEARCH";symbol:string;strategy:TradingBacktestStrategy;asset_class:string;timeframe:string;data_source:"USER_PROVIDED"|"SYNTHETIC_DEMO";bar_count:number;baseline:{parameters:{risk_percent:number;max_position_percent:number;transaction_cost_bps:number;slippage_bps:number};metrics:TradingSensitivityMetrics};scenarios:Array<{name:string;overrides:TradingSensitivityOverrides;parameters:{risk_percent:number;max_position_percent:number;transaction_cost_bps:number;slippage_bps:number};metrics:TradingSensitivityMetrics;delta_vs_baseline:{net_pnl:number;return_percentage_points:number;max_drawdown_percentage_points:number;total_costs:number;trade_count:number}}>;methodology:string;disclaimer:string};

export type TradingCashAssetClass = "EQUITY"|"ETF"|"INDEX"|"COMMODITY"|"FX"|"CRYPTO";
export type TradingPortfolioInstrumentInput = {symbol:string;asset_class:TradingCashAssetClass;sector?:string|null;issuer?:string|null;bars:TradingCandle[]};
export type TradingSharedCashPortfolioBacktestResponse = {
 status:"SHARED_CASH_PORTFOLIO_BACKTEST_RESEARCH";strategy:TradingBacktestStrategy;timeframe:string;data_source:"USER_PROVIDED"|"SYNTHETIC_DEMO";
 instrument_count:number;bar_count_per_instrument:number;total_input_bars:number;initial_capital:number;ending_equity:number;cash_balance:number;
 risk_percent:number;max_position_percent:number;max_portfolio_exposure_percent:number;
 concentration_limits:{max_sector_exposure_percent:number;max_issuer_exposure_percent:number;observed_max_sector_exposure_percent:number;observed_max_issuer_exposure_percent:number;sector_group_maxima:Array<{sector:string;max_exposure_percent:number}>;issuer_group_maxima:Array<{issuer:string;max_exposure_percent:number}>;sector_metadata_coverage:number;issuer_metadata_coverage:number;metadata_note:string};
 correlation_allocation:{enabled:boolean;penalty:number;lookback_bars:number;minimum_observations:number;cutoff:string;method:string};
 risk_controls:{status:"DISABLED"|"ARMED"|"TRIGGERED";enabled:boolean;max_drawdown_percent:number;trigger_timestamp:string|null;flattened_timestamp:string|null;flattening_method:string;observation_method:string;gap_risk_note:string};
 per_instrument:Array<{symbol:string;asset_class:TradingCashAssetClass;sector:string|null;issuer:string|null;peak_deployed_notional:number;max_exposure_percent:number;realized_net_pnl:number;gross_pnl:number;trade_count:number;winning_trades:number;losing_trades:number;win_rate_percent:number;profit_factor:number|null;total_costs:number;ending_position_value:number}>;
 metrics:{total_trades:number;winning_trades:number;losing_trades:number;win_rate_percent:number;net_pnl:number;total_return_percent:number;gross_profit:number;gross_loss:number;profit_factor:number|null;expectancy_per_trade:number;max_drawdown_percent:number;total_costs:number;average_exposure_percent:number;max_exposure_percent:number;average_cash_percent:number;average_concentration_hhi:number;max_concentration_hhi:number;max_single_symbol_exposure_percent:number;max_sector_exposure_percent:number;max_issuer_exposure_percent:number;max_open_positions:number;blocked_short_signals:number;blocked_entries_count:number;drawdown_guard_triggered:boolean;blocked_entries_after_drawdown_guard:number;configured_max_drawdown_percent:number;equal_weight_buy_hold_return_percent:number};
 trades:Array<TradingBacktestTrade & {symbol:string;asset_class:TradingCashAssetClass;sector:string|null;issuer:string|null;correlation_average_positive:number;correlation_scale_factor:number;sector_scale_factor:number;issuer_scale_factor:number}>;
 blocked_entries:Array<{symbol:string;signal_timestamp:string;execution_timestamp:string;side:"LONG"|"SHORT";reason:string}>;
 equity_curve:Array<{timestamp:string;equity:number;cash_balance:number;gross_exposure:number;gross_exposure_percent:number;open_positions:number;open_risk_amount:number;risk_budget_amount:number;concentration_hhi:number;max_sector_exposure_percent:number;max_issuer_exposure_percent:number;drawdown_peak_equity:number;drawdown_percent:number;drawdown_guard_active:boolean}>;
 correlation_sample_bars:number;correlation_matrix:Array<{symbol:string;correlations:Record<string,number|null>}>;correlation_methodology:string;
 allocation_method:"SHARED_CASH_LONG_ONLY";methodology:string;assumptions:string[];disclaimer:string;
};


export type TradingAlertCondition = "AT_OR_ABOVE"|"AT_OR_BELOW";
export type TradingAlertStatus = "ACTIVE"|"TRIGGERED"|"CANCELLED";
export type TradingAlertSource = "user_provided"|"synthetic_demo"|"paper_fill";
export type TradingAlert = {
  alert_id:number;symbol:string;condition:TradingAlertCondition;threshold:string;label:string;
  status:TradingAlertStatus;created_at:string;updated_at:string;last_price:string|null;
  last_observed_at:string|null;last_source:TradingAlertSource|null;
  triggered_at:string|null;trigger_price:string|null;trigger_source:TradingAlertSource|null;
  trigger_reason:"INITIAL_MARK_ALREADY_MET"|"THRESHOLD_CROSSED"|null;
};
export type TradingAlertEvent = {
  event_id:number;alert_id:number;symbol:string;condition:TradingAlertCondition;threshold:string;
  price:string;observed_at:string;source:TradingAlertSource;
  trigger_reason:"INITIAL_MARK_ALREADY_MET"|"THRESHOLD_CROSSED";
};
export type TradingAlertsResponse = {
  status:"READY";alerts:TradingAlert[];events:TradingAlertEvent[];
  data_source:"USER_MARKS_AND_PAPER_FILLS";live_market_data:false;broker_execution:false;disclaimer:string;
};
export type TradingAlertEvaluation = {
  status:"EVALUATED";symbol:string;price:string;source:"USER_PROVIDED"|"SYNTHETIC_DEMO"|"PAPER_FILL";
  observed_at:string;evaluated_count:number;triggered_count:number;triggered:TradingAlertEvent[];disclaimer:string;
};
export type PaperFillAlertEvaluation = {
  status:"EVALUATED"|"SKIPPED_IDEMPOTENT_REPLAY"|"SKIPPED"|"UNAVAILABLE";
  symbol?:string;source?:"PAPER_FILL";evaluated_count?:number;triggered_count?:number;
  triggered?:TradingAlertEvent[];reason?:string;message?:string;disclaimer?:string;
};
export type PaperMarkAlertEvaluation = {
  symbol:string;status:"EVALUATED"|"SKIPPED"|"UNAVAILABLE";triggered_count:number;
  triggered:TradingAlertEvent[];message?:string;reason?:string;
};
export type PaperMarkToMarketResponse = {
  status:"MARKED";portfolio:PaperPortfolio;risk_controls:PaperDrawdownGuard;
  alert_evaluations:PaperMarkAlertEvaluation[];disclaimer:string;
};

export type PortfolioWorkspaceHolding = {
  holding_id: number;
  name: string;
  quantity: number;
  current_price: number;
  cost_basis: number | null;
  sector: string | null;
  asset_class: string | null;
  created_at: string;
  updated_at: string;
  price_source: "USER_SUPPLIED";
  live_price: false;
};
export type PortfolioWorkspaceResponse = {
  status: "READY";
  mode: "LOCAL_USER_MAINTAINED";
  holdings: PortfolioWorkspaceHolding[];
  holding_count: number;
  live_prices: false;
  broker_connected: false;
  disclaimer: string;
};

export type PortfolioWorkspaceSummary = {
  status: "READY" | "EMPTY";
  valuation_source: "USER_SUPPLIED";
  currency_assumption: "INR";
  holding_count: number;
  cost_basis_known_count: number;
  cost_basis_missing_count: number;
  cost_basis_coverage_percent: number | null;
  market_value: number;
  known_cost_basis: number;
  unrealized_pnl_on_known_cost_basis: number | null;
  unrealized_return_percent_on_known_cost_basis: number | null;
  asset_class_allocation: {label:string;market_value:number;allocation_percent:number}[];
  sector_allocation: {label:string;market_value:number;allocation_percent:number}[];
  concentration: {
    asset_class: {group_count:number;largest_group:string|null;largest_allocation_percent:number|null;herfindahl_index:number|null;effective_group_count:number|null};
    sector: {group_count:number;largest_group:string|null;largest_allocation_percent:number|null;herfindahl_index:number|null;effective_group_count:number|null};
    interpretation: string;
  };
  live_prices: false;
  broker_reconciled: false;
  limitations: string[];
};

export type TradingMarketDataDataset = {
  dataset_id: string;
  symbol: string;
  asset_class: TradingAssetClass;
  timeframe: string;
  source_name: string;
  source_type: "USER_PROVIDED";
  imported_at: string;
  first_timestamp: string;
  last_timestamp: string;
  bar_count: number;
  content_sha256: string;
  gap_count: number;
  live_data: false;
  checksum_verified?: boolean;
};
export type TradingMarketDataDatasetDetail = {
  status: "FOUND" | "INTEGRITY_CHECK_FAILED";
  dataset: TradingMarketDataDataset;
  bars: TradingCandle[];
  checksum_verified: boolean;
  live_data: false;
  disclaimer: string;
};

export type SystemReadiness = {
  status: string;
  app_version: string;
  capabilities: {
    finance_calculators: {status: string; mode: string};
    chat: {status: string; local_model: string};
    knowledge_retrieval: {status: string; mode: string};
    historical_market_data: {status: string; mode: string; live_data: boolean};
    portfolio_workspace: {status: string; mode: string; live_prices: boolean; broker_connected: boolean};
    market_data: {status: string; live_data: boolean};
    trading_analysis: {status: string; synthetic_demo_available: boolean};
    paper_trading: {status: string; broker_connected: boolean};
    broker_execution: {status: string};
    hosted_model_inference: {status: string};
  };
  note: string;
};

export type LocalModelStatus = {
  status: string;
  configured: boolean;
  provider: string;
  endpoint: string | null;
  model_id: string | null;
  probe_performed: boolean;
  completion_verified: boolean;
  model_listed?: boolean;
  completion_chars?: number;
  api_key_required: boolean;
  message: string;
};

export const api = {
  portfolioHoldings: () => request<PortfolioWorkspaceResponse>("/api/v1/portfolio/workspace/holdings"),
  portfolioHoldingsSummary: () => request<PortfolioWorkspaceSummary>("/api/v1/portfolio/workspace/summary"),
  portfolioHoldingCreate: (payload:{name:string;quantity:number;current_price:number;cost_basis?:number|null;sector?:string|null;asset_class?:string|null}) => request<{status:"CREATED";holding:PortfolioWorkspaceHolding;live_prices:false;disclaimer:string}>("/api/v1/portfolio/workspace/holdings",payload),
  portfolioHoldingUpdate: (holdingId:number,payload:{name:string;quantity:number;current_price:number;cost_basis?:number|null;sector?:string|null;asset_class?:string|null}) => request<{status:"UPDATED";holding:PortfolioWorkspaceHolding;live_prices:false}>("/api/v1/portfolio/workspace/holdings/"+holdingId,payload,"PUT"),
  portfolioHoldingDelete: (holdingId:number) => request<{status:"DELETED";holding_id:number}>("/api/v1/portfolio/workspace/holdings/"+holdingId,undefined,"DELETE"),
  portfolioHoldingsClear: () => request<{status:"CLEARED";deleted_count:number;message:string}>("/api/v1/portfolio/workspace/holdings/clear",{confirm:true}),
  systemCapabilities: () => request<SystemCapabilities>("/api/v1/system/capabilities"),
  tradingStrategies: () => request<{strategies:TradingStrategyInfo[]}>("/api/v1/trading-intelligence/strategies"),
  tradingCatalog: () => request<TradingCatalogResponse>("/api/v1/trading-intelligence/catalog"),
  tradingMarketDataImport: (payload:{symbol:string;asset_class:TradingAssetClass;timeframe:string;source_name:string;bars:TradingCandle[]}) => request<{status:"STORED"|"ALREADY_EXISTS";duplicate:boolean;dataset:TradingMarketDataDataset;message:string}>("/api/v1/trading-intelligence/market-data/import",payload),
  tradingMarketDataDatasets: (symbol?:string,limit=50) => request<{status:string;datasets:TradingMarketDataDataset[];live_data:false}>("/api/v1/trading-intelligence/market-data/datasets?limit="+limit+(symbol?"&symbol="+encodeURIComponent(symbol):"")),
  tradingMarketDataDataset: (datasetId:string) => request<TradingMarketDataDatasetDetail>("/api/v1/trading-intelligence/market-data/datasets/"+encodeURIComponent(datasetId)),
  tradingAlerts: (limit=100) => request<TradingAlertsResponse>("/api/v1/trading-intelligence/alerts?limit="+limit),
  tradingAlertCreate: (payload:{symbol:string;condition:TradingAlertCondition;threshold:number;label?:string}) => request<{status:string;alert:TradingAlert;disclaimer:string}>("/api/v1/trading-intelligence/alerts",payload),
  tradingAlertEvaluate: (payload:{symbol:string;price:number;observed_at:string;source:"user_provided"|"synthetic_demo"}) => request<TradingAlertEvaluation>("/api/v1/trading-intelligence/alerts/evaluate",payload),
  tradingAlertRearm: (alertId:number) => request<{status:string;alert:TradingAlert;disclaimer:string}>("/api/v1/trading-intelligence/alerts/"+alertId+"/rearm",{}),
  tradingAlertCancel: (alertId:number) => request<{status:string;alert:TradingAlert}>("/api/v1/trading-intelligence/alerts/"+alertId+"/cancel",{}),
  tradingOptionsCatalog: () => request<{strategies:TradingOptionStrategyCatalogEntry[]}>("/api/v1/trading-intelligence/options/strategies"),
  tradingOptionsAnalyze:(payload:{symbol:string;spot:number;days_to_expiry:number;risk_free_rate_percent:number;dividend_yield_percent:number;display_range_percent:number;curve_points:number;fee_per_unit:number;legs:TradingOptionLegInput[]})=>request<TradingOptionAnalysisResponse>("/api/v1/trading-intelligence/options/analyze",payload),
  tradingPairsAnalyze: (payload:TradingPairsAnalysisPayload) => request<TradingPairsAnalysisResponse>("/api/v1/trading-intelligence/pairs/analyze", payload),
  tradingPairsDiscover: (payload:TradingPairsDiscoveryPayload) => request<TradingPairsDiscoveryResponse>("/api/v1/trading-intelligence/pairs/discover", payload),
  tradingPairsBacktest: (payload:TradingPairsBacktestPayload) => request<TradingPairsBacktestResponse>("/api/v1/trading-intelligence/pairs/backtest", payload),
  tradingScan: (payload: {source:"user_provided"|"synthetic_demo";account_equity:number;risk_percent:number;max_position_percent:number;transaction_cost_bps:number;slippage_bps:number;max_active_positions:number;max_pairwise_correlation:number;max_sector_exposure_percent:number;max_issuer_exposure_percent:number;current_drawdown_percent:number|null;max_drawdown_percent:number;kill_switch_active:boolean;existing_exposures:TradingScannerExposureInput[]|null;instruments:TradingScannerInstrumentInput[]}) => request<TradingScannerResponse>("/api/v1/trading-intelligence/scan", payload),
  tradingAnalyze: (payload: {symbol:string;asset_class:TradingAssetClass;timeframe:string;source:"user_provided"|"synthetic_demo";account_equity:number;risk_percent:number;max_position_percent:number;transaction_cost_bps:number;slippage_bps:number;bars:TradingCandle[]}) => request<TradingIntelligenceResponse>("/api/v1/trading-intelligence/analyze", payload),
  tradingBacktest: (payload: {symbol:string;asset_class:TradingAssetClass;timeframe:string;source:"user_provided"|"synthetic_demo";strategy:TradingBacktestStrategy;initial_capital:number;risk_percent:number;max_position_percent:number;transaction_cost_bps:number;slippage_bps:number;bars:TradingCandle[]}) => request<TradingBacktestResponse>("/api/v1/trading-intelligence/backtest", payload),
  tradingWalkForward: (payload: {symbol:string;asset_class:TradingAssetClass;timeframe:string;source:"user_provided"|"synthetic_demo";strategy:TradingBacktestStrategy;initial_capital:number;risk_percent:number;max_position_percent:number;transaction_cost_bps:number;slippage_bps:number;bars:TradingCandle[];folds:number;warmup_bars:number}) => request<TradingWalkForwardResponse>("/api/v1/trading-intelligence/walk-forward", payload),
  tradingExecutionSensitivity: (payload: {symbol:string;asset_class:TradingAssetClass;timeframe:string;source:"user_provided"|"synthetic_demo";strategy:TradingBacktestStrategy;initial_capital:number;risk_percent:number;max_position_percent:number;transaction_cost_bps:number;slippage_bps:number;bars:TradingCandle[];scenarios:Array<{name:string;risk_percent?:number;max_position_percent?:number;transaction_cost_bps?:number;slippage_bps?:number}>}) => request<TradingExecutionSensitivityResponse>("/api/v1/trading-intelligence/execution-sensitivity", payload),
  tradingPortfolioBacktest: (payload: {timeframe:string;source:"user_provided"|"synthetic_demo";strategy:TradingBacktestStrategy;initial_capital:number;risk_percent:number;max_position_percent:number;max_portfolio_exposure_percent:number;max_drawdown_percent:number;max_sector_exposure_percent:number;max_issuer_exposure_percent:number;correlation_penalty:number;correlation_lookback_bars:number;transaction_cost_bps:number;slippage_bps:number;instruments:TradingPortfolioInstrumentInput[]}) => request<TradingSharedCashPortfolioBacktestResponse>("/api/v1/trading-intelligence/shared-cash-backtest", payload),
  cyclicStress: (payload: CyclicStressPayload) => request<CyclicStressResponse>("/api/v1/research/portfolio-risk/cyclic/propagate", payload),
  health: () => request<{status: string; mode: string; version: string}>("/health"),
  localModelStatus: (probe = false) => request<LocalModelStatus>("/api/v1/system/local-model-status" + (probe ? "?probe=true" : "")),
  systemReadiness: () => request<SystemReadiness>("/api/v1/system/readiness"),
  knowledgeSearch: (payload: {query: string; top_k?: number}) => request<KnowledgeSearchResponse>("/api/v1/knowledge/search", payload),
  conceptResearch: (payload: {text: string; mode?: "english"|"multilingual"; top_k?: number}) => request<ConceptResearchResponse>("/api/v1/research/concepts", payload),
  provenanceRank: (payload: ProvenanceRankPayload) => request<ProvenanceRankResponse>("/api/v1/research/provenance/rank", payload),
  provenanceTemporalCheck: (payload: TemporalCheckPayload) => request<TemporalCheckResponse>("/api/v1/research/provenance/temporal-check", payload),
  provenanceStore: (payload: ProvenanceRankPayload) => request<ProvenanceStoreResponse>("/api/v1/research/provenance/store", payload),
  provenanceRecords: (query = "", limit = 20) => request<ProvenanceStoredListResponse>(`/api/v1/research/provenance/records?q=${encodeURIComponent(query)}&limit=${limit}`),
  provenanceRecord: (evidenceId: string) => request<ProvenanceStoredDetailResponse>(`/api/v1/research/provenance/records/${encodeURIComponent(evidenceId)}`),

  chat: (text: string, language = "Auto-detect", persona: "neutral"|"hype"|"stern" = "neutral") => request<ChatResponse>("/api/v1/chat", {text, language, persona}),
  emi: (payload: {principal: number; annual_rate: number; tenure_months: number}) => request<APIResponse>("/api/v1/finance/emi", payload),
  sip: (payload: {monthly_investment: number; annual_return: number; years: number}) => request<APIResponse>("/api/v1/finance/sip", payload),
  compound: (payload: {principal: number; annual_rate: number; years: number; compounding_frequency: number}) => request<APIResponse>("/api/v1/finance/compound-interest", payload),
  budget: (payload: {monthly_income: number; monthly_savings_goal?: number; monthly_expenses: Record<string, number>}) => request<{status: string; result: BudgetResult; disclaimer: string}>("/api/v1/finance/budget", payload),
  portfolio: (payload: {assets: Array<{name: string; quantity: number; current_price: number; cost_basis?: number; sector?: string; asset_class?: string}>; periodic_returns?: number[]; risk_free_rate_annual?: number; periods_per_year?: number}) => request<APIResponse>("/api/v1/portfolio/analyze", payload),
  rebalancePortfolio: (payload: {assets:Array<{name:string;quantity:number;current_price:number}>;target_weights:Record<string,number>;cost_assumptions?:RebalanceCostAssumptions}) => request<RebalancePlanApiResponse>("/api/v1/portfolio/rebalance-plan", payload),
  stressPortfolio: (payload: {scenario_name:string;assets:Array<{name:string;quantity:number;current_price:number;sector?:string;asset_class?:string}>;market_shock_percent?:number;sector_shocks?:Record<string,number>;asset_class_shocks?:Record<string,number>;holding_shocks?:Record<string,number>}) => request<StressTestResult>("/api/v1/portfolio/stress-test", payload),
  reverseStressPortfolio: (payload: {scenario_name:string;target_loss_percent:number;assets:Array<{name:string;quantity:number;current_price:number;sector?:string;asset_class?:string}>;market_shock_bounds?:[number,number];sector_shocks?:Record<string,number>;asset_class_shocks?:Record<string,number>;holding_shocks?:Record<string,number>}) => request<ReverseStressResult>("/api/v1/portfolio/reverse-stress-test", payload),
  paperPortfolio: () => request<PaperPortfolio>("/api/v1/paper-trading/portfolio"),
  paperControl: () => request<PaperTradingControl>("/api/v1/paper-trading/control"),
  paperSetControl: (payload: {enabled:boolean;confirm?:boolean;reason?:string}) => request<PaperTradingControl>("/api/v1/paper-trading/control", payload),
  paperConfigureDrawdownGuard: (max_drawdown_percent:number) => request<PaperTradingControl>("/api/v1/paper-trading/risk/drawdown-guard", {max_drawdown_percent}),
  paperConfigureConcentrationLimits: (max_sector_exposure_percent:number,max_issuer_exposure_percent:number) => request<PaperTradingControl>("/api/v1/paper-trading/risk/concentration-limits", {max_sector_exposure_percent,max_issuer_exposure_percent}),
  paperSetInstrumentMetadata: (payload:{symbol:string;sector?:string;issuer?:string}) => request<{status:string;symbol:string;sector:string|null;issuer:string|null;risk_controls:PaperConcentrationLimits;disclaimer:string}>("/api/v1/paper-trading/instruments/metadata", payload),
  paperMarkToMarket: (prices:Record<string,number>) => request<PaperMarkToMarketResponse>("/api/v1/paper-trading/mark-to-market", {prices}),
  paperAcknowledgeDrawdownGuard: (confirm:boolean) => request<PaperTradingControl>("/api/v1/paper-trading/risk/acknowledge", {confirm}),
  paperOrders: (limit = 200) => request<{orders: PaperOrder[]}>("/api/v1/paper-trading/orders?limit=" + limit),
  paperStatistics: () => request<PaperStatistics>("/api/v1/paper-trading/summary"),
  paperJournal: (limit = 100) => request<PaperJournalResponse>("/api/v1/paper-trading/journal?limit=" + limit),
  paperJournalCreate: (payload:PaperJournalPayload) => request<{status:string;entry:PaperJournalEntry}>("/api/v1/paper-trading/journal",payload),
  paperJournalUpdate: (journalId:number,payload:PaperJournalUpdatePayload) => request<{status:string;entry:PaperJournalEntry}>("/api/v1/paper-trading/journal/" + journalId + "/update",payload),
  paperAttribution: () => request<PaperJournalAttribution>("/api/v1/paper-trading/attribution"),
  paperJournalExportUrl: () => API_BASE_URL + "/api/v1/paper-trading/journal/export",
  paperOrder: (payload: {symbol: string; side: "BUY"|"SELL"; quantity: number; price: number; client_order_id?: string; sector?:string; issuer?:string}) => request<{status: string; order: PaperOrder & {idempotency_replayed?:boolean;sector?:string|null;issuer?:string|null}; portfolio: PaperPortfolio; alert_evaluation:PaperFillAlertEvaluation}>("/api/v1/paper-trading/orders", payload),
  paperReset: (confirm: boolean) => request<{status: string; cash_balance: string; message: string}>("/api/v1/paper-trading/reset", {confirm}),
  paperExportUrl: () => `${API_BASE_URL}/api/v1/paper-trading/export`,
  paperImport: (snapshot: unknown, confirm: boolean) => request<{status:string;order_count:number;starting_cash:string;cash_balance:string;message:string}>("/api/v1/paper-trading/import", {snapshot, confirm}),

};

export type KnowledgeDocumentProvenance = {
  evidence_id: string;
  content_sha256: string;
  retrieved_at: string;
  source_uri: string;
  identity_method: "sha256_source_uri_and_content";
  external_source_verified: false;
  disclaimer: string;
};
export type KnowledgeDocumentTemporal = {
  document_date: string | null;
  date_source: "corpus_metadata" | "missing";
  date_verified: false;
  age_days: number | null;
  freshness_score: number | null;
  freshness_state: "FRESH" | "AGING" | "STALE" | "FUTURE" | "UNKNOWN";
  freshness_window_days: number;
  validity_state: "CURRENT" | "NOT_YET_VALID" | "EXPIRED" | "UNSPECIFIED";
  valid_from: string | null;
  valid_until: string | null;
  warnings: string[];
};
export type KnowledgeDocument = {
  document_id: number;
  title: string;
  source: string;
  date: string;
  url?: string | null;
  text: string;
  lexical_score?: number | null;
  semantic_score?: number | null;
  fused_score: number;
  retrieval_method: string;
  retrieval_warning?: string | null;
  provenance?: KnowledgeDocumentProvenance | null;
  temporal?: KnowledgeDocumentTemporal | null;
};
export type KnowledgeSearchResponse = {
  status: "RETRIEVED" | "NO_EVIDENCE";
  query: string;
  retrieval_method: string;
  retrieval_warning?: string | null;
  evidence_count: number;
  documents: KnowledgeDocument[];
  disclaimer: string;
};
