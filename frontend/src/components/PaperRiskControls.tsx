import { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, ShieldCheck } from "lucide-react";
import { api, type PaperMarkToMarketResponse, type PaperPortfolio, type PaperTradingControl } from "../api/client";

type Props = { control: PaperTradingControl | null; portfolio: PaperPortfolio | null; busy: boolean; onUpdated: () => Promise<void> };

export default function PaperRiskControls({ control, portfolio, busy, onUpdated }: Props) {
  const [threshold, setThreshold] = useState("10");
  const [sectorCap, setSectorCap] = useState("100");
  const [issuerCap, setIssuerCap] = useState("100");
  const [metadataSymbol, setMetadataSymbol] = useState("");
  const [metadataSector, setMetadataSector] = useState("");
  const [metadataIssuer, setMetadataIssuer] = useState("");
  const [prices, setPrices] = useState("{}");
  const [working, setWorking] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const guard = control?.drawdown_guard;
  useEffect(() => { if (guard) setThreshold(guard.max_drawdown_percent); }, [guard?.max_drawdown_percent]);
  useEffect(() => {
    const limits = control?.concentration_limits;
    if (limits) {
      setSectorCap(limits.max_sector_exposure_percent);
      setIssuerCap(limits.max_issuer_exposure_percent);
    }
  }, [control?.concentration_limits?.max_sector_exposure_percent, control?.concentration_limits?.max_issuer_exposure_percent]);
  useEffect(() => {
    if (portfolio) setPrices(JSON.stringify(Object.fromEntries(
      portfolio.positions.map(position => [position.symbol, Number(position.last_simulated_price)])), null, 2));
  }, [portfolio?.positions]);

  async function run(action: () => Promise<unknown>, success: string | ((result: unknown) => string)) {
    setError(""); setNotice(""); setWorking(true);
    try {
      const result = await action();
      await onUpdated();
      setNotice(typeof success === "function" ? success(result) : success);
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Paper risk control request failed."); }
    finally { setWorking(false); }
  }
  function saveMetadata() {
    const symbol = metadataSymbol.trim().toUpperCase();
    if (!symbol || (!metadataSector.trim() && !metadataIssuer.trim())) {
      setError("Enter a traded symbol and at least one sector or issuer label."); return;
    }
    void run(
      () => api.paperSetInstrumentMetadata({
        symbol,
        ...(metadataSector.trim() ? {sector: metadataSector.trim()} : {}),
        ...(metadataIssuer.trim() ? {issuer: metadataIssuer.trim()} : {}),
      }),
      "User-supplied instrument classification saved."
    );
  }
  function markPositions() {
    let parsed: unknown;
    try { parsed = JSON.parse(prices); }
    catch { setError("Enter a valid JSON object mapping every open symbol to a positive mark price."); return; }
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
      setError("Marks must be a JSON object such as {\"ABC\": 95.5}."); return;
    }
    void run(
      () => api.paperMarkToMarket(parsed as Record<string, number>),
      result => {
        const marked = result as PaperMarkToMarketResponse;
        const triggeredCount = marked.alert_evaluations.reduce((sum, item) => sum + item.triggered_count, 0);
        const skippedCount = marked.alert_evaluations.filter(item => item.status !== "EVALUATED").length;
        return "User-supplied marks applied and drawdown recalculated. " + triggeredCount + " alert(s) triggered" + (skippedCount ? "; " + skippedCount + " alert evaluation(s) skipped." : ".");
      }
    );
  }
  const triggered = guard?.status === "TRIGGERED";
  const canAcknowledge = Boolean(triggered && guard?.open_positions === 0);
  return <div className="panel paper-risk-controls">
    <div className="panel-title-row"><div><p className="eyebrow">PERSISTENT PAPER-ACCOUNT RISK</p><h2>Portfolio drawdown guard</h2></div>
      <span className={triggered ? "mode-tag risk-triggered" : "mode-tag"}>{triggered ? <AlertTriangle size={14}/> : <ShieldCheck size={14}/>} {guard?.status ?? "Loading"}</span></div>
    <div className="result-grid">
      <div className="result-tile"><span>Current drawdown</span><strong>{guard ? Number(guard.current_drawdown_percent).toFixed(2) + "%" : "—"}</strong></div>
      <div className="result-tile"><span>Configured limit</span><strong>{guard ? Number(guard.max_drawdown_percent).toFixed(2) + "%" : "—"}</strong></div>
      <div className="result-tile"><span>High-water equity</span><strong>{guard?.high_water_equity ? Number(guard.high_water_equity).toLocaleString("en-IN",{style:"currency",currency:"INR"}) : "—"}</strong></div>
      <div className="result-tile"><span>Marked equity</span><strong>{guard?.current_equity ? Number(guard.current_equity).toLocaleString("en-IN",{style:"currency",currency:"INR"}) : "—"}</strong></div>
    </div>
    {triggered && <p className="error-banner" role="alert">Drawdown threshold triggered at {guard?.triggered_at}. New BUYs are locked. SELLs are permitted only to reduce existing holdings. Close all positions before explicitly acknowledging and resetting the high-water mark.</p>}
    <div className="position-form">
      <label className="field"><span>Maximum drawdown (%) · 0 disables future triggering</span><input type="number" min="0" max="100" step="0.1" value={threshold} onChange={event=>setThreshold(event.target.value)} disabled={working || triggered}/></label>
      <button type="button" className="secondary-button" disabled={working || busy || triggered || !Number.isFinite(Number(threshold)) || Number(threshold)<0 || Number(threshold)>100} onClick={()=>run(()=>api.paperConfigureDrawdownGuard(Number(threshold)),"Drawdown guard configuration saved.")}>Save drawdown limit</button>
      <label className="field"><span>Complete mark-price set for all open positions (JSON)</span><textarea rows={Math.min(8,Math.max(3,(prices.split("\n").length||3)))} value={prices} onChange={event=>setPrices(event.target.value)} disabled={working || busy}/></label>
      <button type="button" className="secondary-button" disabled={working || busy || !portfolio?.positions.length} onClick={markPositions}>Apply marks and evaluate guard</button>
      {canAcknowledge && <button type="button" className="primary-button" disabled={working || busy} onClick={()=>{if(window.confirm("Acknowledge the triggered drawdown guard, reset its high-water mark to current cash equity and resume paper BUY orders?")) void run(()=>api.paperAcknowledgeDrawdownGuard(true),"Drawdown guard acknowledged. Paper order entry is active again.");}}> <CheckCircle2 size={15}/> Acknowledge and resume</button>}
    </div>
    <div className="position-form">
      <h3>Sector and issuer concentration</h3>
      <div className="result-grid">
        <div className="result-tile"><span>Max observed sector</span><strong>{control?.concentration_limits ? Number(control.concentration_limits.max_observed_sector_exposure_percent).toFixed(2) + "%" : "—"}</strong></div>
        <div className="result-tile"><span>Max observed issuer</span><strong>{control?.concentration_limits ? Number(control.concentration_limits.max_observed_issuer_exposure_percent).toFixed(2) + "%" : "—"}</strong></div>
        <div className="result-tile"><span>Unclassified sectors</span><strong>{control?.concentration_limits?.unclassified_sector_positions ?? "—"}</strong></div>
        <div className="result-tile"><span>Unclassified issuers</span><strong>{control?.concentration_limits?.unclassified_issuer_positions ?? "—"}</strong></div>
      </div>
      <label className="field"><span>Maximum sector exposure (%) · 0 disables, 100 is uncapped</span><input type="number" min="0" max="100" step="0.1" value={sectorCap} onChange={event=>setSectorCap(event.target.value)} disabled={working || busy}/></label>
      <label className="field"><span>Maximum issuer exposure (%) · 0 disables, 100 is uncapped</span><input type="number" min="0" max="100" step="0.1" value={issuerCap} onChange={event=>setIssuerCap(event.target.value)} disabled={working || busy}/></label>
      <button type="button" className="secondary-button" disabled={working || busy || !Number.isFinite(Number(sectorCap)) || !Number.isFinite(Number(issuerCap)) || Number(sectorCap)<0 || Number(sectorCap)>100 || Number(issuerCap)<0 || Number(issuerCap)>100} onClick={()=>run(()=>api.paperConfigureConcentrationLimits(Number(sectorCap),Number(issuerCap)),"Sector and issuer concentration limits saved.")}>Save concentration limits</button>
      <label className="field"><span>Previously traded symbol</span><input value={metadataSymbol} onChange={event=>setMetadataSymbol(event.target.value.toUpperCase())} maxLength={16} disabled={working || busy}/></label>
      <label className="field"><span>Sector label</span><input value={metadataSector} onChange={event=>setMetadataSector(event.target.value)} maxLength={80} disabled={working || busy}/></label>
      <label className="field"><span>Issuer / legal entity label</span><input value={metadataIssuer} onChange={event=>setMetadataIssuer(event.target.value)} maxLength={80} disabled={working || busy}/></label>
      <button type="button" className="secondary-button" disabled={working || busy || !metadataSymbol.trim() || (!metadataSector.trim() && !metadataIssuer.trim())} onClick={saveMetadata}>Save instrument classification</button>
      <p className="disclaimer-text">When a cap below 100% is active, every open position must have the relevant classification before a new BUY is accepted. SELLs remain available to reduce holdings. Labels are manually supplied; no issuer/sector database is connected.</p>
    </div>
    {error && <div className="error-banner" role="alert">{error}</div>}{notice && <p className="muted" role="status">{notice}</p>}
    <p className="disclaimer-text">Last valuation source: {guard?.last_mark_source ?? "INITIAL"} · {guard?.last_marked_at ?? "not marked"}. {guard?.valuation_note ?? "Marks are manual simulation inputs."} No automatic quote feed is connected. This persistent guard blocks new paper BUYs; it does not guarantee liquidation or protect a live brokerage account.</p>
  </div>;
}
