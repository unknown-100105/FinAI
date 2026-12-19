import { useState, type FormEvent } from "react";
import { Database, Layers, Play } from "lucide-react";
import { api, type TradingBacktestStrategy, type TradingCandle, type TradingSharedCashPortfolioBacktestResponse, type TradingPortfolioInstrumentInput } from "../api/client";

function demoBars(count: number, slope: number, phase: number, base: number, start: number, interval: number): TradingCandle[] {
  const rows: TradingCandle[] = [];
  let previous = base;
  for (let index = 0; index < count; index += 1) {
    const close = base + slope * index + Math.sin(index / 4 + phase) * base * 0.006;
    const open = previous;
    rows.push({
      open: Number(open.toFixed(4)),
      high: Number((Math.max(open, close) + base * 0.004).toFixed(4)),
      low: Number((Math.min(open, close) - base * 0.004).toFixed(4)),
      close: Number(close.toFixed(4)),
      volume: 1000 + index * 25,
      timestamp: new Date(start + index * interval).toISOString(),
    });
    previous = close;
  }
  return rows;
}

const format = (value: number | null | undefined, digits = 2) =>
  value == null ? "—" : Number(value).toLocaleString("en-IN", { maximumFractionDigits: digits });
const currency = (value: number | null | undefined) =>
  value == null ? "—" : new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 2 }).format(value);

