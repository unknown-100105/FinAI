import { useEffect, useState, type FormEvent } from "react";
import { api, type TradingOptionAnalysisResponse, type TradingOptionLegInput, type TradingOptionStrategyCatalogEntry } from "../api/client";
import "./OptionsLab.css";

type LegForm={instrument_type:"OPTION"|"UNDERLYING";side:"LONG"|"SHORT";quantity:string;multiplier:string;option_type:"CALL"|"PUT";strike:string;implied_volatility_percent:string;market_premium:string;days_to_expiry:string};
const freshLeg=():LegForm=>({instrument_type:"OPTION",side:"LONG",quantity:"1",multiplier:"1",option_type:"CALL",strike:"100",implied_volatility_percent:"20",market_premium:"",days_to_expiry:""});
const money=(value:number)=>new Intl.NumberFormat("en-IN",{style:"currency",currency:"INR",maximumFractionDigits:2}).format(value);

function PayoffChart({data,horizonLabel}:{data:TradingOptionAnalysisResponse["expiry_payoff_curve"];horizonLabel:string}) {
  if(!data.length)return null;
  const values=data.map(x=>x.profit_loss),min=Math.min(0,...values),max=Math.max(0,...values);
  const span=Math.max(max-min,1),width=620,height=220,pad=18;
  const points=data.map((item,index)=>String(pad+index*(width-pad*2)/(data.length-1))+","+String(height-pad-(item.profit_loss-min)/span*(height-pad*2))).join(" ");
  const zeroY=height-pad-(0-min)/span*(height-pad*2);
  return <div className="options-chart-wrap"><svg viewBox={"0 0 "+width+" "+height} role="img" aria-label="Expiry profit and loss across terminal underlying prices"><line x1={pad} x2={width-pad} y1={zeroY} y2={zeroY} stroke="currentColor" strokeDasharray="5 4" opacity=".45"/><polyline points={points} fill="none" stroke="#55a6e8" strokeWidth="3" strokeLinejoin="round" strokeLinecap="round"/><text x={pad} y={height-2} fontSize="11" fill="currentColor">{data[0].terminal_spot.toFixed(2)}</text><text x={width-pad} y={height-2} textAnchor="end" fontSize="11" fill="currentColor">{data[data.length-1].terminal_spot.toFixed(2)}</text><text x={pad+4} y={14} fontSize="11" fill="currentColor">P/L {max.toFixed(2)} to {min.toFixed(2)}</text></svg><div className="options-chart-axis"><span>Terminal underlying price</span><span>{horizonLabel} · excludes unmodelled taxes/settlement charges</span></div></div>;
}

