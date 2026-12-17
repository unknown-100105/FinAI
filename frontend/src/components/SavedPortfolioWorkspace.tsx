import { useCallback, useEffect, useState, type FormEvent } from "react";
import { api, type PortfolioWorkspaceHolding, type PortfolioWorkspaceSummary } from "../api/client";

type Draft = {name:string;quantity:string;current_price:string;cost_basis:string;sector:string;asset_class:string};
const emptyDraft:Draft={name:"",quantity:"",current_price:"",cost_basis:"",sector:"",asset_class:""};
const money=(value:number)=>new Intl.NumberFormat("en-IN",{style:"currency",currency:"INR",maximumFractionDigits:2}).format(value);

export default function SavedPortfolioWorkspace(){
  const [holdings,setHoldings]=useState<PortfolioWorkspaceHolding[]>([]);
  const [summary,setSummary]=useState<PortfolioWorkspaceSummary|null>(null);
  const [draft,setDraft]=useState<Draft>(emptyDraft);
  const [editing,setEditing]=useState<number|null>(null);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [notice,setNotice]=useState("");
  const refresh=useCallback(async()=>{const [result,totals]=await Promise.all([api.portfolioHoldings(),api.portfolioHoldingsSummary()]);setHoldings(result.holdings);setSummary(totals);},[]);
  useEffect(()=>{void refresh().catch(e=>setError(e instanceof Error?e.message:"Could not load saved holdings."));},[refresh]);
  function edit(item:PortfolioWorkspaceHolding){setEditing(item.holding_id);setDraft({name:item.name,quantity:String(item.quantity),current_price:String(item.current_price),cost_basis:item.cost_basis===null?"":String(item.cost_basis),sector:item.sector??"",asset_class:item.asset_class??""});setError("");setNotice("");}
  async function submit(event:FormEvent){event.preventDefault();setBusy(true);setError("");setNotice("");
    const quantity=Number(draft.quantity),current_price=Number(draft.current_price),cost_basis=draft.cost_basis.trim()?Number(draft.cost_basis):null;
    if(!draft.name.trim()||!Number.isFinite(quantity)||quantity<=0||!Number.isFinite(current_price)||current_price<0||(cost_basis!==null&&(!Number.isFinite(cost_basis)||cost_basis<0))){setError("Enter an asset name, positive quantity, non-negative price and valid optional total cost basis.");setBusy(false);return;}
    const payload={name:draft.name.trim(),quantity,current_price,cost_basis,sector:draft.sector.trim()||null,asset_class:draft.asset_class.trim()||null};
    try{if(editing===null){await api.portfolioHoldingCreate(payload);setNotice("Holding saved locally.");}else{await api.portfolioHoldingUpdate(editing,payload);setNotice("Holding updated.");}setDraft(emptyDraft);setEditing(null);await refresh();}
    catch(e){setError(e instanceof Error?e.message:"Could not save holding.");}finally{setBusy(false);}
  }
  async function remove(id:number){if(!window.confirm("Delete this manually maintained holding? Paper-trading history will not be changed."))return;setBusy(true);setError("");setNotice("");try{await api.portfolioHoldingDelete(id);await refresh();setNotice("Saved holding deleted.");}catch(e){setError(e instanceof Error?e.message:"Could not delete holding.");}finally{setBusy(false);}}
  return <section className="panel saved-portfolio-workspace" aria-labelledby="saved-portfolio-title">
    <div className="panel-title-row"><div><p className="eyebrow">PERSISTENT LOCAL HOLDINGS</p><h2 id="saved-portfolio-title">Saved portfolio</h2></div><button type="button" className="text-button" onClick={()=>void refresh().catch(e=>setError(e instanceof Error?e.message:"Refresh failed."))} disabled={busy}>Refresh</button></div>
    <p className="disclaimer-text">These holdings persist in FinAI's local SQLite database. Prices and quantities are manually supplied; this is not a broker or live market connection.</p>
    {summary&&<div className="saved-portfolio-summary" aria-label="Manual portfolio valuation summary">
      <div className="summary-metric"><span>Manual market value</span><strong>{money(summary.market_value)}</strong></div>
      <div className="summary-metric"><span>Known cost basis</span><strong>{money(summary.known_cost_basis)}</strong></div>
      <div className="summary-metric"><span>Unrealized P&amp;L (known basis only)</span><strong>{summary.unrealized_pnl_on_known_cost_basis===null?"Not available":money(summary.unrealized_pnl_on_known_cost_basis)}</strong></div>
      <div className="summary-metric"><span>Cost-basis coverage</span><strong>{summary.cost_basis_coverage_percent===null?"Not available":summary.cost_basis_coverage_percent+"%"}</strong></div>
      <p className="disclaimer-text">INR assumption · user-supplied prices · no FX conversion · not broker reconciled. Missing cost basis is excluded from P&amp;L.</p>
      <div className="saved-allocation-groups"><div><strong>By asset class</strong>{summary.asset_class_allocation.map(item=><span key={item.label}>{item.label}: {item.allocation_percent}%</span>)}</div><div><strong>By sector</strong>{summary.sector_allocation.map(item=><span key={item.label}>{item.label}: {item.allocation_percent}%</span>)}</div></div>
      <div className="saved-concentration" aria-label="Label concentration diagnostics">
        <strong>Concentration diagnostics</strong>
        <div><span>Asset-class HHI</span><b>{summary.concentration.asset_class.herfindahl_index===null?"Not available":summary.concentration.asset_class.herfindahl_index.toFixed(4)}</b><span>Effective groups</span><b>{summary.concentration.asset_class.effective_group_count??"Not available"}</b></div>
        <div><span>Sector HHI</span><b>{summary.concentration.sector.herfindahl_index===null?"Not available":summary.concentration.sector.herfindahl_index.toFixed(4)}</b><span>Effective groups</span><b>{summary.concentration.sector.effective_group_count??"Not available"}</b></div>
        <p className="disclaimer-text">{summary.concentration.interpretation}</p>
      </div>
    </div>}
    <form className="saved-holding-form" onSubmit={submit}>
      <label className="field"><span>Asset / ticker</span><input value={draft.name} onChange={e=>setDraft(d=>({...d,name:e.target.value}))} maxLength={80} required /></label>
      <label className="field"><span>Quantity</span><input type="number" min="0.00000001" step="any" value={draft.quantity} onChange={e=>setDraft(d=>({...d,quantity:e.target.value}))} required /></label>
      <label className="field"><span>Manual price (₹)</span><input type="number" min="0" step="any" value={draft.current_price} onChange={e=>setDraft(d=>({...d,current_price:e.target.value}))} required /></label>
      <label className="field"><span>Total cost basis (₹)</span><input type="number" min="0" step="any" value={draft.cost_basis} onChange={e=>setDraft(d=>({...d,cost_basis:e.target.value}))} /></label>
      <label className="field"><span>Sector</span><input value={draft.sector} onChange={e=>setDraft(d=>({...d,sector:e.target.value}))} maxLength={80}/></label>
      <label className="field"><span>Asset class</span><input value={draft.asset_class} onChange={e=>setDraft(d=>({...d,asset_class:e.target.value}))} maxLength={80}/></label>
      <div className="saved-holding-actions"><button className="primary-button" type="submit" disabled={busy}>{busy?"Saving…":editing===null?"Save holding":"Update holding"}</button>{editing!==null&&<button type="button" className="secondary-button" onClick={()=>{setEditing(null);setDraft(emptyDraft);}} disabled={busy}>Cancel edit</button>}</div>
    </form>
    {error&&<p className="error-banner" role="alert">{error}</p>}{notice&&<p className="saved-holding-notice" role="status">{notice}</p>}
    {holdings.length===0?<div className="empty-state"><p>No saved holdings yet</p><span>Add a holding above. It will remain after restarting FinAI.</span></div>:<div className="table-wrap"><table><thead><tr><th>Asset</th><th>Class / sector</th><th>Quantity</th><th>Manual price</th><th>Market value*</th><th>Actions</th></tr></thead><tbody>{holdings.map(item=><tr key={item.holding_id}><td>{item.name}</td><td>{item.asset_class??"Unclassified"}{item.sector?" · "+item.sector:""}</td><td>{item.quantity}</td><td>{money(item.current_price)}</td><td>{money(item.quantity*item.current_price)}</td><td><div className="saved-row-actions"><button type="button" className="text-button" onClick={()=>edit(item)} disabled={busy}>Edit</button><button type="button" className="text-button danger-text" onClick={()=>void remove(item.holding_id)} disabled={busy}>Delete</button></div></td></tr>)}</tbody></table></div>}
    <p className="disclaimer-text">* Market value is calculated from your manually entered price, not a live quote. Paper trading remains a separate ledger.</p>
  </section>;
}
