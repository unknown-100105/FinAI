import { useEffect, useState, type FormEvent } from "react";
import { Bell, CheckCircle2, CirclePause, Plus, RefreshCw, ShieldAlert, XCircle } from "lucide-react";
import {
  api,
  type TradingAlert,
  type TradingAlertCondition,
  type TradingAlertsResponse,
  type TradingAlertEvaluation,
} from "../api/client";
import "./TradingAlertsPanel.css";

const timeLabel = (value:string|null|undefined) => {
  if (!value) return "—";
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? value : parsed.toLocaleString();
};
const priceLabel = (value:string|null|undefined) => value == null ? "—" : Number(value).toLocaleString("en-IN",{maximumFractionDigits:6});

export default function TradingAlertsPanel(){
  const [data,setData]=useState<TradingAlertsResponse|null>(null);
  const [symbol,setSymbol]=useState("NIFTY");
  const [condition,setCondition]=useState<TradingAlertCondition>("AT_OR_ABOVE");
  const [threshold,setThreshold]=useState("25000");
  const [label,setLabel]=useState("Breakout watch");
  const [markSymbol,setMarkSymbol]=useState("NIFTY");
  const [markPrice,setMarkPrice]=useState("");
  const [source,setSource]=useState<"user_provided"|"synthetic_demo">("user_provided");
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [notice,setNotice]=useState("");
  const [lastEvaluation,setLastEvaluation]=useState<TradingAlertEvaluation|null>(null);

  async function refresh(){
    setData(await api.tradingAlerts(100));
  }
  useEffect(()=>{refresh().catch(err=>setError(err instanceof Error?err.message:"Could not load alerts."));},[]);

  async function createAlert(event:FormEvent){
    event.preventDefault();setError("");setNotice("");setBusy(true);
    try{
      const result=await api.tradingAlertCreate({
        symbol:symbol.trim().toUpperCase(),condition,threshold:Number(threshold),label:label.trim()
      });
      setNotice("Alert #"+result.alert.alert_id+" saved. It will evaluate only when you submit a mark.");
      setMarkSymbol(symbol.trim().toUpperCase());
      await refresh();
    }catch(err){setError(err instanceof Error?err.message:"Could not create alert.");}
    finally{setBusy(false);}
  }

  async function evaluateMark(event:FormEvent){
    event.preventDefault();setError("");setNotice("");setLastEvaluation(null);setBusy(true);
    try{
      const result=await api.tradingAlertEvaluate({
        symbol:markSymbol.trim().toUpperCase(),price:Number(markPrice),
        observed_at:new Date().toISOString(),source
      });
      setLastEvaluation(result);
      setNotice(result.triggered_count
        ? result.triggered_count+" alert(s) triggered."
        : "Mark recorded. No active alert crossed its threshold.");
      await refresh();
    }catch(err){setError(err instanceof Error?err.message:"Could not evaluate alert rules.");}
    finally{setBusy(false);}
  }

  async function rearm(alert:TradingAlert){
    setError("");setNotice("");setBusy(true);
    try{
      await api.tradingAlertRearm(alert.alert_id);
      setNotice("Alert #"+alert.alert_id+" re-armed. It must first return to the non-triggered side before it can trigger again.");
      await refresh();
    }catch(err){setError(err instanceof Error?err.message:"Could not re-arm alert.");}
    finally{setBusy(false);}
  }

  async function cancel(alert:TradingAlert){
    if(!window.confirm("Cancel alert #"+alert.alert_id+" for "+alert.symbol+"? Its history will be retained."))return;
    setError("");setNotice("");setBusy(true);
    try{
      await api.tradingAlertCancel(alert.alert_id);
      setNotice("Alert #"+alert.alert_id+" cancelled; its history is retained.");
      await refresh();
    }catch(err){setError(err instanceof Error?err.message:"Could not cancel alert.");}
    finally{setBusy(false);}
  }

  const alerts=data?.alerts??[];
  const events=data?.events??[];
  const activeCount=alerts.filter(item=>item.status==="ACTIVE").length;
  return <section className="trading-alerts panel">
    <div className="panel-title-row">
      <div><p className="eyebrow">RULE-BASED · USER-MARKED ONLY</p><h2><Bell size={18}/> Trading alerts</h2><p className="muted">Persistent threshold rules. New local paper fills also evaluate matching symbols; no quote polling or external notifications.</p></div>
      <div className="ta-count"><strong>{activeCount}</strong><span>active rules</span></div>
    </div>
    <div className="ta-safety"><ShieldAlert size={16}/><span>FinAI does not fetch prices. Alerts evaluate on your timestamped marks and on newly committed local paper fills for the same symbol; a trigger is recorded locally, not pushed to a phone or broker.</span></div>
    <div className="ta-grid">
      <form className="ta-form" onSubmit={createAlert}>
        <h3><Plus size={16}/> Create a threshold rule</h3>
        <label className="field"><span>Symbol</span><input value={symbol} onChange={e=>setSymbol(e.target.value)} maxLength={24} required/></label>
        <label className="field"><span>Trigger when price is</span><select value={condition} onChange={e=>setCondition(e.target.value as TradingAlertCondition)}><option value="AT_OR_ABOVE">At or above</option><option value="AT_OR_BELOW">At or below</option></select></label>
        <label className="field"><span>Threshold</span><input type="number" min="0.000001" max="1000000000000" step="any" value={threshold} onChange={e=>setThreshold(e.target.value)} required/></label>
        <label className="field"><span>Label (optional)</span><input value={label} onChange={e=>setLabel(e.target.value)} maxLength={120}/></label>
        <button className="primary-button" type="submit" disabled={busy||!symbol.trim()||!threshold||Number(threshold)<=0}><Plus size={15}/> Save alert</button>
      </form>
      <form className="ta-form" onSubmit={evaluateMark}>
        <h3><CheckCircle2 size={16}/> Evaluate a price mark</h3>
        <label className="field"><span>Symbol</span><input value={markSymbol} onChange={e=>setMarkSymbol(e.target.value)} maxLength={24} required/></label>
        <label className="field"><span>Observed price</span><input type="number" min="0.000001" max="1000000000000" step="any" value={markPrice} onChange={e=>setMarkPrice(e.target.value)} required/></label>
        <label className="field"><span>Mark provenance</span><select value={source} onChange={e=>setSource(e.target.value as typeof source)}><option value="user_provided">User-provided mark</option><option value="synthetic_demo">Synthetic demo mark</option></select></label>
        <button className="secondary-button" type="submit" disabled={busy||!markSymbol.trim()||!markPrice||Number(markPrice)<=0}><CheckCircle2 size={15}/> Evaluate active rules</button>
        <p className="ta-help">The timestamp is generated when you submit. Older or repeated timestamps are rejected to preserve chronological evaluation.</p>
      </form>
    </div>
    {error&&<div className="error-banner" role="alert">{error}</div>}
    {notice&&<div className="ta-notice" role="status">{notice}</div>}
    {lastEvaluation&&<div className="ta-evaluation">
      <strong>{lastEvaluation.symbol} · {priceLabel(lastEvaluation.price)}</strong>
      <span>{lastEvaluation.evaluated_count} active rules checked · {lastEvaluation.triggered_count} triggered · {lastEvaluation.source.replace(/_/g," ")}</span>
      {lastEvaluation.triggered.map(item=><small key={item.event_id}>Alert #{item.alert_id}: {item.trigger_reason.replace(/_/g," ").toLowerCase()}</small>)}
    </div>}
    <div className="ta-list">
      <div className="panel-title-row"><h3>Saved rules</h3><button type="button" className="text-button" onClick={()=>refresh().catch(err=>setError(err instanceof Error?err.message:"Refresh failed."))} disabled={busy}><RefreshCw size={14}/> Refresh</button></div>
      {alerts.length===0?<div className="empty-state"><Bell size={20}/><p>No alert rules yet</p><span>Create a rule above; it will remain local to this FinAI database.</span></div>:
      <div className="table-wrap"><table><thead><tr><th>Symbol / label</th><th>Condition</th><th>Threshold</th><th>Last mark</th><th>Status</th><th>Actions</th></tr></thead><tbody>
        {alerts.map(alert=><tr key={alert.alert_id}>
          <td><strong>{alert.symbol}</strong><small className="ta-cell-note">{alert.label||"Alert #"+alert.alert_id}</small></td>
          <td>{alert.condition==="AT_OR_ABOVE"?"At or above":"At or below"}</td>
          <td>{priceLabel(alert.threshold)}</td>
          <td>{priceLabel(alert.last_price)}<small className="ta-cell-note">{timeLabel(alert.last_observed_at)}</small></td>
          <td><span className={"ta-status "+alert.status.toLowerCase()}>{alert.status}</span></td>
          <td><div className="ta-actions">
            {alert.status==="TRIGGERED"&&<button type="button" className="text-button" disabled={busy} onClick={()=>rearm(alert)}><RefreshCw size={13}/> Re-arm</button>}
            {alert.status!=="CANCELLED"&&<button type="button" className="text-button danger" disabled={busy} onClick={()=>cancel(alert)}><XCircle size={13}/> Cancel</button>}
            {alert.status==="CANCELLED"&&<span className="muted"><CirclePause size={13}/> Retained</span>}
          </div></td>
        </tr>)}
      </tbody></table></div>}
    </div>
    <div className="ta-list">
      <div className="panel-title-row"><h3>Recent trigger history</h3><span className="muted">{events.length} events</span></div>
      {events.length===0?<p className="muted">No triggers recorded yet.</p>:<div className="table-wrap"><table><thead><tr><th>Time</th><th>Symbol</th><th>Condition</th><th>Threshold</th><th>Mark</th><th>Reason / source</th></tr></thead><tbody>
        {events.slice(0,30).map(event=><tr key={event.event_id}><td>{timeLabel(event.observed_at)}</td><td>{event.symbol}</td><td>{event.condition==="AT_OR_ABOVE"?"At or above":"At or below"}</td><td>{priceLabel(event.threshold)}</td><td>{priceLabel(event.price)}</td><td>{event.trigger_reason.replace(/_/g," ")}<small className="ta-cell-note">{event.source.replace(/_/g," ")}</small></td></tr>)}
      </tbody></table></div>}
    </div>
    <p className="disclaimer-text">{data?.disclaimer??"Local, keyless alert rules. No market feed, push delivery or broker connection."}</p>
  </section>;
}
