import { useState } from "react";
import { Activity, AlertTriangle, Play, RefreshCw } from "lucide-react";
import { api, type TradingPairsAnalysisPayload, type TradingPairsAnalysisResponse, type TradingPairsBacktestPayload, type TradingPairsBacktestResponse, type TradingPairsDiscoveryPayload, type TradingPairsDiscoveryResponse } from "../api/client";
import "./PairsResearchPanel.css";

function syntheticPair(symbolA = "ALPHA", symbolB = "BETA", seedValue = 20261203, meanReverting = true): TradingPairsAnalysisPayload {
  const legA: TradingPairsAnalysisPayload["leg_a"]["bars"] = [];
  const legB: TradingPairsAnalysisPayload["leg_b"]["bars"] = [];
  const start = Date.now() - 119 * 86400000;
  let previousA = 120;
  let previousB = 100;
  let residual = 0;
  let seed = seedValue;
  for (let index = 0; index < 120; index += 1) {
    const logB = Math.log(100) + 0.001 * index + 0.02 * Math.sin(index / 8);
    seed = (1664525 * seed + 1013904223) % 4294967296;
    const innovation = (seed / 4294967296 - 0.5) * 0.004;
    residual = meanReverting ? 0.6 * residual + innovation : residual + innovation * 0.35;
    if (meanReverting && index >= 112) residual = 0.003 + (index - 112) * 0.0018;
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
    leg_a: { symbol: symbolA, bars: legA },
    leg_b: { symbol: symbolB, bars: legB },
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
const fmtP = (value: number | null | undefined, digits = 6) => {
  if (value == null || !Number.isFinite(value)) return "—";
  const threshold = 10 ** -digits;
  return value < threshold ? `<${threshold.toFixed(digits)}` : value.toFixed(digits);
};

export default function PairsResearchPanel() {
  const [payloadText, setPayloadText] = useState(() => JSON.stringify(syntheticPair(), null, 2));
  const [result, setResult] = useState<TradingPairsAnalysisResponse | null>(null);
  const [discovery, setDiscovery] = useState<TradingPairsDiscoveryResponse | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [backtestBusy, setBacktestBusy] = useState(false);
  const [borrowAssumed, setBorrowAssumed] = useState(false);
  const [borrowRate, setBorrowRate] = useState(250);
  const [backtest, setBacktest] = useState<TradingPairsBacktestResponse | null>(null);

  function loadDemo() {
    setPayloadText(JSON.stringify(syntheticPair(), null, 2));
    setResult(null);
    setDiscovery(null);
    setBacktest(null);
    setError("");
  }

  function loadDiscoveryDemo() {
    const payload: TradingPairsDiscoveryPayload = {
      pairs: [syntheticPair(), syntheticPair("GAMMA", "DELTA", 20261204, false)],
      false_discovery_rate: 0.05,
    };
    setPayloadText(JSON.stringify(payload, null, 2));
    setResult(null);
    setDiscovery(null);
    setBacktest(null);
    setError("");
  }

  async function runPairedBacktest() {
    setError("");
    setBacktest(null);
    setDiscovery(null);
    let payload: TradingPairsAnalysisPayload;
    try {
      const parsed: unknown = JSON.parse(payloadText);
      if (!parsed || typeof parsed !== "object") throw new Error("Pair input must be a JSON object.");
      if ("pairs" in parsed) throw new Error("Paired backtest accepts one pair object, not a pair-universe payload.");
      payload = parsed as TradingPairsAnalysisPayload;
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Invalid pair JSON.");
      return;
    }
    const requestPayload: TradingPairsBacktestPayload = {
      ...payload,
      short_borrow_available: borrowAssumed,
      annual_borrow_rate_bps: borrowRate,
      stop_z: Math.max(4, payload.entry_z + 0.5),
      max_holding_bars: 30,
      initial_equity: 100000,
    };
    setBacktestBusy(true);
    try {
      setBacktest(await api.tradingPairsBacktest(requestPayload));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Paired backtest failed.");
    } finally {
      setBacktestBusy(false);
    }
  }

  async function runAnalysis() {
    setError("");
    setResult(null);
    setDiscovery(null);
    setBacktest(null);
    let parsed: unknown;
    try {
      parsed = JSON.parse(payloadText);
      if (!parsed || typeof parsed !== "object") throw new Error("Pair input must be a JSON object.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Invalid pair JSON.");
      return;
    }
    setBusy(true);
    try {
      if ("pairs" in parsed) {
        setDiscovery(await api.tradingPairsDiscover(parsed as TradingPairsDiscoveryPayload));
      } else {
        setResult(await api.tradingPairsAnalyze(parsed as TradingPairsAnalysisPayload));
      }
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
      <span className="mode-tag">Research only · No orders</span>
    </div>
    <div className="pairs-warning" role="note">
      <AlertTriangle size={16}/>
      <span>Engle–Granger is tested on calibration bars only; the holdout is not refit. Single-pair diagnostics are unadjusted. Paste a predefined pair universe to apply conservative Benjamini–Yekutieli false-discovery-rate correction before screening several pairs. Borrow, margin, funding, taxes, liquidity and legging risk are not modeled.</span>
    </div>
    <label className="field pairs-json">
      <span>Single pair JSON or pair-universe JSON · synchronized instruments · 60–500 candles each</span>
      <textarea rows={14} value={payloadText} spellCheck={false} onChange={event => { setPayloadText(event.target.value); setResult(null); setBacktest(null); }}/>
    </label>
    <div className="pairs-actions">
      <button type="button" onClick={loadDemo}><RefreshCw size={14}/> Load synthetic pair</button>
      <button type="button" onClick={loadDiscoveryDemo}><RefreshCw size={14}/> Load pair-universe demo</button>
      <button type="button" className="primary-button" onClick={runAnalysis} disabled={busy}>
        <Play size={14}/> {busy ? "Evaluating…" : "Run pairs diagnostic"}
      </button>
      <button type="button" onClick={runPairedBacktest} disabled={backtestBusy}>
        <Activity size={14}/> {backtestBusy ? "Backtesting…" : "Run paired holdout backtest"}
      </button>
    </div>
    <div className="pairs-backtest-controls">
      <label><input type="checkbox" checked={borrowAssumed} onChange={event => setBorrowAssumed(event.target.checked)}/> Assume a short locate is available for this research simulation</label>
      <label>Annualized borrow rate (bps)<input type="number" min="0" max="50000" step="25" value={borrowRate} onChange={event => setBorrowRate(Number(event.target.value))}/></label>
      <span>Borrow availability is a user assumption, not a broker locate. No margin or collateral is modeled.</span>
    </div>
    {error && <p className="error-banner" role="alert">{error}</p>}
    {discovery && <div className="pairs-discovery">
      <div className="pairs-result-heading">
        <div><span className="eyebrow">PREDEFINED PAIR FAMILY · FDR CONTROL</span><h3>Pair-universe discovery</h3></div>
        <span className="mode-tag">{discovery.status.replace("_", " ")}</span>
      </div>
      <div className="pairs-metrics">
        <div><span>Input pairs</span><strong>{discovery.input_pair_count}</strong></div>
        <div><span>Test family</span><strong>{discovery.family_complete ? "Complete" : "Incomplete"}</strong></div>
        <div><span>Valid p-values</span><strong>{discovery.tested_hypothesis_count}</strong></div>
        <div><span>Raw p &lt; 0.05</span><strong>{discovery.raw_five_percent_rejections}</strong></div>
        <div><span>BY FDR significant</span><strong>{discovery.fdr_significant_count}</strong></div>
        <div><span>Eligible candidates</span><strong>{discovery.candidate_count}</strong></div>
        <div><span>Target FDR q</span><strong>{fmt(discovery.false_discovery_rate * 100, 1)}%</strong></div>
      </div>
      <div className="pairs-universe-manifest">
        <div><span>Membership digest</span><code title={discovery.universe_manifest.membership_sha256}>{discovery.universe_manifest.membership_sha256.slice(0, 18)}…</code></div>
        <div><span>Request digest</span><code title={discovery.universe_manifest.request_sha256}>{discovery.universe_manifest.request_sha256.slice(0, 18)}…</code></div>
        <p>{discovery.universe_manifest.pair_count} normalized unordered pairs · evaluated {new Date(discovery.analysis_as_of).toLocaleString()} · pre-registration not verified</p>
      </div>
      <div className="pairs-trade-table-wrap"><table className="pairs-trade-table">
        <thead><tr><th>Pair</th><th>Raw p</th><th>BH q</th><th>BY q</th><th>BY gate</th><th>HAC break p</th><th>HAC gate</th><th>Recommendation</th></tr></thead>
        <tbody>{discovery.results.map(item => <tr key={item.symbols.leg_a + "/" + item.symbols.leg_b}>
          <td>{item.symbols.leg_a} / {item.symbols.leg_b}</td>
          <td>{fmtP(item.multiple_testing.raw_p_value, 5)}</td>
          <td>{fmtP(item.multiple_testing.bh_adjusted_p_value, 5)}</td>
          <td>{fmtP(item.multiple_testing.by_adjusted_p_value, 5)}</td>
          <td>{item.multiple_testing.status === "APPLIED" ? (item.multiple_testing.fdr_significant ? "PASS" : "FAIL") : "UNAVAILABLE"}</td>
          <td>{fmtP(item.model.parameter_stability_test.p_value, 6)}</td>
          <td>{item.model.parameter_stability_test.status.replace(/_/g, " ")}</td>
          <td>{item.recommendation.replace("_", " ")}</td>
        </tr>)}</tbody>
      </table></div>
      <p className="muted">BY is the conservative decision gate under arbitrary dependence; BH is displayed for comparison only. Predefine the point-in-time universe before inspecting p-values to limit selection bias.</p>
      {discovery.warnings.length > 0 && <p className="muted">{discovery.warnings.join(" · ")}</p>}
      <p className="disclaimer-text">{discovery.disclaimer}</p>
    </div>}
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
        <div><span>Engle–Granger p-value</span><strong>{fmtP(result.model.cointegration.p_value, 5)} · {result.model.cointegration.status}</strong></div>
        <div><span>Calibration beta drift</span><strong>{fmt(result.calibration.beta_stability.relative_drift_percent, 1)}% · {result.calibration.beta_stability.status}</strong></div>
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
        <strong>Formal cointegration · Engle–Granger residual ADF</strong>
        <span>Statistic {fmt(result.model.cointegration.statistic, 4)} · 5% critical value {fmt(result.model.cointegration.critical_values?.five_percent, 4)} · AIC lag selection · calibration-only sample ({result.model.cointegration.sample_bars} bars)</span>
        <strong>Calibration sensitivity · split-window beta drift</strong>
        <span>First-half β {fmt(result.calibration.beta_stability.first_window_beta, 5)} · second-half β {fmt(result.calibration.beta_stability.second_window_beta, 5)} · caution above {fmt(result.calibration.beta_stability.caution_threshold_percent, 0)}% drift; NO_TRADE above {fmt(result.calibration.beta_stability.no_trade_threshold_percent, 0)}%</span>
        <strong>Parameter stability · fixed-midpoint HAC Wald</strong>
        <span>χ² {fmt(result.model.parameter_stability_test.statistic, 4)} · p {fmtP(result.model.parameter_stability_test.p_value, 6)} · {result.model.parameter_stability_test.status.replace(/_/g, " ")} · Newey–West max lag {fmt(result.model.parameter_stability_test.maxlags, 0)} · split at {new Date(result.model.parameter_stability_test.break_timestamp).toLocaleString()}</span>
        <strong>Frozen holdout diagnostics</strong>
        <span>Calibration ended {new Date(result.calibration.end).toLocaleString()} · holdout ended {new Date(result.holdout.end).toLocaleString()}</span>
        <span>Mean holdout z-score {fmt(result.holdout.mean_spread_zscore, 4)} · holdout z-score σ {fmt(result.holdout.spread_zscore_standard_deviation, 4)}</span>
        <span>Entry-threshold excursions {result.holdout.threshold_excursions} · mean absolute z change/bar {fmt(result.holdout.mean_absolute_zscore_change_per_bar, 4)}</span>
      </div>
      {result.no_trade_reasons.length > 0 && <ul className="pairs-reasons">{result.no_trade_reasons.map(reason => <li key={reason}>{reason}</li>)}</ul>}
      {result.warnings.length > 0 && <p className="muted">{result.warnings.join(" · ")}</p>}
      <p className="disclaimer-text">{result.disclaimer}</p>
    </>}
    {backtest && <div className="pairs-backtest-result">
      <div className="pairs-result-heading">
        <div><span className="eyebrow">RESEARCH ONLY · FIXED HEDGE RATIO</span><h3>Paired holdout backtest</h3></div>
        <span className="mode-tag">{backtest.status.replace("_", " ")}</span>
      </div>
      <div className="pairs-metrics">
        <div><span>Engle–Granger p-value</span><strong>{fmtP(backtest.model.cointegration.p_value, 5)} · {backtest.model.cointegration.status}</strong></div>
        <div><span>Net return</span><strong>{fmt(backtest.metrics.total_return_percent, 3)}%</strong></div>
        <div><span>Calibration beta drift</span><strong>{fmt(backtest.calibration.beta_stability.relative_drift_percent, 1)}% · {backtest.calibration.beta_stability.status}</strong></div>
        <div><span>HAC break test</span><strong>{fmtP(backtest.model.parameter_stability_test.p_value, 6)} · {backtest.model.parameter_stability_test.status.replace(/_/g, " ")}</strong></div>
        <div><span>Net P/L</span><strong>{fmt(backtest.metrics.net_pnl, 2)}</strong></div>
        <div><span>Closed trades</span><strong>{backtest.metrics.trade_count}</strong></div>
        <div><span>Win rate</span><strong>{fmt(backtest.metrics.win_rate_percent, 1)}%</strong></div>
        <div><span>Max marked drawdown</span><strong>{fmt(backtest.metrics.max_mark_to_market_drawdown_percent, 2)}%</strong></div>
        <div><span>Borrow cost</span><strong>{fmt(backtest.metrics.total_borrow_cost, 2)}</strong></div>
      </div>
      {backtest.no_trade_reasons.length > 0 && <ul className="pairs-reasons">{backtest.no_trade_reasons.map(reason => <li key={reason}>{reason}</li>)}</ul>}
      {backtest.trades.length > 0 && <div className="pairs-trade-table-wrap"><table className="pairs-trade-table">
        <thead><tr><th>Direction</th><th>Entry</th><th>Exit</th><th>Bars</th><th>Net P/L</th><th>Exit reason</th></tr></thead>
        <tbody>{backtest.trades.map((trade, index) => <tr key={trade.entry_time + index}>
          <td>{trade.direction.replace("_", " ")}</td><td>{new Date(trade.entry_time).toLocaleDateString()}</td>
          <td>{new Date(trade.exit_time).toLocaleDateString()}</td><td>{trade.holding_bars}</td>
          <td>{fmt(trade.net_pnl, 2)}</td><td>{trade.exit_reason}</td>
        </tr>)}</tbody>
      </table></div>}
      <p className="disclaimer-text">{backtest.disclaimer}</p>
    </div>}
  </section>;
}