export default function OptionsLab() {
  const [symbol,setSymbol]=useState("NIFTY"),[spot,setSpot]=useState("24000"),[days,setDays]=useState("30");
  const [rate,setRate]=useState("6.5"),[dividend,setDividend]=useState("0"),[range,setRange]=useState("30"),[fee,setFee]=useState("0");
  const [legs,setLegs]=useState<LegForm[]>([freshLeg()]);
  const [catalog,setCatalog]=useState<TradingOptionStrategyCatalogEntry[]>([]),[catalogStatus,setCatalogStatus]=useState<"loading"|"ready"|"unavailable">("loading");
  useEffect(()=>{let active=true;api.tradingOptionsCatalog().then(response=>{if(active){setCatalog(response.strategies);setCatalogStatus("ready");}}).catch(()=>{if(active)setCatalogStatus("unavailable");});return()=>{active=false;};},[]);
  const [result,setResult]=useState<TradingOptionAnalysisResponse|null>(null),[error,setError]=useState(""),[busy,setBusy]=useState(false);
  function changeLeg(index:number,key:keyof LegForm,value:string){setLegs(current=>current.map((leg,i)=>i===index?{...leg,[key]:value}:leg));setResult(null);}
  async function analyze(event:FormEvent){
    event.preventDefault();setError("");setResult(null);setBusy(true);
    try{
      const normalized:TradingOptionLegInput[]=legs.map(leg=>({instrument_type:leg.instrument_type,side:leg.side,quantity:Number(leg.quantity),multiplier:Number(leg.multiplier),
        ...(leg.instrument_type==="OPTION"?{option_type:leg.option_type,strike:Number(leg.strike),implied_volatility_percent:Number(leg.implied_volatility_percent),...(leg.market_premium.trim()?{market_premium:Number(leg.market_premium)}:{}),...(leg.days_to_expiry.trim()?{days_to_expiry:Number(leg.days_to_expiry)}:{})}:{})}));
      const response=await api.tradingOptionsAnalyze({symbol,spot:Number(spot),days_to_expiry:Number(days),risk_free_rate_percent:Number(rate),dividend_yield_percent:Number(dividend),display_range_percent:Number(range),fee_per_unit:Number(fee),curve_points:81,legs:normalized});
      setResult(response);
    }catch(err){setError(err instanceof Error?err.message:"Options analysis failed.");}finally{setBusy(false);}
  }
  return <section className="options-page">
    <div className="page-heading"><div><p className="eyebrow">DERIVATIVES · EUROPEAN MULTI-EXPIRY SCENARIOS</p><h1>Options strategy lab</h1><p className="muted">Build one-to-eight option/underlying legs, inspect theoretical Greeks and map expiry P/L. Inputs are not live quotes.</p></div><span className="mode-tag">Modelled · no broker</span></div>
    <div className="options-boundary"><strong>Model boundary</strong><span>European Black–Scholes–Merton with per-leg expiry overrides and a nearest-expiry mark-to-model scenario for calendar/diagonal structures. American exercise, volatility-surface evolution, margin, assignment, taxes, liquidity and exchange lot rules are not inferred.</span></div>
    <form className="panel options-form" onSubmit={analyze}>
      <h2>Market and contract assumptions</h2>
      <div className="options-input-grid">
        <label className="field"><span>Underlying / symbol</span><input value={symbol} onChange={e=>setSymbol(e.target.value.toUpperCase())} maxLength={24}/></label>
        <label className="field"><span>Underlying spot</span><input type="number" min="0.000001" step="any" value={spot} onChange={e=>setSpot(e.target.value)}/></label>
        <label className="field"><span>Days to expiry</span><input type="number" min="0" max="3650" step="1" value={days} onChange={e=>setDays(e.target.value)}/></label>
        <label className="field"><span>Risk-free rate (%)</span><input type="number" min="-20" max="50" step="any" value={rate} onChange={e=>setRate(e.target.value)}/></label>
        <label className="field"><span>Dividend yield (%)</span><input type="number" min="-20" max="50" step="any" value={dividend} onChange={e=>setDividend(e.target.value)}/></label>
        <label className="field"><span>Displayed spot range (± %)</span><input type="number" min="10" max="200" step="any" value={range} onChange={e=>setRange(e.target.value)}/></label>
        <label className="field"><span>Fee per unit (₹)</span><input type="number" min="0" step="any" value={fee} onChange={e=>setFee(e.target.value)}/></label>
      </div>
      <div className="options-legs-heading"><div><h2>Strategy legs</h2><span className="muted">Premium is per underlying unit; multiplier converts it to contract value.</span></div><button type="button" className="secondary-button" disabled={legs.length>=8} onClick={()=>setLegs(current=>[...current,freshLeg()])}>Add leg</button></div>
      {legs.map((leg,index)=><div className="options-leg" key={index}>
        <div className="options-leg-title"><strong>Leg {index+1}</strong>{legs.length>1&&<button type="button" className="text-button" onClick={()=>setLegs(current=>current.filter((_,i)=>i!==index))}>Remove</button>}</div>
        <div className="options-leg-grid">
          <label className="field"><span>Instrument</span><select value={leg.instrument_type} onChange={e=>changeLeg(index,"instrument_type",e.target.value as LegForm["instrument_type"])}><option value="OPTION">Option</option><option value="UNDERLYING">Underlying</option></select></label>
          <label className="field"><span>Side</span><select value={leg.side} onChange={e=>changeLeg(index,"side",e.target.value as LegForm["side"])}><option value="LONG">Long</option><option value="SHORT">Short</option></select></label>
          <label className="field"><span>Quantity</span><input type="number" min="0.000001" step="any" value={leg.quantity} onChange={e=>changeLeg(index,"quantity",e.target.value)}/></label>
          <label className="field"><span>Contract multiplier</span><input type="number" min="0.000001" step="any" value={leg.multiplier} onChange={e=>changeLeg(index,"multiplier",e.target.value)}/></label>
          {leg.instrument_type==="OPTION"&&<>
            <label className="field"><span>Option type</span><select value={leg.option_type} onChange={e=>changeLeg(index,"option_type",e.target.value as LegForm["option_type"])}><option value="CALL">Call</option><option value="PUT">Put</option></select></label>
            <label className="field"><span>Strike</span><input type="number" min="0.000001" step="any" value={leg.strike} onChange={e=>changeLeg(index,"strike",e.target.value)}/></label>
            <label className="field"><span>Implied volatility (%)</span><input type="number" min="0.000001" max="500" step="any" value={leg.implied_volatility_percent} onChange={e=>changeLeg(index,"implied_volatility_percent",e.target.value)}/></label>
            <label className="field"><span>Market premium (optional)</span><input type="number" min="0" step="any" placeholder="Use model value" value={leg.market_premium} onChange={e=>changeLeg(index,"market_premium",e.target.value)}/></label>
            <label className="field"><span>Days to expiry (optional override)</span><input type="number" min="0" max="3650" step="1" placeholder={"Use shared "+days} value={leg.days_to_expiry} onChange={e=>changeLeg(index,"days_to_expiry",e.target.value)}/></label>
          </>}
        </div>
      </div>)}
      <button className="primary-button" type="submit" disabled={busy||!symbol.trim()}>{busy?"Calculating…":"Analyze strategy and payoff"}</button>
      {error&&<p className="error-banner" role="alert">{error}</p>}
    </form>
    {result&&<div className="options-results">
      <div className="panel"><p className="eyebrow">STRUCTURE RECOGNITION</p><h2>{result.strategy_classification.replaceAll("_"," ")}</h2><p className="muted">The label is inferred from leg structure; the submitted legs remain the source of truth.</p><div className="result-grid"><div className="result-tile"><span>Net debit</span><strong>{money(result.net_debit)}</strong></div><div className="result-tile"><span>Net credit</span><strong>{money(result.net_credit)}</strong></div><div className="result-tile"><span>Initial cashflow after fees</span><strong>{money(result.net_initial_cashflow)}</strong></div><div className="result-tile"><span>Estimated fees</span><strong>{money(result.estimated_fees)}</strong></div></div></div>
      <div className="panel"><p className="eyebrow">{result.payoff_curve_kind==="AT_NEAREST_EXPIRY"?"NEAREST-EXPIRY SCENARIO":"EXPIRY PAYOFF"}</p><h2>{result.payoff_curve_kind==="AT_NEAREST_EXPIRY"?"Mark-to-model P/L at nearest option expiry":"Profit / loss at expiry"}</h2><PayoffChart data={result.expiry_payoff_curve} horizonLabel={result.payoff_curve_kind==="AT_NEAREST_EXPIRY"?"At nearest expiry":"At expiry"}/><p className="disclaimer-text">{result.payoff_curve_note}</p><div className="result-grid"><div className="result-tile"><span>Best in shown range</span><strong>{money(result.display_range_summary.best_profit_in_display_range)}</strong></div><div className="result-tile"><span>Worst in shown range</span><strong>{money(result.display_range_summary.worst_loss_in_display_range)}</strong></div><div className="result-tile"><span>Breakeven estimates</span><strong>{result.breakeven_estimates.length?result.breakeven_estimates.map(x=>x.toFixed(2)).join(", "):"None in range"}</strong></div></div><p className="disclaimer-text">{result.display_range_summary.warning}</p></div>
      <div className="panel"><p className="eyebrow">THEORETICAL GREEKS</p><h2>Signed portfolio sensitivities</h2><div className="result-grid">{Object.entries(result.aggregate_greeks).map(([key,value])=><div className="result-tile" key={key}><span>{key.replaceAll("_"," ")}</span><strong>{value===null?"Undefined":Number(value).toFixed(6)}</strong></div>)}</div><p className="disclaimer-text">{result.greeks_note}</p></div>
      <div className="panel"><p className="eyebrow">LEG AUDIT</p><h2>Model value versus entry premium</h2><div className="table-wrap"><table><thead><tr><th>Leg</th><th>Side</th><th>Type</th><th>Days to expiry</th><th>Qty × multiplier</th><th>Entry premium</th><th>Theoretical value</th><th>Model − entry</th></tr></thead><tbody>{result.legs.map(leg=><tr key={leg.leg}><td>{leg.leg}</td><td>{leg.side}</td><td>{leg.instrument_type==="UNDERLYING"?"Underlying":leg.option_type+" "+leg.strike}</td><td>{leg.instrument_type==="UNDERLYING"?"—":leg.days_to_expiry}</td><td>{leg.quantity} × {leg.multiplier}</td><td>{money(leg.entry_premium)}</td><td>{money(leg.theoretical_value)}</td><td>{money(leg.model_minus_entry)}</td></tr>)}</tbody></table></div><ul className="options-assumptions">{result.assumptions.map(item=><li key={item}>{item}</li>)}</ul><p className="disclaimer-text">{result.disclaimer}</p></div>
    </div>}
    <div className="panel options-catalog"><p className="eyebrow">SERVER-OWNED STRATEGY REGISTRY</p><h2>Options structures</h2>
      {catalogStatus==="loading"&&<p className="muted" role="status">Loading supported structures…</p>}
      {catalogStatus==="unavailable"&&<p className="disclaimer-text" role="status">The strategy registry is unavailable. Existing payoff analysis remains available; no support status is guessed.</p>}
      {catalogStatus==="ready"&&<div className="options-catalog-grid">{catalog.map(item=><div className="options-catalog-item" key={item.id}><strong>{item.name}</strong><span>{item.status.replaceAll("_"," ")} · {item.legs}</span></div>)}</div>}
    </div>
  </section>;
}
