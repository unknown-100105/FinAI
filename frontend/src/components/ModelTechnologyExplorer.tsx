import { useEffect, useMemo, useState } from "react";
import { Activity, AlertCircle, BrainCircuit, CheckCircle2, Cloud, Cpu, ShieldCheck } from "lucide-react";
import {
  getModelTechnologyTaxonomy,
  getTradingModelSelection,
  type ModelProfileId,
  type ModelTaskId,
  type ModelTechnologyTaxonomy,
  type TradingModelSelection,
} from "../api/models";
import { api, type LocalModelStatus } from "../api/client";
import "./ModelTechnologyExplorer.css";

const TASKS: Array<{ id: ModelTaskId; label: string }> = [
  { id: "RISK_SIZING", label: "Risk sizing and position limits" },
  { id: "TECHNICAL_SCREENING", label: "Technical screening and signals" },
  { id: "VOLATILITY_ESTIMATION", label: "Volatility estimation" },
  { id: "FORECASTING", label: "Time-series forecasting" },
  { id: "RETRIEVAL", label: "Financial evidence retrieval" },
  { id: "PORTFOLIO_OPTIMIZATION", label: "Portfolio optimization" },
  { id: "SYSTEMIC_RISK", label: "Systemic and causal risk research" },
  { id: "MULTILINGUAL_EXPLANATION", label: "Multilingual finance explanation" },
  { id: "FRAUD_ANOMALY_RESEARCH", label: "Fraud and anomaly research" },
  { id: "STRATEGY_SUITABILITY", label: "Strategy suitability ranking" },
  { id: "OPTIONS_RISK_ANALYSIS", label: "Options risk and Greeks" },
  { id: "ARBITRAGE_SCREENING", label: "Arbitrage screening" },
  { id: "BACKTEST_VALIDATION", label: "Backtest validation" },
  { id: "EVENT_CONTEXT", label: "News and event context" },
];

const PROFILES: Array<{ id: ModelProfileId; label: string; description: string }> = [
  { id: "BALANCED", label: "Recommended / Best for Me", description: "Reliability, quality and cost balance" },
  { id: "FAST", label: "Fast / Low-resource", description: "Lightweight deterministic paths" },
  { id: "RESEARCH", label: "High-accuracy / Research", description: "Expose candidates, do not auto-promote them" },
  { id: "OFFLINE", label: "Offline-only", description: "No remote inference" },
];

function statusLabel(value: string) {
  return value.replaceAll("_", " ").toLowerCase();
}