export default function PortfolioBacktestPanel() {
  const [strategy, setStrategy] = useState<TradingBacktestStrategy>("momentum");
  const [timeframe, setTimeframe] = useState("1d");
  const [capital, setCapital] = useState("100000");
  const [risk, setRisk] = useState("1");
  const [positionCap, setPositionCap] = useState("20");
  const [portfolioExposureCap, setPortfolioExposureCap] = useState("80");
  const [drawdownGuard, setDrawdownGuard] = useState("10");
  const [sectorCap, setSectorCap] = useState("35");
  const [issuerCap, setIssuerCap] = useState("15");
  const [correlationPenalty, setCorrelationPenalty] = useState("0.5");
  const [correlationLookback, setCorrelationLookback] = useState("60");
  const [fees, setFees] = useState("10");
  const [slippage, setSlippage] = useState("15");
  const [json, setJson] = useState("");
  const [synthetic, setSynthetic] = useState(false);
  const [result, setResult] = useState<TradingSharedCashPortfolioBacktestResponse | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  function loadDemo() {
    const intervals: Record<string, number> = {
      "1m": 60000, "5m": 300000, "15m": 900000, "1h": 3600000,
      "4h": 14400000, "1d": 86400000, "1w": 604800000, "1mo": 2592000000,
    };
    const interval = intervals[timeframe] || 86400000;
    const start = Date.now() - 99 * interval;
    const instruments: TradingPortfolioInstrumentInput[] = [
      { symbol: "NIFTY-DEMO", asset_class: "INDEX", sector: "BROAD_MARKET", bars: demoBars(100, 0.22, 0, 22000, start, interval) },
      { symbol: "BANKNIFTY-DEMO", asset_class: "INDEX", sector: "FINANCIALS", bars: demoBars(100, 0.30, 1.2, 47000, start, interval) },
      { symbol: "GOLD-DEMO", asset_class: "COMMODITY", sector: "PRECIOUS_METALS", bars: demoBars(100, 0.12, 2.1, 6200, start, interval) },
    ];
    setJson(JSON.stringify(instruments, null, 2));
    setSynthetic(true);
    setResult(null);
    setError("");
  }

  async function run(e: FormEvent) {
    e.preventDefault();
    setResult(null);
    setError("");
    let instruments: TradingPortfolioInstrumentInput[];
    try {
      const parsed: unknown = JSON.parse(json);
      if (!Array.isArray(parsed)) throw new Error("Portfolio data must be a JSON array of instruments.");
      instruments = parsed as TradingPortfolioInstrumentInput[];
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Invalid portfolio JSON.");
      return;
    }
    setBusy(true);
    try {
      setResult(await api.tradingPortfolioBacktest({
        timeframe,
        source: synthetic ? "synthetic_demo" : "user_provided",
        strategy,
        initial_capital: Number(capital),
        risk_percent: Number(risk),
        max_position_percent: Number(positionCap),
        max_portfolio_exposure_percent: Number(portfolioExposureCap),
        max_drawdown_percent: Number(drawdownGuard),
        max_sector_exposure_percent: Number(sectorCap),
        max_issuer_exposure_percent: Number(issuerCap),
        correlation_penalty: Number(correlationPenalty),
        correlation_lookback_bars: Number(correlationLookback),
        transaction_cost_bps: Number(fees),
        slippage_bps: Number(slippage),
        instruments,
      }));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Portfolio backtest failed.");
    } finally {
      setBusy(false);
    }
  }

  const curve = result?.equity_curve ?? [];
  const minimum = curve.length ? Math.min(...curve.map(point => point.equity)) : 0;
  const maximum = curve.length ? Math.max(...curve.map(point => point.equity)) : 1;
  const points = curve.map((point, index) => {
    const x = (curve.length <= 1 ? 0 : index / (curve.length - 1) * 620).toFixed(2);
    const y = (170 - (point.equity - minimum) / (maximum - minimum || 1) * 150).toFixed(2);
    return x + "," + y;
  }).join(" ");

  return <section className="panel ti-backtest-results">
    <div className="panel-title-row">
      <div><p className="eyebrow">MULTI-ASSET PORTFOLIO RESEARCH</p><h2>Portfolio backtesting</h2></div>
      <span className="mode-tag"><Layers size={14} /> Shared cash · long only</span>
    </div>
    <p className="disclaimer-text">Run one strategy across 2–8 synchronized instruments using one cash balance. New entries share the aggregate stop-risk budget and are pro-rated against cash and total exposure limits. Short signals are blocked; derivatives are excluded.</p>
    <form className="ti-form" onSubmit={run}>
      <div className="ti-form-grid">
        <label className="field"><span>Strategy</span><select value={strategy} onChange={event => setStrategy(event.target.value as TradingBacktestStrategy)}>
          <option value="trend_following">Trend following</option><option value="momentum">Momentum</option><option value="mean_reversion">Mean reversion</option><option value="breakout">Breakout</option>
        </select></label>
        <label className="field"><span>Timeframe</span><select value={timeframe} onChange={event => setTimeframe(event.target.value)}>
          {["1m", "5m", "15m", "1h", "4h", "1d", "1w", "1mo"].map(value => <option key={value}>{value}</option>)}
        </select></label>
        <label className="field"><span>Initial portfolio capital (₹)</span><input type="number" min="0.02" step="0.01" value={capital} onChange={event => setCapital(event.target.value)} /></label>
        <label className="field"><span>Portfolio risk budget (%)</span><input type="number" min="0.01" max="2" step="0.01" value={risk} onChange={event => setRisk(event.target.value)} /></label>
        <label className="field"><span>Max position per symbol (%)</span><input type="number" min="0.01" max="100" step="0.01" value={positionCap} onChange={event => setPositionCap(event.target.value)} /></label>
        <label className="field"><span>Max portfolio gross exposure (%)</span><input type="number" min="0.01" max="100" step="0.01" value={portfolioExposureCap} onChange={event => setPortfolioExposureCap(event.target.value)} /></label>
        <label className="field"><span>Portfolio drawdown kill switch (%) · 0 disables</span><input type="number" min="0" max="100" step="0.1" value={drawdownGuard} onChange={event => setDrawdownGuard(event.target.value)} /></label>
        <label className="field"><span>Maximum sector exposure (%)</span><input type="number" min="0.01" max="100" step="0.1" value={sectorCap} onChange={event => setSectorCap(event.target.value)} /></label>
        <label className="field"><span>Maximum issuer exposure (%)</span><input type="number" min="0.01" max="100" step="0.1" value={issuerCap} onChange={event => setIssuerCap(event.target.value)} /></label>
        <label className="field"><span>Positive-correlation risk penalty (0–1)</span><input type="number" min="0" max="1" step="0.05" value={correlationPenalty} onChange={event => setCorrelationPenalty(event.target.value)} /></label>
        <label className="field"><span>Correlation lookback (returns)</span><input type="number" min="20" max="252" step="1" value={correlationLookback} onChange={event => setCorrelationLookback(event.target.value)} /></label>
        <label className="field"><span>Fees round trip (bps)</span><input type="number" min="0" max="5000" step="0.1" value={fees} onChange={event => setFees(event.target.value)} /></label>
        <label className="field"><span>Slippage round trip (bps)</span><input type="number" min="0" max="5000" step="0.1" value={slippage} onChange={event => setSlippage(event.target.value)} /></label>
      </div>
      <div className="ti-candle-actions">
        <button type="button" className="secondary-button" onClick={loadDemo}><Database size={15} /> Load 3-asset synthetic demo</button>
        <span>{json.trim() ? json.trim().length.toLocaleString() + " JSON characters" : "No portfolio data loaded"}</span>
      </div>
      <label className="field ti-bars"><span>Portfolio instruments JSON (symbol, asset_class, optional sector/issuer, bars)</span>
        <textarea value={json} onChange={event => { setJson(event.target.value); setSynthetic(false); setResult(null); }} rows={12} placeholder='[{"symbol":"ABC","asset_class":"EQUITY","bars":[...]}]' />
      </label>
      <div className="ti-candle-actions">
        <button type="submit" className="primary-button ti-analyze" disabled={busy || !json.trim()}><Play size={15} />{busy ? "Backtesting portfolio…" : "Run portfolio backtest"}</button>
      </div>
    </form>
    {error && <div className="error-banner ti-error" role="alert">{error}</div>}
    {result && <>
      <div className="ti-backtest-metrics">
        {[
          ["Instruments", format(result.instrument_count, 0)],
          ["Net P/L", currency(result.metrics.net_pnl)],
          ["Portfolio return", format(result.metrics.total_return_percent) + "%"],
          ["Maximum drawdown", format(result.metrics.max_drawdown_percent) + "%"],
          ["Trades", format(result.metrics.total_trades, 0)],
          ["Win rate", format(result.metrics.win_rate_percent) + "%"],
          ["Profit factor", format(result.metrics.profit_factor)],
          ["Execution costs", currency(result.metrics.total_costs)],
          ["Max gross exposure", format(result.metrics.max_exposure_percent) + "%"],
          ["Blocked short signals", format(result.metrics.blocked_short_signals, 0)],
          ["Max concentration HHI", format(result.metrics.max_concentration_hhi, 4)],
          ["Max sector exposure", format(result.metrics.max_sector_exposure_percent) + "%"],
          ["Max issuer exposure", format(result.metrics.max_issuer_exposure_percent) + "%"],
          ["Correlation penalty", format(result.correlation_allocation.penalty, 2)],
          ["Drawdown guard", result.risk_controls.status],
        ].map(([label, value]) => <div className="result-tile" key={label}><span>{label}</span><strong>{value}</strong></div>)}
      </div>
      <p className="disclaimer-text">Drawdown guard: {result.risk_controls.status} · limit {format(result.risk_controls.max_drawdown_percent)}% · trigger {result.risk_controls.trigger_timestamp ?? "not triggered"} · flatten {result.risk_controls.flattened_timestamp ?? "not applicable"}. {result.risk_controls.gap_risk_note}</p>
      <div className="ti-backtest-chart">
        <div className="panel-title-row"><h3>Aggregated portfolio equity</h3><span className="muted">{result.bar_count_per_instrument} synchronized bars</span></div>
        <svg viewBox="0 0 640 180" role="img" aria-label="Aggregated portfolio equity curve"><polyline points={points} fill="none" stroke="currentColor" strokeWidth="2" /></svg>
        <div className="ti-chart-labels"><span>{currency(minimum)}</span><span>{currency(maximum)}</span></div>
      </div>
      <div className="table-wrap">
        <div className="panel-title-row"><h3>Historical return correlation</h3><span className="muted">{result.correlation_sample_bars} return observations</span></div>
        <table><thead><tr><th>Instrument</th>{result.per_instrument.map(item => <th key={item.symbol}>{item.symbol}</th>)}</tr></thead>
          <tbody>{result.correlation_matrix.map(row => <tr key={row.symbol}><td>{row.symbol}</td>{result.per_instrument.map(item => <td key={item.symbol}>{row.correlations[item.symbol] == null ? "—" : format(row.correlations[item.symbol], 4)}</td>)}</tr>)}</tbody>
        </table>
        <p className="disclaimer-text">{result.correlation_methodology}</p>
      </div>
      <div className="table-wrap"><table><thead><tr><th>Instrument</th><th>Class</th><th>Sector</th><th>Issuer</th><th>Peak deployed</th><th>Peak exposure</th><th>Trades</th><th>Realized P/L</th><th>Win rate</th><th>Costs</th></tr></thead>
        <tbody>{result.per_instrument.map(item => <tr key={item.symbol}><td>{item.symbol}</td><td>{item.asset_class}</td><td>{item.sector ?? "Unclassified"}</td><td>{item.issuer ?? "Unknown"}</td><td>{currency(item.peak_deployed_notional)}</td><td>{format(item.max_exposure_percent)}%</td><td>{format(item.trade_count, 0)}</td><td>{currency(item.realized_net_pnl)}</td><td>{format(item.win_rate_percent)}%</td><td>{currency(item.total_costs)}</td></tr>)}</tbody>
      </table></div>
      <div className="table-wrap"><table><thead><tr><th>Symbol</th><th>Side</th><th>Entry</th><th>Exit</th><th>Net P/L</th><th>Reason</th></tr></thead>
        <tbody>{result.trades.slice(-12).reverse().map((trade, index) => <tr key={trade.symbol + "-" + trade.entry_timestamp + "-" + index}><td>{trade.symbol}</td><td>{trade.side}</td><td>{trade.entry_timestamp.slice(0, 10)}</td><td>{trade.exit_timestamp.slice(0, 10)}</td><td>{currency(trade.net_pnl)}</td><td>{trade.exit_reason}</td></tr>)}</tbody>
      </table>{result.trades.length === 0 && <p className="muted">No trades were generated for these settings.</p>}</div>
      <div className="table-wrap">
        <div className="panel-title-row"><h3>Concentration controls</h3><span className="muted">Explicit metadata only</span></div>
        <p className="disclaimer-text">Sector cap {format(result.concentration_limits.max_sector_exposure_percent)}% · issuer cap {format(result.concentration_limits.max_issuer_exposure_percent)}%. Metadata coverage: {result.concentration_limits.sector_metadata_coverage}/{result.instrument_count} sectors and {result.concentration_limits.issuer_metadata_coverage}/{result.instrument_count} issuers. {result.concentration_limits.metadata_note}</p>
        <p className="disclaimer-text">Correlation-aware sizing: {result.correlation_allocation.enabled ? "enabled" : "disabled"} · penalty {format(result.correlation_allocation.penalty, 2)} · {result.correlation_allocation.lookback_bars} return observations. {result.correlation_allocation.method}</p>
      </div>
      <p className="disclaimer-text">{result.methodology} {result.disclaimer} Blocked entries: {result.metrics.blocked_entries_count}; blocked short signals: {result.metrics.blocked_short_signals}.</p>
    </>}
  </section>;
}
