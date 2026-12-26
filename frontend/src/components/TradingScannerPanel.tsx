import { useEffect, useState } from "react";
import { api, type TradingScannerExposureInput, type TradingScannerInstrumentInput, type TradingScannerResponse, type TradingMarketDataDataset } from "../api/client";
import "./TradingScannerPanel.css";

function demoBars(base:number, drift:number, amplitude:number, phase:number) {
  const rows = [];
  let previous = base;
  const now = Date.now() - 86400000;
  for (let i = 0; i < 80; i++) {
    const close = base + drift * i + Math.sin(i / 4 + phase) * amplitude + Math.cos(i / 8 + phase) * amplitude * 0.35;
    const open = previous;
    rows.push({
      open:Number(open.toFixed(4)),
      high:Number((Math.max(open, close) + amplitude * 0.45).toFixed(4)),
      low:Number((Math.min(open, close) - amplitude * 0.45).toFixed(4)),
      close:Number(close.toFixed(4)),
      volume:1000 + i * 23,
      timestamp:new Date(now - (79 - i) * 86400000).toISOString()
    });
    previous = close;
  }
  return rows;
}

function demoUniverse():TradingScannerInstrumentInput[] {
  return [
    {symbol:"NIFTY",asset_class:"INDEX",timeframe:"1d",sector:"Index",issuer:"NSE Indices",bars:demoBars(24000,28,85,0.2)},
    {symbol:"RELIANCE",asset_class:"EQUITY",timeframe:"1d",sector:"Energy",issuer:"Reliance Industries",bars:demoBars(1400,-1.7,13,1.8)},
    {symbol:"GOLD",asset_class:"COMMODITY",timeframe:"1d",sector:"Commodity",issuer:"Gold",bars:demoBars(6500,3.8,24,3.1)},
    {symbol:"BTC-USD",asset_class:"CRYPTO",timeframe:"1d",sector:"Crypto",issuer:"Bitcoin",bars:demoBars(60000,55,520,4.4)}
  ];
}

const fmt = (value:number|null|undefined, digits=3) => value == null ? "—" : Number(value).toFixed(digits);