export default function ModelTechnologyExplorer() {
  const [task, setTask] = useState<ModelTaskId>("RISK_SIZING");
  const [profile, setProfile] = useState<ModelProfileId>("BALANCED");
  const [taxonomy, setTaxonomy] = useState<ModelTechnologyTaxonomy | null>(null);
  const [selection, setSelection] = useState<TradingModelSelection | null>(null);
  const [query, setQuery] = useState("");
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const [localModel, setLocalModel] = useState<LocalModelStatus | null>(null);
  const [probingModel, setProbingModel] = useState(false);

  useEffect(() => {
    let cancelled = false;
    setBusy(true);
    setError("");
    Promise.all([
      getModelTechnologyTaxonomy(),
      getTradingModelSelection(task, profile),
      api.localModelStatus(),
    ]).then(([catalogue, recommendation, localRuntime]) => {
      if (cancelled) return;
      setTaxonomy(catalogue);
      setSelection(recommendation);
      setLocalModel(localRuntime);
    }).catch((reason: unknown) => {
      if (cancelled) return;
      setError(reason instanceof Error ? reason.message : "Could not load model-selection evidence.");
    }).finally(() => {
      if (!cancelled) setBusy(false);
    });
    return () => { cancelled = true; };
  }, [task, profile]);

  async function probeLocalModel() {
    setProbingModel(true);
    setError("");
    try {
      setLocalModel(await api.localModelStatus(true));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Local model probe failed.");
    } finally {
      setProbingModel(false);
    }
  }

  const filteredCategories = useMemo(() => {
    const categories = taxonomy?.categories ?? [];
    const needle = query.trim().toLowerCase();
    if (!needle) return categories;
    return categories.filter(item =>
      item.category.toLowerCase().includes(needle) ||
      item.status.toLowerCase().includes(needle) ||
      item.rationale.toLowerCase().includes(needle)
    );
  }, [taxonomy, query]);

  return (
    <section className="model-explorer">
      <div className="model-explorer-hero">
        <div>
          <p className="model-explorer-eyebrow"><BrainCircuit size={14} /> MODEL & TECHNOLOGY EXPLORER</p>
          <h1>Why FinAI selects each engine</h1>
          <p>AI/model families are separate from trading strategies. This workspace shows the server-side recommendation, alternatives, evidence requirements and limits. It does not download weights or authorize trades.</p>
        </div>
        <div className="model-explorer-hero-icon"><ShieldCheck size={28} /></div>
      </div>

      {localModel && (
        <article className="model-explorer-card model-explorer-criteria model-runtime-status">
          <div className="model-explorer-card-head">
            <span>Local language-model runtime</span>
            <span className={"model-explorer-status " + localModel.status.toLowerCase().replaceAll("_", "-")}>{statusLabel(localModel.status)}</span>
          </div>
          <p>{localModel.message}</p>
          {localModel.configured && <p className="model-explorer-muted">Endpoint: {localModel.endpoint} · Model ID: {localModel.model_id}</p>}
          {!localModel.configured && (
            <div className="model-explorer-callout">
              <strong>Enable keyless local inference</strong>
              <code>$env:FINAI_LOCAL_LLM_BASE_URL = "http://127.0.0.1:11434/v1"</code>
              <code>$env:FINAI_LOCAL_LLM_MODEL = "your-local-model-id"</code>
              <span>Start an OpenAI-compatible local model server first, set these variables in the backend terminal, then restart FinAI. No cloud API key is used.</span>
            </div>
          )}
          {localModel.configured && <><button type="button" className="secondary-button" onClick={probeLocalModel} disabled={probingModel}>{probingModel ? "Probing local model…" : "Probe local model"}</button><p className="model-explorer-muted">The probe checks the model list and sends a fixed, non-sensitive prompt to confirm a real chat completion. It does not measure answer quality or financial accuracy.</p></>}
        </article>
      )}

      <div className="model-explorer-controls">
        <label>
          <span>Analysis task</span>
          <select value={task} onChange={event => setTask(event.target.value as ModelTaskId)}>
            {TASKS.map(item => <option key={item.id} value={item.id}>{item.label}</option>)}
          </select>
        </label>
        <label>
          <span>Selection profile</span>
          <select value={profile} onChange={event => setProfile(event.target.value as ModelProfileId)}>
            {PROFILES.map(item => <option key={item.id} value={item.id}>{item.label}</option>)}
          </select>
        </label>
        <div className="model-explorer-profile-note">
          {PROFILES.find(item => item.id === profile)?.description}
        </div>
      </div>

      {error && <div className="model-explorer-error"><AlertCircle size={16} /> {error}</div>}
      {busy && <div className="model-explorer-loading"><Activity size={16} /> Loading selection rationale and taxonomy…</div>}

      {!busy && selection && (
        <>
          <div className="model-explorer-grid">
            <article className="model-explorer-card model-explorer-primary">
              <div className="model-explorer-card-head">
                <span>Selected computational engine</span>
                <span className={"model-explorer-status " + selection.availability.toLowerCase()}>{statusLabel(selection.availability)}</span>
              </div>
              <h2>{selection.selected_engine.replaceAll("_", " ")}</h2>
              <p className="model-explorer-family">{selection.engine_family} · {selection.evidence_level.replaceAll("_", " ")}</p>
              <p>{selection.reason}</p>
              <div className="model-explorer-callout">
                <strong>Why this choice?</strong>
                <span>{selection.validation_required}</span>
              </div>
            </article>

            <article className="model-explorer-card">
              <div className="model-explorer-card-head"><span>Alternatives considered</span><Cpu size={16} /></div>
              {selection.alternatives.length ? (
                <ul className="model-explorer-list">{selection.alternatives.map(item => <li key={item}>{item.replaceAll("_", " ")}</li>)}</ul>
              ) : <p>No alternative engine is registered for this task.</p>}
              <div className="model-explorer-callout">
                <strong>Override boundary</strong>
                <span>{selection.override_policy.note}</span>
              </div>
            </article>

            <article className="model-explorer-card">
              <div className="model-explorer-card-head"><span>Hardware and deployment</span><Cloud size={16} /></div>
              <p className="model-explorer-device">{selection.hardware_policy.device}</p>
              <div className="model-explorer-facts">
                <span><CheckCircle2 size={14} /> Client model downloads: {selection.hardware_policy.client_model_downloads ? "allowed" : "disabled"}</span>
                <span><CheckCircle2 size={14} /> Local inference runtime required: {selection.hardware_policy.local_inference_runtime_required ? "yes" : "no"}</span>
                <span><CheckCircle2 size={14} /> Remote inference optional: {selection.hardware_policy.remote_inference_optional ? "yes" : "no"}</span>
              </div>
              <p className="model-explorer-muted">{selection.hardware_policy.cpu_fallback}</p>
            </article>

            <article className="model-explorer-card">
              <div className="model-explorer-card-head"><span>Measured resources</span><Activity size={16} /></div>
              <div className="model-explorer-metrics">
                <div><strong>{selection.resource_measurement.cpu ?? "Not measured"}</strong><span>CPU</span></div>
                <div><strong>{selection.resource_measurement.ram_mb ?? "Not measured"}</strong><span>RAM MB</span></div>
                <div><strong>{selection.resource_measurement.vram_mb ?? "Not measured"}</strong><span>VRAM MB</span></div>
                <div><strong>{selection.resource_measurement.latency_ms ?? "Not measured"}</strong><span>Latency ms</span></div>
              </div>
              <p className="model-explorer-muted">{selection.resource_measurement.note}</p>
              <p className="model-explorer-muted">Benchmark evidence: {selection.evidence}</p>
            </article>
          </div>

          <article className="model-explorer-card model-explorer-criteria">
            <div className="model-explorer-card-head"><span>Selection criteria</span><CheckCircle2 size={16} /></div>
            <div className="model-explorer-chips">{selection.selection_criteria.map(item => <span key={item}>{item.replaceAll("_", " ")}</span>)}</div>
            <p><strong>Profile priority:</strong> {selection.profile_tradeoff.priority.replaceAll("_", " ")}</p>
            <p>{selection.profile_tradeoff.tradeoff}</p>
            <p className="model-explorer-muted">Trading strategy registry remains separate: {selection.model_vs_strategy.strategy_selection_authority}. Live trading enabled: {selection.live_trading_enabled ? "yes" : "no"}.</p>
          </article>
        </>
      )}

      <section className="model-explorer-taxonomy">
        <div className="model-explorer-taxonomy-head">
          <div>
            <p className="model-explorer-eyebrow">REFERENCE CATALOGUE</p>
            <h2>32 AI and intelligence categories</h2>
            <p>{taxonomy?.implementation_rule ?? "Catalog membership is not an implementation claim."}</p>
          </div>
          <input aria-label="Filter model categories" placeholder="Filter categories…" value={query} onChange={event => setQuery(event.target.value)} />
        </div>
        {taxonomy?.catalogue_only && <p className="model-explorer-catalogue-note">Catalogue only — these are not all installed, trained, benchmarked or loaded together.</p>}
        <div className="model-explorer-category-grid">
          {filteredCategories.map(item => (
            <details className="model-explorer-category" key={item.category}>
              <summary>
                <span>{item.category}</span>
                <em>{statusLabel(item.status)}</em>
              </summary>
              <p>{item.rationale}</p>
            </details>
          ))}
        </div>
        {taxonomy && (
          <div className="model-explorer-unresolved">
            <strong>Unresolved scope terms are preserved literally</strong>
            {Object.entries(taxonomy.unresolved_terms).map(([term, note]) => <p key={term}><b>{term}</b>: {note}</p>)}
          </div>
        )}
      </section>
      <p className="model-explorer-disclaimer">Recommendations are selection metadata, not model performance evidence or trading signals. Hosted inference is unavailable unless enabled by trusted server-side configuration. All risk controls and deterministic finance calculations remain authoritative.</p>
    </section>
  );
}
