import { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, ShieldCheck } from "lucide-react";
import { api, type PaperPortfolio, type PaperTradingControl } from "../api/client";

type Props = { control: PaperTradingControl | null; portfolio: PaperPortfolio | null; busy: boolean; onUpdated: () => Promise<void> };

export default function PaperRiskControls({ control, portfolio, busy, onUpdated }: Props) {
  const [threshold, setThreshold] = useState("10");
  const [prices, setPrices] = useState("{}");
  const [working, setWorking] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const guard = control?.drawdown_guard;
  useEffect(() => { if (guard) setThreshold(guard.max_drawdown_percent); }, [guard?.max_drawdown_percent]);
  useEffect(() => {
    if (portfolio) setPrices(JSON.stringify(Object.fromEntries(
      portfolio.positions.map(position => [position.symbol, Number(position.last_simulated_price)])), null, 2));
  }, [portfolio?.positions]);

  async function run(action: () => Promise<unknown>, success: string) {
    setError(""); setNotice(""); setWorking(true);
    try { await action(); await onUpdated(); setNotice(success); }
    catch (reason) { setError(reason instanceof Error ? reason.message : "Paper risk control request failed."); }
    finally { setWorking(false); }
  }
  function markPositions() {
    let parsed: unknown;
    try { parsed = JSON.parse(prices); }
    catch { setError("Enter a valid JSON object mapping every open symbol to a positive mark price."); return; }
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
      setError("Marks must be a JSON object such as {\"ABC\": 95.5}."); return;
    }
    void run(() => api.paperMarkToMarket(parsed as Record<string, number>), "User-supplied marks applied and portfolio drawdown recalculated.");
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
    {error && <div className="error-banner" role="alert">{error}</div>}{notice && <p className="muted" role="status">{notice}</p>}
    <p className="disclaimer-text">Last valuation source: {guard?.last_mark_source ?? "INITIAL"} · {guard?.last_marked_at ?? "not marked"}. {guard?.valuation_note ?? "Marks are manual simulation inputs."} No automatic quote feed is connected. This persistent guard blocks new paper BUYs; it does not guarantee liquidation or protect a live brokerage account.</p>
  </div>;
}
