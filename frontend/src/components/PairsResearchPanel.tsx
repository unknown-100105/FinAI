import { useState } from "react";
import { Activity, AlertTriangle, Play, RefreshCw } from "lucide-react";
import { api, type TradingPairsAnalysisPayload, type TradingPairsAnalysisResponse } from "../api/client";
import "./PairsResearchPanel.css";

function syntheticPair(): TradingPairsAnalysisPayload {
  const legA: TradingPairsAnalysisPayload["leg_a"]["bars"] = [];
  const legB: TradingPairsAnalysisPayload["leg_b"]["bars"] = [];
  const start = Date.now() - 119 * 86400000;
  let previousA = 120;
  let previousB = 100;
  let residual = 0;
  for (let index = 0; index < 120; index += 1) {
    const logB = Math.log(100) + 0.001 * index + 0.02 * Math.sin(index / 8);
    residual = 0.8 * residual + 0.0015 * Math.sin(index * 2.31) + 0.0008 * Math.cos(index * 1.17);
    if (index >= 112) residual = 0.003 + (index - 112) * 0.0018;
    const closeB = Math.exp(logB);
    const closeA = Math.exp(Math.log(1.2) + 1.15 * logB + residual);
    const timestamp = new Date(start + index * 86400000).toISOString();
    legA.push({
      open: previousA, high: Math.max(previousA, closeA) * 1.002,
      low: Math.min(previousA, closeA) * 0.998, close: closeA,
      volume: 1200 + index, timestamp,
    });
    legB.push({
      open: previousB, high: Math.max(previousB, closeB) * 1.002,
      low: Math.min(previousB, closeB) * 0.998, close: closeB,
      volume: 1000 + index, timestamp,
    });
    previousA = closeA;
    previousB = closeB;
  }
  return {
    leg_a: { symbol: "ALPHA", bars: legA },
    leg_b: { symbol: "BETA", bars: legB },
    asset_class: "EQUITY",
    timeframe: "1d",
    source: "synthetic_demo",
    calibration_bars: 80,
    entry_z: 2,
    exit_z: 0.5,
    transaction_cost_bps: 2,
    slippage_bps: 2,
  };
}

const fmt = (value: number | null | undefined, digits = 3) =>
  value == null ? "—" : Number(value).toFixed(digits);

export default function PairsResearchPanel() {
  const [payloadText, setPayloadText] = useState(() => JSON.stringify(syntheticPair(), null, 2));
  const [result, setResult] = useState<TradingPairsAnalysisResponse | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  function loadDemo() {
    setPayloadText(JSON.stringify(syntheticPair(), null, 2));
    setResult(null);
    setError("");
  }

  async function runAnalysis() {
    setError("");
    setResult(null);
    let payload: TradingPairsAnalysisPayload;
    try {
      const parsed: unknown = JSON.parse(payloadText);
      if (!parsed || typeof parsed !== "object") throw new Error("Pair input must be a JSON object.");
      payload = parsed as TradingPairsAnalysisPayload;
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Invalid pair JSON.");
      return;
    }
    setBusy(true);
    try {
      setResult(await api.tradingPairsAnalyze(payload));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Pairs diagnostic failed.");
    } finally {
      setBusy(false);
    }
  }

  return <section className="panel pairs-research">
    <div className="pairs-heading">
      <div>
        <p className="eyebrow">CLASSICAL STATISTICS · FIXED HOLDOUT</p>
        <h2>Pairs research lab</h2>
        <p className="muted">OLS log-price hedge ratio, residual z-score and AR(1) half-life. Research diagnostics only.</p>
      </div>
      <span className="mode-tag">No orders · No cointegration claim</span>
    </div>
    <div className="pairs-warning" role="note">
      <AlertTriangle size={16}/>
      <span>Fit parameters use only the calibration window; the later holdout is scored without refitting. This does not perform a formal cointegration test or model borrow, margin, funding, taxes, liquidity or legging risk.</span>
    </div>
    <label className="field pairs-json">
      <span>Pair payload JSON · two synchronized instruments · 60–500 candles each</span>
      <textarea rows={14} value={payloadText} spellCheck={false} onChange={event => { setPayloadText(event.target.value); setResult(null); }}/>
    </label>
    <div className="pairs-actions">
      <button type="button" onClick={loadDemo}><RefreshCw size={14}/> Load synthetic pair</button>
      <button type="button" className="primary-button" onClick={runAnalysis} disabled={busy}>
        <Play size={14}/> {busy ? "Evaluating…" : "Run pairs diagnostic"}
      </button>
    </div>
    {error && <p className="error-banner" role="alert">{error}</p>}
    {result && <>
      <div className="pairs-result-heading">
        <div>
          <span className={"pairs-recommendation " + result.recommendation.toLowerCase()}>{result.recommendation.replace("_", " ")}</span>
          <h3>{result.symbols.leg_a} / {result.symbols.leg_b}</h3>
          <p className="muted">{result.asset_class} · {result.timeframe} · {result.data_source}</p>
        </div>
        <span className="mode-tag">{result.data_quality.status} data</span>
      </div>
      <div className="pairs-metrics">
        <div><span>OLS hedge ratio β</span><strong>{fmt(result.calibration.hedge_ratio_beta, 5)}</strong></div>
        <div><span>Current spread z-score</span><strong>{fmt(result.holdout.current_spread_zscore, 4)}</strong></div>
        <div><span>AR(1) half-life</span><strong>{fmt(result.calibration.half_life_bars, 2)} bars</strong></div>
        <div><span>Convergence proxy</span><strong>{fmt(result.cost_assumptions.convergence_proxy_bps_per_gross_pair_notional, 2)} bps</strong></div>
        <div><span>Estimated pair costs</span><strong>{fmt(result.cost_assumptions.estimated_pair_round_trip_cost_bps, 2)} bps</strong></div>
        <div><span>Holdout observations</span><strong>{result.holdout.bars}</strong></div>
      </div>
      {result.signal.leg_directions && <div className="pairs-legs">
        <div><strong>Leg A · {result.symbols.leg_a}</strong><span>{result.signal.leg_directions.leg_a}</span></div>
        <div><strong>Leg B · {result.symbols.leg_b}</strong><span>{result.signal.leg_directions.leg_b}</span></div>
        <p>Indicative notional hedge ratio B:A = {fmt(result.signal.notional_hedge_ratio_leg_b_to_leg_a, 5)}. Share ratio B:A = {fmt(result.signal.share_quantity_ratio_leg_b_to_leg_a, 5)}. No quantities or orders are generated.</p>
      </div>}
      <div className="pairs-holdout">
        <strong>Frozen holdout diagnostics</strong>
        <span>Calibration ended {new Date(result.calibration.end).toLocaleString()} · holdout ended {new Date(result.holdout.end).toLocaleString()}</span>
        <span>Mean holdout z-score {fmt(result.holdout.mean_spread_zscore, 4)} · holdout z-score σ {fmt(result.holdout.spread_zscore_standard_deviation, 4)}</span>
        <span>Entry-threshold excursions {result.holdout.threshold_excursions} · mean absolute z change/bar {fmt(result.holdout.mean_absolute_zscore_change_per_bar, 4)}</span>
      </div>
      {result.no_trade_reasons.length > 0 && <ul className="pairs-reasons">{result.no_trade_reasons.map(reason => <li key={reason}>{reason}</li>)}</ul>}
      {result.warnings.length > 0 && <p className="muted">{result.warnings.join(" · ")}</p>}
      <p className="disclaimer-text">{result.disclaimer}</p>
    </>}
  </section>;
}