export default function TradingScannerPanel() {
  const [source,setSource] = useState<"synthetic_demo"|"user_provided">("synthetic_demo");
  const [json,setJson] = useState(() => JSON.stringify(demoUniverse(),null,2));
  const [equity,setEquity] = useState("100000");
  const [risk,setRisk] = useState("1");
  const [cap,setCap] = useState("20");
  const [fees,setFees] = useState("10");
  const [slippage,setSlippage] = useState("15");
  const [maxPositions,setMaxPositions] = useState("3");
  const [maxCorrelation,setMaxCorrelation] = useState("0.90");
  const [maxSectorExposure,setMaxSectorExposure] = useState("100");
  const [maxIssuerExposure,setMaxIssuerExposure] = useState("100");
  const [currentDrawdown,setCurrentDrawdown] = useState("0");
  const [maxDrawdown,setMaxDrawdown] = useState("0");
  const [killSwitch,setKillSwitch] = useState(false);
  const [existingExposuresJson,setExistingExposuresJson] = useState("");
  const [result,setResult] = useState<TradingScannerResponse|null>(null);
  const [error,setError] = useState("");
  const [busy,setBusy] = useState(false);
  const [paperLoading,setPaperLoading] = useState(false);
  const [paperAccountStatus,setPaperAccountStatus] = useState("");
  const [savedDatasets,setSavedDatasets] = useState<TradingMarketDataDataset[]>([]);
  const [selectedDatasetIds,setSelectedDatasetIds] = useState<string[]>([]);
  const [datasetLoading,setDatasetLoading] = useState(false);
  const [datasetStatus,setDatasetStatus] = useState("");


  useEffect(() => {
    api.tradingMarketDataDatasets(undefined, 100)
      .then(response => setSavedDatasets(response.datasets))
      .catch(error => setDatasetStatus(error instanceof Error ? error.message : "Could not list local OHLCV datasets."));
  }, []);

  async function loadSavedUniverse() {
    setError("");
    setDatasetStatus("");
    if (selectedDatasetIds.length < 2 || selectedDatasetIds.length > 10) {
      setError("Select between 2 and 10 saved datasets for a multi-market scan.");
      return;
    }
    setDatasetLoading(true);
    try {
      const loaded = await Promise.all(selectedDatasetIds.map(async datasetId => {
        const response = await api.tradingMarketDataDataset(datasetId);
        if (response.status !== "FOUND" || !response.checksum_verified) {
          throw new Error("A selected dataset failed checksum verification.");
        }
        if (response.bars.length < 50) {
          throw new Error(response.dataset.symbol + " has fewer than 50 candles; it cannot enter the scanner.");
        }
        const bars = response.bars.slice(-500);
        return {
          symbol: response.dataset.symbol,
          asset_class: response.dataset.asset_class,
          timeframe: response.dataset.timeframe,
          bars,
        } satisfies TradingScannerInstrumentInput;
      }));
      const symbols = loaded.map(item => item.symbol.toUpperCase());
      if (new Set(symbols).size !== symbols.length) {
        throw new Error("The scanner accepts one dataset per symbol. Select different symbols.");
      }
      setJson(JSON.stringify(loaded, null, 2));
      setSource("user_provided");
      setResult(null);
      setDatasetStatus(
        "Loaded " + loaded.length + " checksum-verified local datasets as user-provided history. "
        + "At most the latest 500 candles per instrument were selected. Sector/issuer labels must be added separately when concentration caps require them."
      );
    } catch (error) {
      setError(error instanceof Error ? error.message : "Could not load saved datasets into the scanner.");
    } finally {
      setDatasetLoading(false);
    }
  }

  async function loadPaperAccountRisk() {
    setError("");
    setPaperLoading(true);
    try {
      const [portfolio,control] = await Promise.all([api.paperPortfolio(),api.paperControl()]);
      const exposures:TradingScannerExposureInput[] = portfolio.positions.map(position => ({
        symbol:position.symbol,
        market_value:Number(position.market_value),
        sector:position.sector ?? null,
        issuer:position.issuer ?? null
      }));
      setEquity(portfolio.equity);
      setExistingExposuresJson(JSON.stringify(exposures,null,2));
      setMaxSectorExposure(control.concentration_limits.max_sector_exposure_percent);
      setMaxIssuerExposure(control.concentration_limits.max_issuer_exposure_percent);
      setCurrentDrawdown(control.drawdown_guard.current_drawdown_percent);
      setMaxDrawdown(control.drawdown_guard.enabled ? control.drawdown_guard.max_drawdown_percent : "0");
      setKillSwitch(!control.enabled || control.drawdown_guard.status==="TRIGGERED");
      setPaperAccountStatus(
        `Loaded ${exposures.length} open paper positions. Price source: ${portfolio.price_source}. ${control.drawdown_guard.valuation_note}`
      );
      setResult(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load the local paper-account risk state.");
    } finally {
      setPaperLoading(false);
    }
  }

  function loadSample() {
    setJson(JSON.stringify(demoUniverse(),null,2));
    setSource("synthetic_demo");
    setResult(null);
    setError("");
  }

  async function runScan() {
    setError("");
    setResult(null);
    let instruments:TradingScannerInstrumentInput[];
    let existingExposures:TradingScannerExposureInput[]|null = null;
    try {
      const parsed:unknown = JSON.parse(json);
      if (!Array.isArray(parsed)) throw new Error("Scanner input must be a JSON array of instruments.");
      instruments = parsed as TradingScannerInstrumentInput[];
      if (existingExposuresJson.trim()) {
        const exposures:unknown = JSON.parse(existingExposuresJson);
        if (!Array.isArray(exposures)) throw new Error("Existing exposures must be a JSON array.");
        existingExposures = exposures as TradingScannerExposureInput[];
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Invalid scanner JSON.");
      return;
    }
    setBusy(true);
    try {
      setResult(await api.tradingScan({
        source,account_equity:Number(equity),risk_percent:Number(risk),
        max_position_percent:Number(cap),transaction_cost_bps:Number(fees),
        slippage_bps:Number(slippage),max_active_positions:Number(maxPositions),
        max_pairwise_correlation:Number(maxCorrelation),
        max_sector_exposure_percent:Number(maxSectorExposure),max_issuer_exposure_percent:Number(maxIssuerExposure),
        current_drawdown_percent:Number(maxDrawdown)>0?Number(currentDrawdown):null,
        max_drawdown_percent:Number(maxDrawdown),kill_switch_active:killSwitch,
        existing_exposures:existingExposures,instruments
      }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Scanner request failed.");
    } finally {
      setBusy(false);
    }
  }

  return <section className="panel tis-panel">
    <div className="tis-heading">
      <div><p className="eyebrow">CROSS-MARKET · BATCH SCREEN</p><h2>Multi-market scanner</h2>
        <p className="muted">Rank caller-supplied markets, confirm higher timeframes and divide one shared risk budget.</p></div>
      <span className="mode-tag">No live data · No orders</span>
    </div>
    <div className="ti-safety"><strong>Data boundary</strong><span>Default bars are synthetic. Replace them with timestamped OHLCV from a source you trust and select User provided. Event/news feeds remain unavailable. Use Load paper-account risk to import local paper positions and guard state; no live brokerage holdings are fetched.</span></div>
    <div className="tis-saved-universe">
      <label className="field">
        <span>Saved historical datasets (select 2–10 different symbols)</span>
        <select multiple size={5} value={selectedDatasetIds} onChange={event=>setSelectedDatasetIds(Array.from(event.currentTarget.selectedOptions,option=>option.value))}>
          {savedDatasets.map(item=><option key={item.dataset_id} value={item.dataset_id}>{item.symbol} · {item.timeframe} · {item.bar_count} bars · {item.source_name}</option>)}
        </select>
      </label>
      <div className="tis-saved-universe-actions">
        <button type="button" onClick={()=>void loadSavedUniverse()} disabled={datasetLoading||selectedDatasetIds.length<2||selectedDatasetIds.length>10}>{datasetLoading?"Loading datasets…":"Load selected datasets into scanner"}</button>
        <button type="button" onClick={()=>api.tradingMarketDataDatasets(undefined,100).then(response=>{setSavedDatasets(response.datasets);setDatasetStatus("Saved dataset list refreshed.");}).catch(error=>setDatasetStatus(error instanceof Error?error.message:"Could not refresh datasets."))} disabled={datasetLoading}>Refresh saved datasets</button>
      </div>
      {datasetStatus&&<p className="tis-saved-status" role="status">{datasetStatus}</p>}
      <p className="disclaimer-text">Only checksum-verified user-provided historical datasets are loaded. This does not authenticate their original market-data source or make them live quotes.</p>
    </div>
    <div className="tis-controls">
      <label className="field"><span>Account equity</span><input type="number" min="1" value={equity} onChange={e=>setEquity(e.target.value)}/></label>
      <label className="field"><span>Total risk budget (%)</span><input type="number" min=".01" max="2" step=".01" value={risk} onChange={e=>setRisk(e.target.value)}/></label>
      <label className="field"><span>Total position cap (%)</span><input type="number" min=".01" max="100" step=".01" value={cap} onChange={e=>setCap(e.target.value)}/></label>
      <label className="field"><span>Round-trip fees (bps)</span><input type="number" min="0" max="5000" step=".1" value={fees} onChange={e=>setFees(e.target.value)}/></label>
      <label className="field"><span>Round-trip slippage (bps)</span><input type="number" min="0" max="5000" step=".1" value={slippage} onChange={e=>setSlippage(e.target.value)}/></label>
      <label className="field"><span>Maximum active positions</span><input type="number" min="1" max="10" step="1" value={maxPositions} onChange={e=>setMaxPositions(e.target.value)}/></label>
      <label className="field"><span>Positive correlation limit</span><input type="number" min=".5" max="1" step=".01" value={maxCorrelation} onChange={e=>setMaxCorrelation(e.target.value)}/></label>
      <label className="field"><span>Maximum sector exposure (%)</span><input type="number" min=".01" max="100" step=".5" value={maxSectorExposure} onChange={e=>setMaxSectorExposure(e.target.value)}/></label>
      <label className="field"><span>Maximum issuer exposure (%)</span><input type="number" min=".01" max="100" step=".5" value={maxIssuerExposure} onChange={e=>setMaxIssuerExposure(e.target.value)}/></label>
      <label className="field"><span>Maximum portfolio drawdown (%) · 0 disables</span><input type="number" min="0" max="100" step=".5" value={maxDrawdown} onChange={e=>setMaxDrawdown(e.target.value)}/></label>
      <label className="field"><span>Current drawdown (%)</span><input type="number" min="0" max="100" step=".5" value={currentDrawdown} onChange={e=>setCurrentDrawdown(e.target.value)}/></label>
      <label className="field"><span>Portfolio kill switch</span><input type="checkbox" checked={killSwitch} onChange={e=>setKillSwitch(e.target.checked)}/></label>
      <label className="field"><span>Input provenance</span><select value={source} onChange={e=>setSource(e.target.value as "synthetic_demo"|"user_provided")}><option value="synthetic_demo">Synthetic demo</option><option value="user_provided">User provided</option></select></label>
    </div>
    <label className="field tis-json"><span>Instrument universe JSON (2–10 instruments; 50–500 candles each; optional sector and issuer labels)</span>
      <textarea rows={12} value={json} onChange={e=>{setJson(e.target.value);setResult(null);}} spellCheck={false}/>
    </label>
    <label className="field tis-json"><span>Existing portfolio exposures JSON (optional; gross market_value in account currency)</span>
      <textarea rows={4} value={existingExposuresJson} onChange={e=>{setExistingExposuresJson(e.target.value);setResult(null);}} placeholder={'[{"symbol":"HOLDING","market_value":15000,"sector":"Energy","issuer":"Example Ltd"}]'} spellCheck={false}/>
      <small>When a sector or issuer cap is below 100%, supply this array (use [] for an explicitly empty portfolio) and classify every holding and candidate. Missing exposure or labels fail closed.</small>
    </label>
    <div className="tis-actions"><button type="button" onClick={loadSample}>Load synthetic universe</button><button type="button" onClick={loadPaperAccountRisk} disabled={paperLoading}>{paperLoading?"Loading paper account…":"Load paper-account risk"}</button><button type="button" onClick={runScan} disabled={busy}>{busy?"Scanning…":"Run multi-market scan"}</button></div>
    {paperAccountStatus&&<p className="disclaimer-text">{paperAccountStatus} This snapshot is local paper-ledger data, not a live mark or broker position.</p>}
    {error&&<p className="error-text">{error}</p>}
    {result&&<>
      <div className="tis-summary">
        <div><span>Universe</span><strong>{result.summary.universe_size}</strong></div>
        <div><span>Selected</span><strong>{result.summary.selected_count}</strong></div>
        <div><span>Abstained / blocked</span><strong>{result.summary.no_trade_or_blocked_count}</strong></div>
        <div><span>Correlation blocked</span><strong>{result.summary.correlation_blocked_count}</strong></div>
        <div><span>Concentration blocked</span><strong>{result.summary.concentration_blocked_count}</strong></div>
      </div>
      <div className="table-wrap"><table><thead><tr><th>Instrument</th><th>Recommendation</th><th>Strategy</th><th>Rank score</th><th>Regime</th><th>Data</th><th>Portfolio gate</th></tr></thead>
        <tbody>{result.candidates.map(item=><tr key={item.symbol}>
          <td><strong>{item.symbol}</strong><small>{item.asset_class} · {item.timeframe}</small></td>
          <td><span className={"tis-pill "+item.recommendation.toLowerCase()}>{item.recommendation}</span></td>
          <td>{item.strategy_id||"—"}</td><td>{fmt(item.ranking_score)}</td><td>{item.market_regime}</td><td>{item.data_quality.status}</td><td>{item.portfolio_selection.status}</td>
        </tr>)}</tbody></table></div>
      <div className="tis-audit">{result.candidates.map(item=><details key={item.symbol}>
        <summary>{item.symbol} · {item.portfolio_selection.status}</summary>
        <p>{item.portfolio_selection.reason}</p>
        <p>Risk control: {item.risk_control.status} — {item.risk_control.reason}</p>
        {item.risk_control.sector_exposure_percent!=null&&<p>Projected sector exposure: {fmt(item.risk_control.sector_exposure_percent,2)}%</p>}
        {item.risk_control.issuer_exposure_percent!=null&&<p>Projected issuer exposure: {fmt(item.risk_control.issuer_exposure_percent,2)}%</p>}
        <p>Higher timeframe: {item.multi_timeframe_confirmation.status} — {item.multi_timeframe_confirmation.reason}</p>
        {item.no_trade_reasons.length>0&&<ul>{item.no_trade_reasons.map(reason=><li key={reason}>{reason}</li>)}</ul>}
        {item.risk_sizing&&<p>Allocated risk: {fmt(item.risk_sizing.risk_percent_of_equity,4)}% · Notional: {fmt(item.risk_sizing.position_notional,2)}</p>}
        {item.portfolio_selection.correlations_to_selected.map(c=><p key={c.symbol}>Correlation to {c.symbol}: {fmt(c.correlation,4)} ({c.status}, {c.observations} returns)</p>)}
      </details>)}</div>
      <p className="disclaimer-text">Shared risk budget: {fmt(result.risk_budget_allocation.selected_risk_budget_percent_of_equity,4)}% of equity allocated. Portfolio controls: {result.portfolio_risk_controls.status}. Event/news: {result.context_availability.event_news} Existing exposure: {result.context_availability.existing_portfolio_exposure}</p>
      <p className="disclaimer-text">{result.disclaimer}</p>
    </>}
  </section>;
}
