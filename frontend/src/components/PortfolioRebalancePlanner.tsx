import { useEffect, useMemo, useState, type FormEvent } from "react";
import { ArrowLeftRight, RefreshCw } from "lucide-react";
import { api, type RebalancePlanResponse } from "../api/client";
import "./PortfolioRebalancePlanner.css";

type Asset={name:string;quantity:number;current_price:number;sector?:string;asset_class?:string};
type Props={assets:Asset[]};

function equalWeights(names:string[]):Record<string,string>{
  const weights:Record<string,string>={};
  if(!names.length)return weights;
  const base=Math.floor(10000/names.length);
  names.forEach((name,index)=>{
    const points=index===names.length-1?10000-base*(names.length-1):base;
    weights[name]=(points/100).toFixed(2);
  });
  return weights;
}
const money=(value:number)=>new Intl.NumberFormat("en-IN",{style:"currency",currency:"INR",maximumFractionDigits:2}).format(value);

export default function PortfolioRebalancePlanner({assets}:Props){
  const unique=useMemo(()=>{
    const seen=new Map<string,string>();
    assets.forEach(asset=>{
      const key=asset.name.trim().toLowerCase();
      if(!seen.has(key))seen.set(key,asset.name.trim());
    });
    return [...seen.entries()].map(([key,name])=>({key,name}));
  },[assets]);
  const signature=JSON.stringify(unique.map(item=>[item.key,item.name]));
  const [weights,setWeights]=useState<Record<string,string>>({});
  const [result,setResult]=useState<RebalancePlanResponse|null>(null);
  const [error,setError]=useState("");
  const [busy,setBusy]=useState(false);
  const [commissionBps,setCommissionBps]=useState("0");
  const [slippageBps,setSlippageBps]=useState("0");
  const [sellTaxBps,setSellTaxBps]=useState("0");
  const costRates=[commissionBps,slippageBps,sellTaxBps].map(Number);
  const costsValid=[commissionBps,slippageBps,sellTaxBps].every(value=>value.trim()!==""&&Number.isFinite(Number(value))&&Number(value)>=0&&Number(value)<=1000);
  useEffect(()=>{
    setWeights(equalWeights(unique.map(item=>item.name)));
    setResult(null);setError("");
  },[signature]);
  const total=unique.reduce((sum,item)=>sum+(Number(weights[item.name])||0),0);
  const valid=assets.length>0&&unique.length>0&&unique.every(item=>weights[item.name]!==undefined&&Number.isFinite(Number(weights[item.name]))&&Number(weights[item.name])>=0&&Number(weights[item.name])<=100)&&Math.abs(total-100)<0.0001&&costsValid;

  async function calculate(event:FormEvent){
    event.preventDefault();
    if(!valid||busy)return;
    setBusy(true);setError("");setResult(null);
    try{
      const response=await api.rebalancePortfolio({
        assets:assets.map(({name,quantity,current_price})=>({name,quantity,current_price})),
        target_weights:Object.fromEntries(unique.map(item=>[item.name,Number(weights[item.name])])),
        cost_assumptions:{commission_bps:costRates[0],slippage_bps:costRates[1],sell_tax_bps:costRates[2]}
      });
      setResult(response.result);
    }catch(err){setError(err instanceof Error?err.message:"Could not calculate rebalancing plan.");}
    finally{setBusy(false);}
  }

  return <section className="panel rebalance-planner">
    <div className="rebalance-heading"><div><p className="eyebrow">TARGET WEIGHTS</p><h2>Rebalancing planner</h2><p className="muted">Model indicative changes to reach your target allocation using the prices entered above.</p></div><span className="mode-tag"><ArrowLeftRight size={14}/> Planning only</span></div>
    {assets.length===0?<div className="empty-state"><p>Add holdings first</p><span>Your portfolio is needed to calculate target values.</span></div>:<>
      <form className="rebalance-form" onSubmit={calculate}>
        {unique.map(item=><label className="field rebalance-weight" key={item.key}><span>{item.name} target (%)</span><input type="number" min="0" max="100" step="0.01" value={weights[item.name]??""} onChange={event=>{setWeights(current=>({...current,[item.name]:event.target.value}));setResult(null);setError("");}}/></label>)}
        <div className="rebalance-weight-total"><span>Target total</span><strong className={Math.abs(total-100)<0.0001?"valid":"invalid"}>{total.toFixed(2)}%</strong></div>
        <div className="rebalance-cost-inputs"><p>Optional cost estimates (basis points; 1 bp = 0.01%)</p><label className="field"><span>Commission bps</span><input type="number" min="0" max="1000" step="0.01" value={commissionBps} onChange={event=>{setCommissionBps(event.target.value);setResult(null);setError("");}}/></label><label className="field"><span>Slippage bps</span><input type="number" min="0" max="1000" step="0.01" value={slippageBps} onChange={event=>{setSlippageBps(event.target.value);setResult(null);setError("");}}/></label><label className="field"><span>Sell tax bps</span><input type="number" min="0" max="1000" step="0.01" value={sellTaxBps} onChange={event=>{setSellTaxBps(event.target.value);setResult(null);setError("");}}/></label></div>
        <button className="primary-button" type="submit" disabled={!valid||busy}><RefreshCw size={15}/> {busy?"Calculating…":"Calculate rebalancing plan"}</button>
      </form>
      {error&&<div className="error-banner">{error}</div>}
      {result&&<div className="rebalance-results">
        <div className="rebalance-summary"><div><span>Portfolio value</span><strong>{money(result.total_market_value)}</strong></div><div><span>Buy notional</span><strong className="buy">{money(result.buy_notional_total)}</strong></div><div><span>Sell notional</span><strong className="sell">{money(result.sell_notional_total)}</strong></div><div><span>Gross turnover</span><strong>{money(result.gross_trade_notional)}</strong></div><div><span>Estimated costs</span><strong>{money(result.estimated_cost_total)}</strong></div><div><span>{result.estimated_net_cash_outflow>=0?"Cash needed":"Cash released"}</span><strong>{money(Math.abs(result.estimated_net_cash_outflow))}</strong></div></div>
        <div className="rebalance-table-wrap"><table className="rebalance-table"><thead><tr><th>Holding</th><th>Current</th><th>Target</th><th>Drift</th><th>Action</th><th>Notional</th><th>Units</th><th>Cost estimate</th></tr></thead><tbody>{result.positions.map(row=><tr key={row.name}><td>{row.name}</td><td>{row.current_weight_percent.toFixed(2)}%</td><td>{row.target_weight_percent.toFixed(2)}%</td><td>{row.weight_drift_percent>0?"+":""}{row.weight_drift_percent.toFixed(2)}%</td><td className={row.action.toLowerCase()}>{row.action}</td><td>{money(row.indicative_trade_value)}</td><td>{row.indicative_trade_units.toFixed(8)}</td><td title={`Commission ${money(row.estimated_commission)} · Slippage ${money(row.estimated_slippage)} · Sell tax ${money(row.estimated_sell_tax)}`}>{money(row.estimated_total_cost)}</td></tr>)}</tbody></table></div>
        <p className="disclaimer-text">{result.disclaimer} Estimates use the rates entered, rounded to cents per holding. Rates are simplified assumptions, not an official broker/tax schedule. Rounding and price movement can make buy/sell totals differ slightly.</p>
      </div>}
    </>}
  </section>;
}
