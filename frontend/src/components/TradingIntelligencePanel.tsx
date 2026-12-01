import { useEffect, useState, type FormEvent } from "react";
import { Activity, AlertTriangle, Database, Play, ShieldCheck } from "lucide-react";
import { api, type TradingCandle, type TradingAssetClass, type TradingIntelligenceResponse, type TradingStrategyInfo } from "../api/client";
import "./TradingIntelligencePanel.css";
function demoCandles(timeframe="1d"):TradingCandle[]{
 const steps:Record<string,number>={"1m":60000,"5m":300000,"15m":900000,"1h":3600000,"4h":14400000,"1d":86400000,"1w":604800000,"1mo":2592000000};
 const interval=steps[timeframe]||86400000;const bars:TradingCandle[]=[];let previous=100;const now=Date.now()-Math.min(interval/4,300000);
 for(let i=0;i<80;i++){
  const close=100+i*.18+Math.sin(i/4)*1.2,open=previous;
  bars.push({open:Number(open.toFixed(4)),high:Number((Math.max(open,close)+.55).toFixed(4)),low:Number((Math.min(open,close)-.55).toFixed(4)),close:Number(close.toFixed(4)),volume:1000+i*25,timestamp:new Date(now-(79-i)*86400000).toISOString()});
  previous=close;
 }
 return bars;
}
const fmt=(v:number|null|undefined,d=2)=>v==null?"—":Number(v).toLocaleString("en-IN",{maximumFractionDigits:d});
const money=(v:number|null|undefined)=>v==null?"—":new Intl.NumberFormat("en-IN",{style:"currency",currency:"INR",maximumFractionDigits:2}).format(v);
export default function TradingIntelligencePanel(){
 const [symbol,setSymbol]=useState("NIFTY"),[asset,setAsset]=useState<TradingAssetClass>("INDEX"),[timeframe,setTimeframe]=useState("1d");
 const [equity,setEquity]=useState("100000"),[risk,setRisk]=useState("1"),[cap,setCap]=useState("20"),[fees,setFees]=useState("10"),[slippage,setSlippage]=useState("15");
 const [json,setJson]=useState(""),[synthetic,setSynthetic]=useState(false),[result,setResult]=useState<TradingIntelligenceResponse|null>(null);
 const [catalog,setCatalog]=useState<TradingStrategyInfo[]>([]),[error,setError]=useState(""),[busy,setBusy]=useState(false);
 useEffect(()=>{api.tradingStrategies().then(r=>setCatalog(r.strategies)).catch(()=>setCatalog([]));},[]);
 function loadDemo(){setJson(JSON.stringify(demoCandles(timeframe),null,2));setSynthetic(true);setResult(null);setError("");}
 async function submit(e:FormEvent){e.preventDefault();setError("");setResult(null);let bars:TradingCandle[];
  try{const parsed:unknown=JSON.parse(json);if(!Array.isArray(parsed))throw new Error("Candle data must be a JSON array.");bars=parsed as TradingCandle[];}
  catch(err){setError(err instanceof Error?err.message:"Invalid JSON.");return;}
  setBusy(true);try{setResult(await api.tradingAnalyze({symbol:symbol.trim().toUpperCase(),asset_class:asset,timeframe,source:synthetic?"synthetic_demo":"user_provided",account_equity:Number(equity),risk_percent:Number(risk),max_position_percent:Number(cap),transaction_cost_bps:Number(fees),slippage_bps:Number(slippage),bars}));}
  catch(err){setError(err instanceof Error?err.message:"Analysis failed.");}finally{setBusy(false);}
 }
 const sizing=result?.risk_sizing;
 const riskTiles=sizing?[["Quantity",fmt(sizing.quantity,6)],["Notional",money(sizing.position_notional)],["Estimated risk",money(sizing.estimated_risk)],["Stop reference",fmt(sizing.stop_reference_price,4)],["Target reference",fmt(sizing.target_reference_price,4)],["Risk / equity",fmt(sizing.risk_percent_of_equity)+"%"]]:[];
 return <section className="trading-intelligence">
  <div className="page-heading ti-heading"><div><p className="eyebrow">KEYLESS · CANDLE-INPUT ANALYSIS</p><h1>Trading Intelligence</h1><p className="muted">Compare technical screens, inspect risk sizing and understand abstention. No live quotes or orders.</p></div><span className="mode-tag"><ShieldCheck size={14}/> Research only</span></div>
  <div className="ti-safety"><AlertTriangle size={16}/><div><strong>Not live market analysis</strong><span>Paste candles or load a synthetic example. Demo candles are labeled and never shown as live prices.</span></div></div>
  <form className="ti-form panel" onSubmit={submit}>
   <div className="ti-form-grid">
    <label className="field"><span>Symbol</span><input value={symbol} onChange={e=>setSymbol(e.target.value)} maxLength={24} required/></label>
    <label className="field"><span>Asset class</span><select value={asset} onChange={e=>{setAsset(e.target.value as TradingAssetClass);setResult(null);}}>{["EQUITY","ETF","INDEX","COMMODITY","FX","CRYPTO","FUTURES","OPTIONS"].map(v=><option key={v}>{v}</option>)}</select></label>
    <label className="field"><span>Timeframe</span><select value={timeframe} onChange={e=>{const value=e.target.value;setTimeframe(value);setResult(null);if(synthetic)setJson(JSON.stringify(demoCandles(value),null,2));}}>{["1m","5m","15m","1h","4h","1d","1w","1mo"].map(v=><option key={v}>{v}</option>)}</select></label>
    <label className="field"><span>Account equity (₹)</span><input type="number" min="1" value={equity} onChange={e=>setEquity(e.target.value)} required/></label>
    <label className="field"><span>Risk per trade (%)</span><input type="number" min=".01" max="2" step=".01" value={risk} onChange={e=>setRisk(e.target.value)} required/></label>
    <label className="field"><span>Max position (% equity)</span><input type="number" min=".01" max="100" step=".01" value={cap} onChange={e=>setCap(e.target.value)} required/></label>
    <label className="field"><span>Fees round trip (bps)</span><input type="number" min="0" max="5000" step=".1" value={fees} onChange={e=>setFees(e.target.value)} required/></label>
    <label className="field"><span>Slippage round trip (bps)</span><input type="number" min="0" max="5000" step=".1" value={slippage} onChange={e=>setSlippage(e.target.value)} required/></label>
   </div>
   <div className="ti-candle-actions"><button type="button" className="secondary-button" onClick={loadDemo}><Database size={15}/> Load synthetic 80-bar demo</button><span>{json.trim()?json.trim().length.toLocaleString()+" JSON characters":"No candle data loaded"}</span></div>
   <label className="field ti-bars"><span>OHLCV candle JSON (chronological, oldest first)</span><textarea value={json} onChange={e=>{setJson(e.target.value);setSynthetic(false);setResult(null);}} rows={9} placeholder={'Array of candles: open, high, low, close, volume, timestamp (ISO with timezone).'} /></label>
   <button className="primary-button ti-analyze" type="submit" disabled={busy||!json.trim()}><Play size={15}/>{busy?"Analyzing…":"Analyze supplied candles"}</button>
  </form>
  {error&&<div className="error-banner ti-error">{error}</div>}
  {result&&<div className="ti-results">
   <div className={"ti-recommendation "+(result.recommendation==="NO_TRADE"?"neutral":result.recommendation.toLowerCase())}><div><p className="eyebrow">SCREENING RESULT · {result.symbol}</p><h2>{result.recommendation}</h2><p>{result.selected_strategy||"No strategy passed the safety gates."}</p></div><span className="ti-score">{result.confidence_score==null?"—":(result.confidence_score*100).toFixed(0)+"%"}<small>heuristic score</small></span></div>
   <div className="ti-metrics">{[["Data quality",result.data_quality.status],["Market regime",result.indicators.market_regime],["Last close",money(result.indicators.last_close)],["RSI 14",fmt(result.indicators.rsi14)],["20-bar momentum",fmt(result.indicators.momentum20_percent)+"%"],["ATR 14",fmt(result.indicators.atr14)]].map(([label,value])=><div className="result-tile" key={label}><span>{label}</span><strong>{value}</strong></div>)}</div>
   {sizing&&<div className="panel ti-risk"><div className="panel-title-row"><h2>Illustrative risk sizing</h2><span className="mode-tag">No order created</span></div><div className="ti-metrics">{riskTiles.map(([label,value])=><div className="result-tile" key={label}><span>{label}</span><strong>{value}</strong></div>)}</div><p className="disclaimer-text">{sizing.assumptions.join(" ")}</p></div>}
   <div className="panel ti-candidates"><h2>Strategy candidates</h2>{result.strategy_candidates.length?result.strategy_candidates.map(c=><div className="ti-candidate" key={c.strategy_id}><div><strong>{c.strategy}</strong><span>{c.side} · {c.rationale}</span></div><strong>{Math.round(c.score*100)}</strong></div>):<p className="muted">No strategy triggered on the supplied candles.</p>}</div>
   {result.no_trade_reasons.length>0&&<div className="panel ti-no-trade"><h2>NO TRADE / quality gates</h2><ul>{result.no_trade_reasons.map(reason=><li key={reason}>{reason.replaceAll("_"," ")}</li>)}</ul></div>}
   {result.data_quality.warnings.length>0&&<div className="panel ti-warnings"><h2>Data warnings</h2><ul>{result.data_quality.warnings.map(w=><li key={w}>{w}</li>)}</ul></div>}
   <p className="disclaimer-text">{result.disclaimer}</p>
  </div>}
  <div className="panel ti-catalog"><h2>Strategy coverage</h2><div className="ti-strategy-grid">{catalog.map(s=><div className="ti-strategy-card" key={s.id}><strong>{s.name}</strong><span className={"ti-status "+s.status.replaceAll("_","-")}>{s.status.replaceAll("_"," ")}</span><p>{s.description}</p><small>Needs: {s.requirements.join(", ")}</small></div>)}</div></div>
  <div className="panel ti-roadmap"><h2>Not implemented in this screen</h2><p>Options payoff/Greeks, paired trading, live arbitrage, event/news analysis and scalping execution require contract metadata, synchronized feeds, calibrated models and validation. They are not represented as available here.</p></div>
 </section>;
}
