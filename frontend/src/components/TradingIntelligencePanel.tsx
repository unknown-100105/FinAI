import { useEffect, useState, type FormEvent } from "react";
import { AlertTriangle, Database, Play, ShieldCheck } from "lucide-react";
import { api, type TradingCandle, type TradingAssetClass, type TradingIntelligenceResponse, type TradingStrategyInfo, type TradingMarketInfo, type TradingStyleInfo, type TradingBacktestResponse, type TradingBacktestStrategy, type TradingWalkForwardResponse, type TradingExecutionSensitivityResponse, type TradingMarketDataDataset } from "../api/client";
import "./TradingIntelligencePanel.css";
import { parseOhlcvCsv } from "../utils/ohlcvCsv";
import PortfolioBacktestPanel from "./PortfolioBacktestPanel";
import TradingScannerPanel from "./TradingScannerPanel";
import PairsResearchPanel from "./PairsResearchPanel";
import TradingAlertsPanel from "./TradingAlertsPanel";
function demoCandles(timeframe="1d"):TradingCandle[]{
 const steps:Record<string,number>={"1m":60000,"5m":300000,"15m":900000,"1h":3600000,"4h":14400000,"1d":86400000,"1w":604800000,"1mo":2592000000};
 const interval=steps[timeframe]||86400000;const bars:TradingCandle[]=[];let previous=100;const now=Date.now()-Math.min(interval/4,300000);
 for(let i=0;i<80;i++){
  const close=100+i*.18+Math.sin(i/4)*1.2,open=previous;
  bars.push({open:Number(open.toFixed(4)),high:Number((Math.max(open,close)+.55).toFixed(4)),low:Number((Math.min(open,close)-.55).toFixed(4)),close:Number(close.toFixed(4)),volume:1000+i*25,timestamp:new Date(now-(79-i)*interval).toISOString()});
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
 const [csvName,setCsvName]=useState("");
 const [savedDatasets,setSavedDatasets]=useState<TradingMarketDataDataset[]>([]);
 const [selectedDatasetId,setSelectedDatasetId]=useState("");
 const [datasetBusy,setDatasetBusy]=useState(false);
 const [datasetError,setDatasetError]=useState("");
 const [datasetNotice,setDatasetNotice]=useState("");
 const [catalog,setCatalog]=useState<TradingStrategyInfo[]>([]),[markets,setMarkets]=useState<TradingMarketInfo[]>([]),[styles,setStyles]=useState<TradingStyleInfo[]>([]),[statusDefinitions,setStatusDefinitions]=useState<Record<string,string>>({}),[catalogDisclaimer,setCatalogDisclaimer]=useState(""),[epoNote,setEpoNote]=useState(""),[marketFilter,setMarketFilter]=useState("ALL"),[styleFilter,setStyleFilter]=useState("ALL"),[error,setError]=useState(""),[busy,setBusy]=useState(false);
 const [backtestStrategy,setBacktestStrategy]=useState<TradingBacktestStrategy>("momentum"),[backtest,setBacktest]=useState<TradingBacktestResponse|null>(null),[backtestError,setBacktestError]=useState(""),[backtestBusy,setBacktestBusy]=useState(false);
 const [walkForward,setWalkForward]=useState<TradingWalkForwardResponse|null>(null),[walkForwardError,setWalkForwardError]=useState(""),[walkForwardBusy,setWalkForwardBusy]=useState(false),[walkFolds,setWalkFolds]=useState("3"),[warmupBars,setWarmupBars]=useState("50");
 const [sensitivity,setSensitivity]=useState<TradingExecutionSensitivityResponse|null>(null),[sensitivityError,setSensitivityError]=useState(""),[sensitivityBusy,setSensitivityBusy]=useState(false);
 useEffect(()=>{void refreshSavedDatasets();},[]);
 useEffect(()=>{api.tradingCatalog().then(r=>{setCatalog(r.strategies);setMarkets(r.market_taxonomy);setStyles(r.trading_styles);setStatusDefinitions(r.status_definitions);setCatalogDisclaimer(r.disclaimer);setEpoNote(r.unresolved_terms.EPO||"");}).catch(()=>{api.tradingStrategies().then(r=>setCatalog(r.strategies)).catch(()=>setCatalog([]));});},[]);
 useEffect(()=>{setSensitivity(null);setSensitivityError("");},[symbol,asset,timeframe,equity,risk,cap,fees,slippage,json,backtestStrategy]);
 async function refreshSavedDatasets(){
  try{
   const response=await api.tradingMarketDataDatasets(undefined,100);
   setSavedDatasets(response.datasets);
   setSelectedDatasetId(current=>response.datasets.some(item=>item.dataset_id===current)?current:(response.datasets[0]?.dataset_id||""));
  }catch(err){
   setDatasetError(err instanceof Error?err.message:"Could not load locally saved OHLCV datasets.");
  }
 }
 async function saveCurrentDataset(){
  setDatasetError("");setDatasetNotice("");
  if(synthetic){setDatasetError("Synthetic demo candles cannot be saved as user-provided historical data.");return;}
  let bars:TradingCandle[];
  try{
   const parsed:unknown=JSON.parse(json);
   if(!Array.isArray(parsed))throw new Error("Candle data must be a JSON array.");
   bars=parsed as TradingCandle[];
  }catch(err){
   setDatasetError(err instanceof Error?err.message:"Candle JSON is invalid.");
   return;
  }
  setDatasetBusy(true);
  try{
   const sourceName=(csvName.split(" · ")[0]||(`${symbol.trim().toUpperCase()}-${timeframe}-history.json`)).slice(0,120);
   const response=await api.tradingMarketDataImport({
    symbol:symbol.trim().toUpperCase(),asset_class:asset,timeframe,source_name:sourceName,bars,
   });
   setSelectedDatasetId(response.dataset.dataset_id);
   setDatasetNotice(response.status==="ALREADY_EXISTS"?"This exact dataset was already saved; no duplicate rows were created.":"Saved "+response.dataset.bar_count+" historical candles locally. Checksum verified at import.");
   await refreshSavedDatasets();
  }catch(err){
   setDatasetError(err instanceof Error?err.message:"Could not save this historical dataset.");
  }finally{
   setDatasetBusy(false);
  }
 }
 async function loadSavedDataset(){
  if(!selectedDatasetId)return;
  setDatasetError("");setDatasetNotice("");setDatasetBusy(true);
  try{
   const response=await api.tradingMarketDataDataset(selectedDatasetId);
   if(!response.checksum_verified||response.status!=="FOUND")throw new Error("Stored dataset failed checksum verification; it was not loaded.");
   setSymbol(response.dataset.symbol);
   setAsset(response.dataset.asset_class);
   setTimeframe(response.dataset.timeframe);
   setJson(JSON.stringify(response.bars,null,2));
   setSynthetic(false);
   setCsvName(response.dataset.source_name+" · "+response.dataset.bar_count+" candles · locally saved, user provided");
   setResult(null);setBacktest(null);setBacktestError("");
   setWalkForward(null);setWalkForwardError("");
   setSensitivity(null);setSensitivityError("");
   setDatasetNotice("Loaded "+response.dataset.bar_count+" candles with a verified stored checksum. Original source authenticity remains unverified.");
  }catch(err){
   setDatasetError(err instanceof Error?err.message:"Could not load the selected historical dataset.");
  }finally{
   setDatasetBusy(false);
  }
 }
 async function importCandleCsv(file:File){
  setError("");
  if(file.size>5*1024*1024){setError("CSV files must be 5 MB or smaller.");return;}
  try{
   const candles=parseOhlcvCsv(await file.text());
   setJson(JSON.stringify(candles,null,2));
   setSynthetic(false);
   setCsvName(file.name+" · "+candles.length+" candles · user supplied");
   setResult(null);setBacktest(null);setBacktestError("");
   setWalkForward(null);setWalkForwardError("");
   setSensitivity(null);setSensitivityError("");
  }catch(err){
   setCsvName("");
   setError(err instanceof Error?err.message:"Could not import OHLCV CSV.");
  }
 }
 function loadDemo(){setJson(JSON.stringify(demoCandles(timeframe),null,2));setSynthetic(true);setCsvName("");setResult(null);setBacktest(null);setBacktestError("");setWalkForward(null);setWalkForwardError("");setSensitivity(null);setSensitivityError("");setError("");}
 async function submit(e:FormEvent){e.preventDefault();setError("");setResult(null);let bars:TradingCandle[];
  try{const parsed:unknown=JSON.parse(json);if(!Array.isArray(parsed))throw new Error("Candle data must be a JSON array.");bars=parsed as TradingCandle[];}
  catch(err){setError(err instanceof Error?err.message:"Invalid JSON.");return;}
  setBusy(true);try{setResult(await api.tradingAnalyze({symbol:symbol.trim().toUpperCase(),asset_class:asset,timeframe,source:synthetic?"synthetic_demo":"user_provided",account_equity:Number(equity),risk_percent:Number(risk),max_position_percent:Number(cap),transaction_cost_bps:Number(fees),slippage_bps:Number(slippage),bars}));}
  catch(err){setError(err instanceof Error?err.message:"Analysis failed.");}finally{setBusy(false);}
 }

 async function runBacktest(){
  setBacktestError("");setBacktest(null);
  if(asset==="FUTURES"||asset==="OPTIONS"){setBacktestError("Futures and options backtests are disabled until contract multipliers, margin, expiry and settlement rules are modeled.");return;}
  let parsed:unknown;
  try{parsed=JSON.parse(json);if(!Array.isArray(parsed))throw new Error("Candle data must be a JSON array.");}
  catch(err){setBacktestError(err instanceof Error?err.message:"Invalid JSON.");return;}
  setBacktestBusy(true);
  try{setBacktest(await api.tradingBacktest({symbol:symbol.trim().toUpperCase(),asset_class:asset,timeframe,source:synthetic?"synthetic_demo":"user_provided",strategy:backtestStrategy,initial_capital:Number(equity),risk_percent:Number(risk),max_position_percent:Number(cap),transaction_cost_bps:Number(fees),slippage_bps:Number(slippage),bars:parsed as TradingCandle[]}));}
  catch(err){setBacktestError(err instanceof Error?err.message:"Backtest failed.");}
  finally{setBacktestBusy(false);}
 }
 async function runWalkForward(){
  setWalkForwardError("");setWalkForward(null);
  if(asset==="FUTURES"||asset==="OPTIONS"){setWalkForwardError("Futures and options walk-forward are disabled until contract multipliers, margin, expiry and settlement rules are modeled.");return;}
  let parsed:unknown;
  try{parsed=JSON.parse(json);if(!Array.isArray(parsed))throw new Error("Candle data must be a JSON array.");}
  catch(err){setWalkForwardError(err instanceof Error?err.message:"Invalid JSON.");return;}
  setWalkForwardBusy(true);
  try{setWalkForward(await api.tradingWalkForward({symbol:symbol.trim().toUpperCase(),asset_class:asset,timeframe,source:synthetic?"synthetic_demo":"user_provided",strategy:backtestStrategy,initial_capital:Number(equity),risk_percent:Number(risk),max_position_percent:Number(cap),transaction_cost_bps:Number(fees),slippage_bps:Number(slippage),bars:parsed as TradingCandle[],folds:Number(walkFolds),warmup_bars:Number(warmupBars)}));}
  catch(err){setWalkForwardError(err instanceof Error?err.message:"Walk-forward evaluation failed.");}
  finally{setWalkForwardBusy(false);}
 }
 async function runExecutionSensitivity(){
  setSensitivityError("");setSensitivity(null);
  if(asset==="FUTURES"||asset==="OPTIONS"){setSensitivityError("Futures and options sensitivity are disabled until contract multipliers, margin, expiry and settlement rules are modeled.");return;}
  let parsed:unknown;
  try{parsed=JSON.parse(json);if(!Array.isArray(parsed))throw new Error("Candle data must be a JSON array.");}
  catch(err){setSensitivityError(err instanceof Error?err.message:"Invalid JSON.");return;}
  const riskValue=Number(risk),capValue=Number(cap),feeValue=Number(fees),slippageValue=Number(slippage);
  const scenarios=[
   {name:"Half risk budget",risk_percent:Math.max(0.01,riskValue/2)},
   {name:"Higher fees and slippage",transaction_cost_bps:Math.min(5000,Math.max(feeValue*1.5,feeValue+1)),slippage_bps:Math.min(5000,Math.max(slippageValue*1.5,slippageValue+1))},
   {name:"Double slippage",slippage_bps:Math.min(5000,Math.max(slippageValue*2,slippageValue+5))},
   {name:"Half position cap",max_position_percent:Math.max(0.01,capValue/2)}
  ];
  setSensitivityBusy(true);
  try{setSensitivity(await api.tradingExecutionSensitivity({symbol:symbol.trim().toUpperCase(),asset_class:asset,timeframe,source:synthetic?"synthetic_demo":"user_provided",strategy:backtestStrategy,initial_capital:Number(equity),risk_percent:riskValue,max_position_percent:capValue,transaction_cost_bps:feeValue,slippage_bps:slippageValue,bars:parsed as TradingCandle[],scenarios}));}
  catch(err){setSensitivityError(err instanceof Error?err.message:"Execution sensitivity failed.");}
  finally{setSensitivityBusy(false);}
 }
 const sizing=result?.risk_sizing;
 const visibleStrategies=catalog.filter(strategy=>(marketFilter==="ALL"||(strategy.asset_classes||[]).includes(marketFilter as TradingAssetClass))&&(styleFilter==="ALL"||(strategy.styles||[]).includes(styleFilter)));
 const curve=backtest?.equity_curve??[];const curveMin=curve.length?Math.min(...curve.map(p=>p.equity)):0;const curveMax=curve.length?Math.max(...curve.map(p=>p.equity)):1;const chartPoints=curve.map((p,i)=>((curve.length<=1?0:i/(curve.length-1)*620).toFixed(2))+","+(170-(p.equity-curveMin)/(curveMax-curveMin||1)*150).toFixed(2)).join(" ");
 const riskTiles=sizing?[["Quantity",fmt(sizing.quantity,6)],["Notional",money(sizing.position_notional)],["Estimated risk",money(sizing.estimated_risk)],["Stop reference",fmt(sizing.stop_reference_price,4)],["Target reference",fmt(sizing.target_reference_price,4)],["Risk / equity",fmt(sizing.risk_percent_of_equity)+"%"]]:[];
 return <section className="trading-intelligence">
  <div className="page-heading ti-heading"><div><p className="eyebrow">KEYLESS · CANDLE-INPUT ANALYSIS</p><h1>Trading Intelligence</h1><p className="muted">Compare technical screens, inspect risk sizing and understand abstention. No live quotes or orders.</p></div><span className="mode-tag"><ShieldCheck size={14}/> Research only</span></div>
  <div className="ti-safety"><AlertTriangle size={16}/><div><strong>Not live market analysis</strong><span>Import a chronological OHLCV CSV, paste candle JSON, or load the labeled synthetic example. FinAI does not fetch live prices in this build.</span></div></div>
  <TradingScannerPanel />
  <PairsResearchPanel />
  <TradingAlertsPanel />
  <form className="ti-form panel" onSubmit={submit}>
   <div className="ti-form-grid">
    <label className="field"><span>Symbol</span><input value={symbol} onChange={e=>setSymbol(e.target.value)} maxLength={24} required/></label>
    <label className="field"><span>Asset class</span><select value={asset} onChange={e=>{setAsset(e.target.value as TradingAssetClass);setResult(null);setBacktest(null);setBacktestError("");setWalkForward(null);setWalkForwardError("");setSensitivity(null);setSensitivityError("");}}>{["EQUITY","ETF","INDEX","COMMODITY","FX","CRYPTO","FUTURES","OPTIONS"].map(v=><option key={v}>{v}</option>)}</select></label>
    <label className="field"><span>Timeframe</span><select value={timeframe} onChange={e=>{const value=e.target.value;setTimeframe(value);setResult(null);setBacktest(null);setBacktestError("");setWalkForward(null);setWalkForwardError("");if(synthetic)setJson(JSON.stringify(demoCandles(value),null,2));}}>{["1m","5m","15m","1h","4h","1d","1w","1mo"].map(v=><option key={v}>{v}</option>)}</select></label>
    <label className="field"><span>Account equity (₹)</span><input type="number" min="1" value={equity} onChange={e=>setEquity(e.target.value)} required/></label>
    <label className="field"><span>Risk per trade (%)</span><input type="number" min=".01" max="2" step=".01" value={risk} onChange={e=>setRisk(e.target.value)} required/></label>
    <label className="field"><span>Max position (% equity)</span><input type="number" min=".01" max="100" step=".01" value={cap} onChange={e=>setCap(e.target.value)} required/></label>
    <label className="field"><span>Fees round trip (bps)</span><input type="number" min="0" max="5000" step=".1" value={fees} onChange={e=>setFees(e.target.value)} required/></label>
    <label className="field"><span>Slippage round trip (bps)</span><input type="number" min="0" max="5000" step=".1" value={slippage} onChange={e=>setSlippage(e.target.value)} required/></label>
    <label className="field"><span>Backtest strategy</span><select value={backtestStrategy} onChange={e=>{setBacktestStrategy(e.target.value as TradingBacktestStrategy);setBacktest(null);setWalkForward(null);setWalkForwardError("");setSensitivity(null);setSensitivityError("");}}>{[["trend_following","Trend following"],["momentum","Momentum"],["mean_reversion","Mean reversion"],["breakout","Breakout"]].map(([id,label])=><option value={id} key={id}>{label}</option>)}</select></label>
    <label className="field"><span>Walk-forward folds (2–5)</span><input type="number" min="2" max="5" step="1" value={walkFolds} onChange={e=>{setWalkFolds(e.target.value);setWalkForward(null);}}/></label>
    <label className="field"><span>Initial warmup bars (50–500)</span><input type="number" min="50" max="500" step="1" value={warmupBars} onChange={e=>{setWarmupBars(e.target.value);setWalkForward(null);}}/></label>
   </div>
   <div className="ti-candle-actions"><button type="button" className="secondary-button" onClick={loadDemo}><Database size={15}/> Load synthetic 80-bar demo</button><label className="secondary-button ti-import-button">Import OHLCV CSV<input type="file" accept=".csv,text/csv" onChange={event=>{const file=event.currentTarget.files?.[0];event.currentTarget.value="";if(file)void importCandleCsv(file);}}/></label><span>{csvName|| (json.trim()?json.trim().length.toLocaleString()+" JSON characters":"No candle data loaded")}</span></div>
   <div className="ti-dataset-tools">
    <label className="field ti-dataset-select"><span>Saved local historical datasets</span><select value={selectedDatasetId} onChange={event=>setSelectedDatasetId(event.target.value)}><option value="">Select a saved dataset</option>{savedDatasets.map(item=><option key={item.dataset_id} value={item.dataset_id}>{item.symbol} · {item.timeframe} · {item.bar_count} bars · {item.source_name}</option>)}</select></label>
    <div className="ti-dataset-buttons">
     <button type="button" className="secondary-button" onClick={()=>void loadSavedDataset()} disabled={datasetBusy||!selectedDatasetId}>{datasetBusy?"Loading…":"Load saved history"}</button>
     <button type="button" className="secondary-button" onClick={()=>void refreshSavedDatasets()} disabled={datasetBusy}>Refresh saved list</button>
     <button type="button" className="primary-button" onClick={()=>void saveCurrentDataset()} disabled={datasetBusy||!json.trim()||synthetic}>{datasetBusy?"Saving…":"Save current history locally"}</button>
    </div>
    {datasetError&&<div className="error-banner" role="alert">{datasetError}</div>}
    {datasetNotice&&<p className="ti-dataset-notice" role="status">{datasetNotice}</p>}
    <p className="disclaimer-text">Saved in local SQLite as user-provided history. Identical imports are deduplicated. Checksums detect local changes; they do not authenticate an exchange or data vendor. Synthetic demo candles cannot be saved.</p>
   </div>
   <label className="field ti-bars"><span>OHLCV candle JSON (chronological, oldest first)</span><textarea value={json} onChange={e=>{setJson(e.target.value);setSynthetic(false);setCsvName("");setResult(null);setBacktest(null);setBacktestError("");setWalkForward(null);setWalkForwardError("");setSensitivity(null);setSensitivityError("");}} rows={9} placeholder={'Array of candles: open, high, low, close, volume, timestamp (ISO with timezone).'} /></label>
   <div className="ti-candle-actions"><button className="primary-button ti-analyze" type="submit" disabled={busy||!json.trim()}><Play size={15}/>{busy?"Analyzing…":"Analyze supplied candles"}</button><button className="secondary-button" type="button" onClick={runBacktest} disabled={backtestBusy||!json.trim()}>{backtestBusy?"Backtesting…":"Run historical backtest"}</button><button className="secondary-button" type="button" onClick={runWalkForward} disabled={walkForwardBusy||!json.trim()}>{walkForwardBusy?"Evaluating folds…":"Run walk-forward"}</button><button className="secondary-button" type="button" onClick={runExecutionSensitivity} disabled={sensitivityBusy||!json.trim()}>{sensitivityBusy?"Comparing scenarios…":"Run execution sensitivity"}</button></div>
  </form>
  {error&&<div className="error-banner ti-error">{error}</div>}
  {result&&<div className="ti-results">
   <div className={"ti-recommendation "+(result.recommendation==="NO_TRADE"?"neutral":result.recommendation.toLowerCase())}><div><p className="eyebrow">SCREENING RESULT · {result.symbol}</p><h2>{result.recommendation}</h2><p>{result.selected_strategy||"No strategy passed the safety gates."}</p></div><span className="ti-score">{result.confidence_score==null?"—":(result.confidence_score*100).toFixed(0)+"%"}<small>heuristic score</small></span></div>
   <div className="ti-metrics">{[["Data quality",result.data_quality.status],["Market regime",result.indicators.market_regime],["Last close",money(result.indicators.last_close)],["RSI 14",fmt(result.indicators.rsi14)],["20-bar momentum",fmt(result.indicators.momentum20_percent)+"%"],["ATR 14",fmt(result.indicators.atr14)]].map(([label,value])=><div className="result-tile" key={label}><span>{label}</span><strong>{value}</strong></div>)}</div>
   {sizing&&<div className="panel ti-risk"><div className="panel-title-row"><h2>Illustrative risk sizing</h2><span className="mode-tag">No order created</span></div><div className="ti-metrics">{riskTiles.map(([label,value])=><div className="result-tile" key={label}><span>{label}</span><strong>{value}</strong></div>)}</div><p className="disclaimer-text">{sizing.assumptions.join(" ")}</p></div>}
   <div className="panel ti-candidates"><h2>Strategy candidates</h2>{result.strategy_candidates.length?result.strategy_candidates.map(c=><div className="ti-candidate" key={c.strategy_id}><div><strong>{c.strategy}</strong><span>{c.side} · {c.rationale}</span></div><strong>{Math.round(c.score*100)}</strong></div>):<p className="muted">No strategy triggered on the supplied candles.</p>}</div>
   {result.no_trade_reasons.length>0&&<div className="panel ti-no-trade"><h2>NO TRADE / quality gates</h2><ul>{result.no_trade_reasons.map(reason=><li key={reason}>{reason.replace(/_/g," ")}</li>)}</ul></div>}
   {result.data_quality.warnings.length>0&&<div className="panel ti-warnings"><h2>Data warnings</h2><ul>{result.data_quality.warnings.map(w=><li key={w}>{w}</li>)}</ul></div>}
   <p className="disclaimer-text">{result.disclaimer}</p>
  </div>}

  {backtestError&&<div className="error-banner ti-error" role="alert">{backtestError}</div>}
  {walkForwardError&&<div className="error-banner ti-error" role="alert">{walkForwardError}</div>}
  {sensitivityError&&<div className="error-banner ti-error" role="alert">{sensitivityError}</div>}
  {sensitivity&&<div className="panel ti-backtest-results">
   <div className="panel-title-row"><div><p className="eyebrow">EXECUTION & RISK SENSITIVITY · {sensitivity.data_source}</p><h2>{sensitivity.strategy.replace(/_/g," ")} · {sensitivity.symbol}</h2></div><span className="mode-tag">Fixed signals · no optimization</span></div>
   <p className="disclaimer-text">{sensitivity.methodology}</p>
   <div className="table-wrap"><table><thead><tr><th>Scenario</th><th>Risk %</th><th>Cap %</th><th>Fees bps</th><th>Slippage bps</th><th>Net P/L</th><th>Δ P/L</th><th>Return</th><th>Max DD</th><th>Costs</th></tr></thead><tbody>
    <tr><td><strong>Baseline</strong></td><td>{fmt(sensitivity.baseline.parameters.risk_percent)}</td><td>{fmt(sensitivity.baseline.parameters.max_position_percent)}</td><td>{fmt(sensitivity.baseline.parameters.transaction_cost_bps)}</td><td>{fmt(sensitivity.baseline.parameters.slippage_bps)}</td><td>{money(sensitivity.baseline.metrics.net_pnl)}</td><td>—</td><td>{fmt(sensitivity.baseline.metrics.total_return_percent)}%</td><td>{fmt(sensitivity.baseline.metrics.max_drawdown_percent)}%</td><td>{money(sensitivity.baseline.metrics.total_costs)}</td></tr>
    {sensitivity.scenarios.map(s=><tr key={s.name}><td>{s.name}</td><td>{fmt(s.parameters.risk_percent)}</td><td>{fmt(s.parameters.max_position_percent)}</td><td>{fmt(s.parameters.transaction_cost_bps)}</td><td>{fmt(s.parameters.slippage_bps)}</td><td>{money(s.metrics.net_pnl)}</td><td>{money(s.delta_vs_baseline.net_pnl)}</td><td>{fmt(s.metrics.total_return_percent)}%</td><td>{fmt(s.metrics.max_drawdown_percent)}%</td><td>{money(s.metrics.total_costs)}</td></tr>)}
   </tbody></table></div>
   <p className="disclaimer-text">{sensitivity.disclaimer}</p>
  </div>}
  {backtest&&<div className="panel ti-backtest-results">
   <div className="panel-title-row"><div><p className="eyebrow">HISTORICAL SIMULATION · {backtest.data_source}</p><h2>{backtest.strategy.replace(/_/g," ")} · {backtest.symbol}</h2></div><span className="mode-tag">No live orders</span></div>
   <div className="ti-backtest-metrics">{[["Trades",fmt(backtest.metrics.total_trades,0)],["Net P/L",money(backtest.metrics.net_pnl)],["Return",fmt(backtest.metrics.total_return_percent)+"%"],["Max drawdown",fmt(backtest.metrics.max_drawdown_percent)+"%"],["Win rate",fmt(backtest.metrics.win_rate_percent)+"%"],["Profit factor",fmt(backtest.metrics.profit_factor)],["Expectancy",money(backtest.metrics.expectancy_per_trade)],["Costs",money(backtest.metrics.total_costs)]].map(([label,value])=><div className="result-tile" key={label}><span>{label}</span><strong>{value}</strong></div>)}</div>
   <div className="ti-backtest-chart"><div className="panel-title-row"><h3>Equity curve</h3><span className="muted">{backtest.bar_count} candles</span></div><svg viewBox="0 0 640 180" role="img" aria-label="Backtest equity curve"><polyline points={chartPoints} fill="none" stroke="currentColor" strokeWidth="2"/></svg><div className="ti-chart-labels"><span>{money(curveMin)}</span><span>{money(curveMax)}</span></div></div>
   <div className="table-wrap"><table><thead><tr><th>Side</th><th>Entry</th><th>Exit</th><th>Qty</th><th>Net P/L</th><th>Exit reason</th></tr></thead><tbody>{backtest.trades.slice(-10).reverse().map((t,i)=><tr key={t.entry_timestamp+t.exit_timestamp+i}><td>{t.side}</td><td>{t.entry_timestamp.slice(0,10)}</td><td>{t.exit_timestamp.slice(0,10)}</td><td>{fmt(t.quantity,6)}</td><td>{money(t.net_pnl)}</td><td>{t.exit_reason}</td></tr>)}</tbody></table>{backtest.trades.length===0&&<p className="muted">No trades were generated for these settings.</p>}</div>
   <div className="ti-backtest-assumptions"><strong>Simulation assumptions</strong><ul>{backtest.assumptions.map(a=><li key={a}>{a}</li>)}</ul><p className="disclaimer-text">{backtest.disclaimer}</p></div>
  </div>}
  {walkForward&&<div className="panel ti-backtest-results">
   <div className="panel-title-row"><div><p className="eyebrow">WALK-FORWARD RESEARCH · {walkForward.data_source}</p><h2>{walkForward.strategy.replace(/_/g," ")} · {walkForward.symbol}</h2></div><span className="mode-tag">Independent fold capital</span></div>
   <p className="disclaimer-text">{walkForward.methodology}</p>
   <div className="ti-backtest-metrics">{[["Folds",fmt(walkForward.summary.fold_count,0)],["Total trades",fmt(walkForward.summary.total_trades,0)],["Mean fold return",fmt(walkForward.summary.mean_fold_return_percent)+"%"],["Median fold return",fmt(walkForward.summary.median_fold_return_percent)+"%"],["Positive folds",fmt(walkForward.summary.positive_fold_rate_percent)+"%"],["Worst fold",fmt(walkForward.summary.worst_fold_return_percent)+"%"],["Worst drawdown",fmt(walkForward.summary.worst_fold_max_drawdown_percent)+"%"],["Aggregate PF",fmt(walkForward.summary.aggregate_profit_factor)]].map(([label,value])=><div className="result-tile" key={label}><span>{label}</span><strong>{value}</strong></div>)}</div>
   <div className="table-wrap"><table><thead><tr><th>Fold</th><th>Test start</th><th>Test end</th><th>Bars</th><th>Trades</th><th>Net P/L</th><th>Return</th><th>Max DD</th><th>PF</th></tr></thead><tbody>{walkForward.folds.map(f=><tr key={f.fold}><td>{f.fold}</td><td>{f.test_start.slice(0,10)}</td><td>{f.test_end.slice(0,10)}</td><td>{f.out_of_sample_bars}</td><td>{f.trade_count}</td><td>{money(f.net_pnl)}</td><td>{fmt(f.return_percent)}%</td><td>{fmt(f.max_drawdown_percent)}%</td><td>{fmt(f.profit_factor)}</td></tr>)}</tbody></table></div>
   <p className="disclaimer-text">Fold P/L and aggregate return use separate starting capital per fold and are not compounded. {walkForward.disclaimer}</p>
  </div>}
  <PortfolioBacktestPanel />
  <div className="panel ti-catalog">
   <div className="panel-title-row"><div><p className="eyebrow">MARKET UNIVERSE · REGISTRY v1.0</p><h2>Instrument and market coverage</h2></div><span className="mode-tag">Metadata-gated</span></div>
   <div className="ti-strategy-grid">{markets.map(m=><div className="ti-strategy-card" key={m.id}><strong>{m.label}</strong><span className={"ti-status "+(m.contract_metadata_required?"provider-required":"implemented")}>{m.id}</span><p>{m.notes}</p><small>Instruments: {m.instrument_types.join(", ")}</small><small>Required metadata: {m.additional_metadata.join(", ")}</small>{!m.tradable_directly&&<small>Benchmark only: use a verified tradable wrapper.</small>}</div>)}</div>
   <div className="panel-title-row" style={{marginTop:24}}><div><p className="eyebrow">DISCOVERY REGISTRY</p><h2>Strategy and style coverage</h2></div><span className="muted">{visibleStrategies.length} of {catalog.length} strategies · {styles.length} styles</span></div>
   <div className="ti-form-grid">
    <label className="field"><span>Discover by market</span><select value={marketFilter} onChange={e=>setMarketFilter(e.target.value)}><option value="ALL">All markets</option>{markets.map(m=><option value={m.id} key={m.id}>{m.label}</option>)}</select></label>
    <label className="field"><span>Discover by style</span><select value={styleFilter} onChange={e=>setStyleFilter(e.target.value)}><option value="ALL">All styles</option>{styles.map(style=><option value={style.id} key={style.id}>{style.label}</option>)}</select></label>
   </div>
   <div className="ti-strategy-grid">{styles.map(style=><div className="ti-strategy-card" key={style.id}><strong>{style.label}</strong><span className={"ti-status "+style.status.replace(/_/g,"-")}>{style.status.replace(/_/g," ")}</span><small>Strategies: {style.strategy_ids.join(", ")}</small></div>)}</div>
   <div className="ti-strategy-grid">{visibleStrategies.map(s=><div className="ti-strategy-card" key={s.id}><strong>{s.name}</strong><span className={"ti-status "+s.status.replace(/_/g,"-")}>{s.status.replace(/_/g," ")}</span><p>{s.description}</p><small>Styles: {(s.styles||[]).join(", ")||"Not classified"}</small><small>Markets: {(s.asset_classes||[]).join(", ")||"Not classified"} · Horizons: {(s.horizons||[]).join(", ")||"Not specified"}</small><small>Prerequisites: {(s.prerequisites||s.requirements||[]).join("; ")}</small><details><summary>Risk disclosure and status meaning</summary><p>{s.risk_disclosure||"Legacy strategy metadata; consult the endpoint before relying on this status."}</p><p>{statusDefinitions[s.status]||"Status definition unavailable."}</p></details></div>)}</div>
   {epoNote&&<p className="disclaimer-text"><strong>EPO terminology:</strong> {epoNote}</p>}
   <p className="disclaimer-text">{catalogDisclaimer}</p>
  </div>
  <div className="panel ti-roadmap"><h2>Unavailable until prerequisites are met</h2><p>Scalping is research/simulation only. Paired/statistical arbitrage, cross-exchange and calendar/basis/funding strategies need validated paired or synchronized venue data, executable quotes and full costs. Event-driven and IPO analysis need source-verified calendars/news. Futures need contract multipliers, margin, expiry and settlement. Calendar/diagonal options need multi-expiry volatility surfaces. Live brokerage execution remains disabled.</p></div>
 </section>;
}
