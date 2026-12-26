import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import {
  Activity, ArrowRight, BarChart3, BookOpen, BrainCircuit, Calculator, CheckCircle2, CircleDollarSign, ExternalLink,
  Coins, GraduationCap, MessageCircle, PieChart, Plus, Search, Send, ShieldCheck, Sparkles, Wallet, Upload, X,
  type LucideIcon,
} from "lucide-react";
import StudyHub from "./components/StudyHub";
import BudgetPlanner from "./components/BudgetPlanner";
import KnowledgeSearch from "./components/KnowledgeSearch";
import StressTestPanel from "./components/StressTestPanel";
import CyclicStressResearchPanel from "./components/CyclicStressResearchPanel";
import CausalRiskLab from "./components/CausalRiskLab";
import PortfolioRebalancePlanner from "./components/PortfolioRebalancePlanner";
import TradingIntelligencePanel from "./components/TradingIntelligencePanel";
import OptionsLab from "./components/OptionsLab";
import PaperRiskControls from "./components/PaperRiskControls";
import PaperJournalPanel from "./components/PaperJournalPanel";
import ModelTechnologyExplorer from "./components/ModelTechnologyExplorer";
import SavedPortfolioWorkspace from "./components/SavedPortfolioWorkspace";
import "./components/SavedPortfolioWorkspace.css";
import { api, type PaperOrder, type PaperPortfolio, type PaperStatistics, type PaperTradingControl, type KnowledgeDocumentTemporal, type SystemReadiness } from "./api/client";

type Tab = "overview" | "chat" | "knowledge" | "calculators" | "budget" | "portfolio" | "paper" | "study" | "trading" | "causal" | "options" | "models";
type Calc = "emi" | "sip" | "compound";
type ChatSource = { title: string; url: string; evidenceId?: string; contentSha256?: string; temporal?: KnowledgeDocumentTemporal | null };
type Message = { role: "user" | "assistant"; text: string; details?: string; sources?: ChatSource[] };
type PaperSide = "BUY" | "SELL";
type PaperOrderForm = {symbol:string;side:PaperSide;quantity:string;price:string;sector:string;issuer:string};

const currency = (value: number) => new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 2 }).format(value);
const safeHttps = (value?: string | null): string | null => { try { const url = new URL(value || ""); return url.protocol === "https:" ? url.href : null; } catch { return null; } };
const numberValue = (value: string) => Number(value);
const createClientOrderId = () => (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function")
  ? crypto.randomUUID()
  : `order-${Date.now()}-${Math.random().toString(36).slice(2, 12)}`;

export default function App() {
  const [tab, setTab] = useState<Tab>("overview");
  const [apiStatus, setApiStatus] = useState<"checking" | "online" | "offline">("checking");
  const [systemReadiness, setSystemReadiness] = useState<SystemReadiness | null>(null);
  const [readinessBusy, setReadinessBusy] = useState(false);
  const [readinessError, setReadinessError] = useState("");
  const [readinessCheckedAt, setReadinessCheckedAt] = useState<string | null>(null);
  const [calc, setCalc] = useState<Calc>("emi");
  const [chatInput, setChatInput] = useState("");
  const [chatLanguage, setChatLanguage] = useState<"English"|"Tamil"|"Telugu"|"Kannada"|"Malayalam">("English");
  const [chatPersona, setChatPersona] = useState<"neutral"|"hype"|"stern">("neutral");
  const [sending, setSending] = useState(false);
  const [messages, setMessages] = useState<Message[]>([
    { role: "assistant", text: "Welcome to FinAI. Deterministic finance calculations are always preferred for numeric answers. A local language model is used only when you configure a loopback model server; live market data and bank connections are not assumed." },
  ]);
  const [calcResult, setCalcResult] = useState<Record<string, unknown> | null>(null);
  const [calcError, setCalcError] = useState("");
  const [emiForm, setEmiForm] = useState({principal: "1000000", annual_rate: "8.5", tenure_months: "240"});
  const [sipForm, setSipForm] = useState({monthly_investment: "5000", annual_return: "12", years: "10"});
  const [compoundForm, setCompoundForm] = useState({principal: "100000", annual_rate: "8", years: "5", compounding_frequency: "12"});
  const [portfolioRows, setPortfolioRows] = useState<Array<{name: string; quantity: number; current_price: number; cost_basis?: number; sector?: string; asset_class?: string}>>([]);
  const [historicalReturnsInput, setHistoricalReturnsInput] = useState("");
  const [historicalRiskFreeRate, setHistoricalRiskFreeRate] = useState("0");
  const [historicalPeriodsPerYear, setHistoricalPeriodsPerYear] = useState("252");
  const [positionForm, setPositionForm] = useState({name: "", quantity: "", current_price: "", cost_basis: "", sector: "", asset_class: ""});
  const [portfolioResult, setPortfolioResult] = useState<Record<string, unknown> | null>(null);
  const [portfolioError, setPortfolioError] = useState("");
  const [paperPortfolio, setPaperPortfolio] = useState<PaperPortfolio | null>(null);
  const [paperStatistics, setPaperStatistics] = useState<PaperStatistics | null>(null);
  const [paperOrders, setPaperOrders] = useState<PaperOrder[]>([]);
  const [paperForm, setPaperForm] = useState<PaperOrderForm>({symbol:"NIFTY",side:"BUY",quantity:"1",price:"100",sector:"",issuer:""});
  const [paperClientOrderId, setPaperClientOrderId] = useState(() => createClientOrderId());
  const [paperError, setPaperError] = useState("");
  const [paperBusy, setPaperBusy] = useState(false);
  const [paperControl, setPaperControl] = useState<PaperTradingControl | null>(null);
  const [paperNotice, setPaperNotice] = useState("");

  async function refreshSystemReadiness() {
    setReadinessBusy(true);
    setReadinessError("");
    try {
      const result = await api.systemReadiness();
      setSystemReadiness(result);
      setReadinessCheckedAt(new Date().toISOString());
    } catch (error) {
      setReadinessError(error instanceof Error ? error.message : "Could not load capability readiness.");
    } finally {
      setReadinessBusy(false);
    }
  }

  useEffect(() => {
    api.health().then(() => setApiStatus("online")).catch(() => setApiStatus("offline"));
    void refreshSystemReadiness();
  }, []);

  useEffect(() => {
    if (tab === "paper") refreshPaper().catch(error => setPaperError(error instanceof Error ? error.message : "Could not load simulator."));
  }, [tab]);

  async function refreshPaper() {
    const [account, orderList, stats, control] = await Promise.all([api.paperPortfolio(), api.paperOrders(200), api.paperStatistics(), api.paperControl()]);
    setPaperPortfolio(account);
    setPaperOrders(orderList.orders);
    setPaperStatistics(stats);
    setPaperControl(control);
  }

  async function togglePaperControl(enabled: boolean) {
    if (enabled && !window.confirm("Resume simulated order entry? This only enables local paper orders and never connects to a broker.")) return;
    setPaperError("");
    setPaperNotice("");
    setPaperBusy(true);
    try {
      await api.paperSetControl({enabled, confirm: enabled, reason: enabled ? "" : "Paused from FinAI UI"});
      await refreshPaper();
      setPaperNotice(enabled ? "Paper order entry resumed." : "Paper order entry paused. Existing positions and history are retained.");
    } catch (error) {
      setPaperError(error instanceof Error ? error.message : "Could not update order-entry control.");
    } finally {
      setPaperBusy(false);
    }
  }

  async function placePaperOrder(event: FormEvent) {
    event.preventDefault();
    setPaperError("");
    setPaperBusy(true);
    try {
      const result = await api.paperOrder({
        symbol:paperForm.symbol,side:paperForm.side,
        quantity:numberValue(paperForm.quantity),price:numberValue(paperForm.price),
        client_order_id:paperClientOrderId,
        ...(paperForm.sector.trim()?{sector:paperForm.sector.trim()}:{}),
        ...(paperForm.issuer.trim()?{issuer:paperForm.issuer.trim()}:{}),
      });
      await refreshPaper();
      const alertResult = result.alert_evaluation;
      if (alertResult.status === "EVALUATED" && (alertResult.triggered_count ?? 0) > 0) {
        setPaperNotice("Paper fill recorded. " + alertResult.triggered_count + " matching trading alert(s) triggered.");
      } else if (alertResult.status === "SKIPPED_IDEMPOTENT_REPLAY") {
        setPaperNotice("Duplicate submission recognized; no second paper fill or alert event was created.");
      } else if (alertResult.status === "SKIPPED" || alertResult.status === "UNAVAILABLE") {
        setPaperNotice("Paper fill recorded. Alert evaluation was skipped: " + (alertResult.message ?? alertResult.reason ?? alertResult.status) + ".");
      } else {
        setPaperNotice("Paper fill recorded. Matching active alert rules were evaluated; none crossed a threshold.");
      }
      setPaperClientOrderId(createClientOrderId());
    } catch (error) {
      setPaperError(error instanceof Error ? error.message : "Order rejected.");
    } finally {
      setPaperBusy(false);
    }
  }

  async function importPaperBackup(file: File) {
    setPaperError("");
    setPaperNotice("");
    if (file.size > 10 * 1024 * 1024) {
      setPaperError("Backup files must be 10 MB or smaller.");
      return;
    }
    let snapshot: unknown;
    try {
      snapshot = JSON.parse(await file.text());
    } catch {
      setPaperError("The selected backup is not valid JSON.");
      return;
    }
    if (!window.confirm("Restore this backup and replace the current paper-trading account, positions and order history? This cannot be undone. Export the current account first if you want to keep it.")) return;
    setPaperBusy(true);
    try {
      const result = await api.paperImport(snapshot, true);
      await refreshPaper();
      setPaperNotice("Backup restored: " + result.order_count + " orders; starting cash " + currency(Number(result.starting_cash)) + ".");
    } catch (error) {
      setPaperError(error instanceof Error ? error.message : "Backup restore failed.");
    } finally {
      setPaperBusy(false);
    }
  }

  async function resetPaper() {
    if (!window.confirm("Reset this simulated account? All paper orders and positions will be deleted.")) return;
    setPaperError("");
    setPaperNotice("");
    setPaperBusy(true);
    try {
      await api.paperReset(true);
      await refreshPaper();
    } catch (error) {
      setPaperError(error instanceof Error ? error.message : "Reset failed.");
    } finally {
      setPaperBusy(false);
    }
  }

  function changePaperField(key: keyof PaperOrderForm, value: string) {
    if (key === "side") {
      setPaperForm(form => ({...form, side: value as PaperSide}));
      setPaperClientOrderId(createClientOrderId());
      return;
    }
    setPaperForm(form => ({...form, [key]: value}) as PaperOrderForm);
    setPaperClientOrderId(createClientOrderId());
  }

  async function sendMessage(event?: FormEvent) {
    event?.preventDefault();
    const text = chatInput.trim();
    if (!text || sending) return;
    setMessages(current => [...current, {role: "user", text}]);
    setChatInput("");
    setSending(true);
    try {
      const result = await api.chat(text, chatLanguage, chatPersona);
      const sources = (result.rag?.documents || []).flatMap(doc => {
        const url = safeHttps(doc.url);
        return url ? [{
          title: doc.title || doc.source || "Retrieved source",
          url,
          evidenceId: doc.provenance?.evidence_id,
          contentSha256: doc.provenance?.content_sha256,
          temporal: doc.temporal,
        }] : [];
      });
      setMessages(current => [...current, {role: "assistant", text: String(result.response || result.message || "No response returned."), details: result.status ? String(result.status) : undefined, sources}]);
    } catch (error) {
      setMessages(current => [...current, {role: "assistant", text: `I could not reach the local API. Start the backend at localhost:8000 and retry. ${error instanceof Error ? error.message : ""}`}]);
    } finally {
      setSending(false);
    }
  }

  async function calculate(event: FormEvent) {
    event.preventDefault();
    setCalcError("");
    setCalcResult(null);
    try {
      let response;
      if (calc === "emi") {
        response = await api.emi({principal: numberValue(emiForm.principal), annual_rate: numberValue(emiForm.annual_rate), tenure_months: numberValue(emiForm.tenure_months)});
      } else if (calc === "sip") {
        response = await api.sip({monthly_investment: numberValue(sipForm.monthly_investment), annual_return: numberValue(sipForm.annual_return), years: numberValue(sipForm.years)});
      } else {
        response = await api.compound({principal: numberValue(compoundForm.principal), annual_rate: numberValue(compoundForm.annual_rate), years: numberValue(compoundForm.years), compounding_frequency: numberValue(compoundForm.compounding_frequency)});
      }
      setCalcResult(response.result as Record<string, unknown>);
    } catch (error) {
      setCalcError(error instanceof Error ? error.message : "Calculation failed.");
    }
  }

  function addPosition(event: FormEvent) {
    event.preventDefault();
    const name = positionForm.name.trim();
    const quantity = numberValue(positionForm.quantity);
    const current_price = numberValue(positionForm.current_price);
    if (!name || !Number.isFinite(quantity) || quantity <= 0 || !Number.isFinite(current_price) || current_price < 0) {
      setPortfolioError("Enter a name, positive quantity, and non-negative current price.");
      return;
    }
    const sector = positionForm.sector.trim();
    const asset_class = positionForm.asset_class.trim();
    if (sector.length > 80 || asset_class.length > 80 || sector.toLowerCase() === "unclassified" || asset_class.toLowerCase() === "unclassified") {
      setPortfolioError("Sector and asset-class labels must be 80 characters or fewer and cannot use the reserved label Unclassified.");
      return;
    }
    const row = {name, quantity, current_price, ...(positionForm.cost_basis ? {cost_basis: numberValue(positionForm.cost_basis)} : {}), ...(sector ? {sector} : {}), ...(asset_class ? {asset_class} : {})};
    setPortfolioRows(rows => [...rows, row]);
    setPortfolioResult(null);
    setPortfolioError("");
    setPositionForm({name: "", quantity: "", current_price: "", cost_basis: "", sector: "", asset_class: ""});
  }

  async function analyzePortfolio() {
    setPortfolioError("");
    setPortfolioResult(null);
    if (!portfolioRows.length) {
      setPortfolioError("Add at least one holding to analyze.");
      return;
    }
    try {
      const payload: {assets: typeof portfolioRows; periodic_returns?: number[]; risk_free_rate_annual?: number; periods_per_year?: number} = {assets: portfolioRows};
      if (historicalReturnsInput.trim()) {
        const rawReturns = historicalReturnsInput.trim().split(/[ ,;]+/).filter(Boolean);
        if (rawReturns.length < 2 || rawReturns.length > 5000) {
          setPortfolioError("Enter 2 to 5,000 periodic returns, separated by commas or spaces.");
          return;
        }
        const percentReturns = rawReturns.map(Number);
        const ratePercent = Number(historicalRiskFreeRate);
        const periods = Number(historicalPeriodsPerYear);
        if (percentReturns.some(value => !Number.isFinite(value)) || !Number.isFinite(ratePercent) || ratePercent < 0 || ratePercent > 100 || !Number.isInteger(periods) || periods < 1 || periods > 366) {
          setPortfolioError("Returns must be finite percentages; annual risk-free rate must be 0–100% and periods/year must be 1–366.");
          return;
        }
        payload.periodic_returns = percentReturns.map(value => value / 100);
        payload.risk_free_rate_annual = ratePercent / 100;
        payload.periods_per_year = periods;
      }
      const result = await api.portfolio(payload);
      setPortfolioResult(result);
    } catch (error) {
      setPortfolioError(error instanceof Error ? error.message : "Portfolio analysis failed.");
    }
  }

  const navigation: Array<{id: Tab; label: string; icon: LucideIcon}> = [
    {id: "overview", label: "Overview", icon: BarChart3},
    {id: "chat", label: "FinAI Chat", icon: MessageCircle},
    {id: "knowledge", label: "Knowledge search", icon: Search},
    {id: "calculators", label: "Calculators", icon: Calculator},
    {id: "budget", label: "Budget planner", icon: PieChart},
    {id: "portfolio", label: "Portfolio", icon: Wallet},
    {id: "trading", label: "Trading Intelligence", icon: Activity},
    {id: "causal", label: "Causal Risk Lab", icon: BrainCircuit},
    {id: "models", label: "Models & technology", icon: BrainCircuit},
    {id: "options", label: "Options Lab", icon: BarChart3},
    {id: "paper", label: "Paper trading", icon: Coins},
    {id: "study", label: "Study Hub", icon: BookOpen},
  ];

  return <div className="app-shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-mark"><Sparkles size={20}/></div><div><strong>FinAI</strong><span>Personal finance intelligence</span></div></div>
      <div className="nav-label">Workspace</div>
      <nav className="nav-list">{navigation.map(item => {const Icon=item.icon; return <button key={item.id} className={tab===item.id?"nav-item active":"nav-item"} onClick={()=>setTab(item.id)}><Icon size={18}/><span>{item.label}</span>{tab===item.id&&<span className="nav-active-dot"/>}</button>})}</nav>
      <div className="sidebar-bottom"><div className="offline-card"><ShieldCheck size={16}/><div><strong>Safe demo mode</strong><span>No bank or trading actions</span></div></div><div className="sidebar-version">FinAI v0.1.0</div></div>
    </aside>
    <main className="main-panel">
      <header className="topbar"><div className="breadcrumb">FinAI <span>/</span> {navigation.find(n=>n.id===tab)?.label}</div><div className="topbar-right"><span className={apiStatus==="online"?"api-pill online":"api-pill"}><span className="status-dot"/>{apiStatus==="checking"?"Checking API":apiStatus==="online"?"Core API online":"API offline"}</span><div className="avatar">F</div></div></header>
      <div className="page-content">
        {tab==="overview"&&<Overview setTab={setTab} apiStatus={apiStatus} readiness={systemReadiness} readinessBusy={readinessBusy} readinessError={readinessError} readinessCheckedAt={readinessCheckedAt} onRefreshReadiness={refreshSystemReadiness}/>}
        {tab==="chat"&&<section className="chat-page"><div className="page-heading"><div><p className="eyebrow">OFFLINE ASSISTANT</p><h1>Ask FinAI</h1><p className="muted">Five-language deterministic calculations and selected finance explanations, local evidence and optional loopback model inference. General conversation may require a configured local model.</p></div><span className="mode-tag"><Sparkles size={14}/> Local demo</span></div><div className="chat-controls">
          <label><span>Response language</span><select value={chatLanguage} onChange={event=>setChatLanguage(event.target.value as typeof chatLanguage)}><option>English</option><option>Tamil</option><option>Telugu</option><option>Kannada</option><option>Malayalam</option></select></label>
          <label><span>Assistant persona</span><select value={chatPersona} onChange={event=>setChatPersona(event.target.value as typeof chatPersona)}><option value="neutral">Neutral</option><option value="hype">Financial Hype Man</option><option value="stern">Stern Accountant</option></select></label>
          <p>Local model responses require a configured loopback model server. Without one, deterministic tools and evidence excerpts remain available.</p>
        </div>
        <div className="chat-card"><div className="chat-messages">{messages.map((message,index)=><div key={index} className={message.role==="user"?"message user-message":"message assistant-message"}><div className="message-label">{message.role==="user"?"You":"FinAI"}{message.details&&<span>{message.details}</span>}</div><div className="message-bubble">{message.text}</div>{message.sources&&message.sources.length>0&&<div className="chat-message-sources"><strong>Retrieved sources</strong>{message.sources.map((source,sourceIndex)=><div className="chat-source" key={`${source.url}-${sourceIndex}`}><a href={source.url} target="_blank" rel="noopener noreferrer">{source.title} <ExternalLink size={12}/></a>{source.temporal&&<span className={`chat-source-freshness state-${source.temporal.freshness_state.toLowerCase()}`}>{source.temporal.freshness_state}{source.temporal.age_days!==null? (source.temporal.age_days<0? ` · ${Math.abs(source.temporal.age_days).toFixed(0)}d future` : ` · ${source.temporal.age_days.toFixed(0)}d`) : " · age unknown"}</span>}{source.temporal?.warnings?.map((warning,warningIndex)=><small className="chat-source-warning" key={warningIndex}>{warning}</small>)}{source.evidenceId&&<small>Evidence ID {source.evidenceId}</small>}{source.contentSha256&&<small title={source.contentSha256}>SHA-256 {source.contentSha256.slice(0,16)}…</small>}</div>)}</div>}</div>)}{sending&&<div className="message assistant-message"><div className="message-label">FinAI</div><div className="message-bubble loading-dots">Thinking locally…</div></div>}</div><form className="chat-composer" onSubmit={sendMessage}><input value={chatInput} onChange={event=>setChatInput(event.target.value)} placeholder="Ask about EMI, SIP, inflation, diversification…" aria-label="Chat message"/><button type="submit" disabled={sending||!chatInput.trim()}><Send size={16}/> Send</button></form></div><div className="suggestion-row">{["What is diversification?","EMI for ₹10 lakh at 8.5% for 20 years","SIP 5000 at 12% for 10 years"].map(suggestion=><button key={suggestion} onClick={()=>setChatInput(suggestion)}>{suggestion}</button>)}</div></section>}
        {tab==="trading"&&<TradingIntelligencePanel/>}
        {tab==="causal"&&<CausalRiskLab assets={portfolioRows}/>}
        {tab==="models"&&<ModelTechnologyExplorer/>}
        {tab==="options"&&<OptionsLab/>}
        {tab==="knowledge"&&<KnowledgeSearch/>}
        {tab==="calculators"&&<section><div className="page-heading"><div><p className="eyebrow">DETERMINISTIC TOOLS</p><h1>Finance calculators</h1><p className="muted">Transparent math with assumptions you control.</p></div><span className="mode-tag"><Calculator size={14}/> Offline</span></div><div className="calculator-card"><div className="calc-tabs">{(["emi","sip","compound"] as Calc[]).map(id=><button key={id} className={calc===id?"selected":""} onClick={()=>{setCalc(id);setCalcResult(null);setCalcError("");}}>{id==="emi"?"Loan EMI":id==="sip"?"SIP projection":"Compound interest"}</button>)}</div><form onSubmit={calculate} className="calc-form">{calc==="emi"&&<><Field label="Loan principal (₹)" value={emiForm.principal} onChange={v=>setEmiForm(f=>({...f,principal:v}))}/><Field label="Annual interest rate (%)" value={emiForm.annual_rate} onChange={v=>setEmiForm(f=>({...f,annual_rate:v}))}/><Field label="Tenure (months)" value={emiForm.tenure_months} onChange={v=>setEmiForm(f=>({...f,tenure_months:v}))}/></>}{calc==="sip"&&<><Field label="Monthly investment (₹)" value={sipForm.monthly_investment} onChange={v=>setSipForm(f=>({...f,monthly_investment:v}))}/><Field label="Assumed annual return (%)" value={sipForm.annual_return} onChange={v=>setSipForm(f=>({...f,annual_return:v}))}/><Field label="Duration (years)" value={sipForm.years} onChange={v=>setSipForm(f=>({...f,years:v}))}/></>}{calc==="compound"&&<><Field label="Principal (₹)" value={compoundForm.principal} onChange={v=>setCompoundForm(f=>({...f,principal:v}))}/><Field label="Annual rate (%)" value={compoundForm.annual_rate} onChange={v=>setCompoundForm(f=>({...f,annual_rate:v}))}/><Field label="Duration (years)" value={compoundForm.years} onChange={v=>setCompoundForm(f=>({...f,years:v}))}/><label className="field"><span>Compounding frequency</span><select value={compoundForm.compounding_frequency} onChange={e=>setCompoundForm(f=>({...f,compounding_frequency:e.target.value}))}><option value="1">Annual</option><option value="2">Half-yearly</option><option value="4">Quarterly</option><option value="12">Monthly</option><option value="365">Daily</option></select></label></>}<button className="primary-button calculate-button" type="submit"><Calculator size={16}/> Calculate projection</button></form>{calcError&&<div className="error-banner">{calcError}</div>}{calcResult&&<CalculatorResults calc={calc} result={calcResult}/>}<p className="disclaimer-text">Projections assume constant inputs. Actual returns, rates, fees, taxes and lender terms can differ.</p></div></section>}
        {tab==="budget"&&<BudgetPlanner/>}
        {tab==="portfolio"&&<section><div className="page-heading"><div><p className="eyebrow">HOLDINGS ANALYSIS</p><h1>Portfolio workspace</h1><p className="muted">Add your holdings manually. FinAI uses only the values you enter.</p></div><span className="mode-tag"><Wallet size={14}/> No live prices</span></div><SavedPortfolioWorkspace/><div className="portfolio-layout"><div className="panel"><h2>Add holding</h2><form className="position-form" onSubmit={addPosition}><Field label="Asset / ticker" value={positionForm.name} onChange={v=>setPositionForm(f=>({...f,name:v}))} placeholder="e.g. NIFTY ETF" inputType="text"/><Field label="Quantity" value={positionForm.quantity} onChange={v=>setPositionForm(f=>({...f,quantity:v}))}/><Field label="Current price (₹)" value={positionForm.current_price} onChange={v=>setPositionForm(f=>({...f,current_price:v}))}/><Field label="Total cost basis (₹, optional)" value={positionForm.cost_basis} onChange={v=>setPositionForm(f=>({...f,cost_basis:v}))}/><Field label="Sector (optional)" value={positionForm.sector} onChange={v=>setPositionForm(f=>({...f,sector:v}))} inputType="text" placeholder="e.g. Technology, Financials"/><Field label="Asset class (optional)" value={positionForm.asset_class} onChange={v=>setPositionForm(f=>({...f,asset_class:v}))} inputType="text" placeholder="e.g. Equity, Debt, Cash"/><button className="secondary-button" type="submit"><Plus size={15}/> Add holding</button></form></div><div className="panel holdings-panel"><div className="panel-title-row"><h2>Your holdings</h2><button className="text-button" onClick={()=>{setPortfolioRows([]);setPortfolioResult(null);}} disabled={!portfolioRows.length}>Clear all</button></div>{portfolioRows.length===0?<div className="empty-state"><Wallet size={22}/><p>No holdings yet</p><span>Add assets to analyze allocation and concentration.</span></div>:<div className="holdings-list">{portfolioRows.map((row,index)=><div className="holding-row" key={index}><div><strong>{row.name}</strong><span>{row.quantity} units · {currency(row.current_price)} each{row.sector ? " · "+row.sector : ""}{row.asset_class ? " · "+row.asset_class : ""}</span></div><strong>{currency(row.quantity*row.current_price)}</strong><button className="icon-button" onClick={()=>{setPortfolioRows(rows=>rows.filter((_,i)=>i!==index));setPortfolioResult(null);}} aria-label="Remove holding"><X size={15}/></button></div>)}</div>}<div className="position-form"><h3>Optional historical returns</h3><Field label="Periodic returns (%) — comma or space separated" value={historicalReturnsInput} onChange={setHistoricalReturnsInput} inputType="text" placeholder="e.g. 1.2, -0.5, 0.8, -1.1"/><Field label="Annual risk-free rate (%)" value={historicalRiskFreeRate} onChange={setHistoricalRiskFreeRate}/><Field label="Periods per year (daily 252, monthly 12)" value={historicalPeriodsPerYear} onChange={setHistoricalPeriodsPerYear}/><p className="disclaimer-text">Leave returns blank to skip historical risk. Returns are percentages per period; use consistent daily, weekly or monthly data.</p></div><button className="primary-button analyze-button" onClick={analyzePortfolio} disabled={!portfolioRows.length}><BarChart3 size={16}/> Analyze portfolio</button>{portfolioError&&<div className="error-banner">{portfolioError}</div>}</div></div>{portfolioResult&&<PortfolioSummary data={portfolioResult}/>}<StressTestPanel assets={portfolioRows}/><CyclicStressResearchPanel/><PortfolioRebalancePlanner assets={portfolioRows}/><p className="disclaimer-text">This is a calculation based on your inputs only. No live quotes, personalized advice, or trade execution.</p></section>}
        {tab==="paper"&&<PaperTrading portfolio={paperPortfolio} statistics={paperStatistics} control={paperControl} onToggleControl={togglePaperControl} onRefresh={refreshPaper} orders={paperOrders} form={paperForm} onFormChange={changePaperField} onSubmit={placePaperOrder} onReset={resetPaper} onImportBackup={importPaperBackup} notice={paperNotice} error={paperError} busy={paperBusy}/>}
        {tab==="study"&&<StudyHub/>}
      </div>
    </main>
  </div>;
}

function Overview({
  setTab,
  apiStatus,
  readiness,
  readinessBusy,
  readinessError,
  readinessCheckedAt,
  onRefreshReadiness,
}: {
  setTab: (tab: Tab) => void;
  apiStatus: string;
  readiness: SystemReadiness | null;
  readinessBusy: boolean;
  readinessError: string;
  readinessCheckedAt: string | null;
  onRefreshReadiness: () => Promise<void>;
}) {
  const items = readiness ? [
    {label:"Finance calculators",status:readiness.capabilities.finance_calculators.status,detail:"Deterministic calculations; no model or provider required.",tab:"calculators" as Tab},
    {label:"FinAI Chat",status:readiness.capabilities.chat.status,detail:"Local model: "+readiness.capabilities.chat.local_model+". Deterministic and retrieval fallback remains available.",tab:"chat" as Tab},
    {label:"Knowledge retrieval",status:readiness.capabilities.knowledge_retrieval.status,detail:readiness.capabilities.knowledge_retrieval.mode,tab:"knowledge" as Tab},
    {label:"Historical OHLCV storage",status:readiness.capabilities.historical_market_data.status,detail:readiness.capabilities.historical_market_data.mode+". User-provided only; no live feed.",tab:"trading" as Tab},
    {label:"Market data",status:readiness.capabilities.market_data.status,detail:"Live data: "+(readiness.capabilities.market_data.live_data?"enabled":"not connected")+".",tab:"trading" as Tab},
    {label:"Trading analysis",status:readiness.capabilities.trading_analysis.status,detail:readiness.capabilities.trading_analysis.synthetic_demo_available?"Requires supplied OHLCV or the labeled synthetic sample; not a live feed.":"Historical data input is unavailable.",tab:"trading" as Tab},
    {label:"Paper trading",status:readiness.capabilities.paper_trading.status,detail:readiness.capabilities.paper_trading.broker_connected?"Broker status is connected.":"Local simulator only; no broker connection.",tab:"paper" as Tab},
    {label:"Broker execution",status:readiness.capabilities.broker_execution.status,detail:"Real-money order execution is disabled.",tab:"paper" as Tab},
    {label:"Hosted model inference",status:readiness.capabilities.hosted_model_inference.status,detail:"No hosted provider is enabled in this configuration.",tab:"models" as Tab},
  ] : [];

  return <section className="overview-page"><div className="hero-panel"><div className="hero-copy"><p className="eyebrow">FINANCE WORKSPACE · KEYLESS MODE</p><h1>Understand your money.<br/>Make better-informed decisions.</h1><p>Explore financial concepts, model scenarios with deterministic calculators and inspect portfolio concentration—without connecting accounts.</p><div className="hero-actions"><button className="primary-button" onClick={()=>setTab("chat")}><MessageCircle size={16}/> Start a conversation</button><button className="secondary-button" onClick={()=>setTab("calculators")}>Open calculators <ArrowRight size={15}/></button></div></div><div className="hero-art"><div className="art-ring ring-one"/><div className="art-ring ring-two"/><div className="art-center"><CircleDollarSign size={38}/></div><div className="art-float float-top"><Activity size={16}/><span>Scenario modeling</span></div><div className="art-float float-bottom"><ShieldCheck size={16}/><span>Transparent calculations</span></div></div></div><div className="stat-grid"><Stat icon={<CheckCircle2 size={17}/>} title="Offline core" detail={apiStatus==="online"?"Core API reachable":"No provider keys required"}/><Stat icon={<Calculator size={17}/>} title="3 calculators" detail="EMI · SIP · Compound interest"/><Stat icon={<Wallet size={17}/>} title="Portfolio tools" detail="Weights · P/L · Concentration"/><Stat icon={<GraduationCap size={17}/>} title="Study library" detail="Concepts & official sources"/></div>
    <section className="readiness-panel">
      <div className="readiness-panel-head">
        <div>
          <p className="eyebrow">LIVE CAPABILITY CHECK</p>
          <h2>What is actually available?</h2>
          <p>These states come from the running backend. API health does not mean every FinAI capability is connected.</p>
        </div>
        <button className="secondary-button" type="button" onClick={() => void onRefreshReadiness()} disabled={readinessBusy}>
          {readinessBusy ? "Checking…" : "Refresh checks"}
        </button>
      </div>
      {readinessCheckedAt && <p className="readiness-checked">Last checked {new Date(readinessCheckedAt).toLocaleTimeString()}</p>}
      {readinessError && <div className="error-banner" role="alert">{readinessError}</div>}
      {!readiness && readinessBusy && <div className="readiness-empty">Checking backend capabilities…</div>}
      {!readiness && readinessError && <div className="readiness-empty">Capability details are unavailable. The core API indicator above is a separate health check.</div>}
      {readiness && <>
        <div className="readiness-core">
          <span className="readiness-core-dot"/>
          <strong>{readiness.status.replaceAll("_"," ")}</strong>
          <span>API process readiness only · {readiness.app_version}</span>
        </div>
        <div className="readiness-grid">
          {items.map(item => {
            const ready = item.status === "READY" || item.status === "DATABASE_PRESENT" || item.status === "SIMULATION_ONLY";
            const disabled = item.status === "DISABLED" || item.status === "NOT_CONFIGURED" || item.status === "DATABASE_MISSING";
            const tone = ready ? "ready" : disabled ? "disabled" : "limited";
            return <button type="button" key={item.label} className="readiness-item" onClick={() => setTab(item.tab)}>
              <span className={"readiness-state " + tone}>{item.status.replaceAll("_"," ")}</span>
              <strong>{item.label}</strong>
              <span>{item.detail}</span>
            </button>;
          })}
        </div>
        <p className="readiness-footnote">{readiness.note}</p>
      </>}
    </section>
    <div className="section-head"><div><p className="eyebrow">QUICK ACCESS</p><h2>Explore the workspace</h2></div><span className="muted">Choose a tool to get started</span></div><div className="quick-grid"><QuickCard icon={<MessageCircle size={18}/>} title="Ask FinAI" description="Offline cards and local retrieval citations for broader finance questions." onClick={()=>setTab("chat")}/><QuickCard icon={<Calculator size={18}/>} title="Financial projections" description="Model loan EMI, recurring investments and compound interest." onClick={()=>setTab("calculators")}/><QuickCard icon={<PieChart size={18}/>} title="Budget planner" description="Analyze monthly spending, cash flow and a savings target." onClick={()=>setTab("budget")}/><QuickCard icon={<Wallet size={18}/>} title="Portfolio analysis" description="Review market value, cost basis, P/L and concentration." onClick={()=>setTab("portfolio")}/><QuickCard icon={<Activity size={18}/>} title="Trading intelligence" description="Screen technical strategies on supplied candles with data/cost gates." onClick={()=>setTab("trading")}/><QuickCard icon={<BarChart3 size={18}/>} title="Options strategy lab" description="Inspect multi-leg payoff, theoretical Greeks and model assumptions." onClick={()=>setTab("options")}/><QuickCard icon={<BookOpen size={18}/>} title="Learn finance" description="Study markets, funds, tax, fixed income and more." onClick={()=>setTab("study")}/><QuickCard icon={<Search size={18}/>} title="Knowledge search" description="Search offline evidence and inspect source links." onClick={()=>setTab("knowledge")}/></div><div className="notice-panel"><ShieldCheck size={17}/><div><strong>Designed for honest offline behavior</strong><p>Live market data, banking actions and hosted AI providers are not enabled. FinAI displays their status instead of generating fake data.</p></div></div></section>;
}
function Stat({icon,title,detail}:{icon:ReactNode;title:string;detail:string}){return <div className="stat-card"><div className="stat-icon">{icon}</div><div><strong>{title}</strong><span>{detail}</span></div></div>}
function QuickCard({icon,title,description,onClick}:{icon:ReactNode;title:string;description:string;onClick:()=>void}){return <button className="quick-card" onClick={onClick}><div className="quick-icon">{icon}</div><div><strong>{title}</strong><p>{description}</p></div><ArrowRight size={16} className="quick-arrow"/></button>}
function Field({label,value,onChange,placeholder,inputType}:{label:string;value:string;onChange:(value:string)=>void;placeholder?:string;inputType?:"number"|"text"}){return <label className="field"><span>{label}</span><input value={value} onChange={e=>onChange(e.target.value)} placeholder={placeholder} type={inputType ?? "number"} min={inputType==="text"?undefined:"0"} step={inputType==="text"?undefined:"any"}/></label>}
function CalculatorResults({calc,result}:{calc:Calc;result:Record<string,unknown>}) {
  const items: Array<[string, string]> = calc==="emi"?[
    ["Monthly EMI",currency(Number(result.monthly_emi))],["Total repayment",currency(Number(result.total_payment))],["Total interest",currency(Number(result.total_interest))],
  ]:calc==="sip"?[
    ["Total invested",currency(Number(result.total_invested))],["Projected value",currency(Number(result.estimated_value))],["Projected profit",currency(Number(result.estimated_profit))],
  ]:[
    ["Future value",currency(Number(result.final_amount))],["Total interest",currency(Number(result.total_interest))],
  ];
  return <div className="result-panel"><p className="eyebrow">CALCULATION RESULT</p><div className="result-grid">{items.map(([label,value])=><div className="result-tile" key={label}><span>{label}</span><strong>{value}</strong></div>)}</div></div>;
}
function PortfolioSummary({data}:{data:Record<string,unknown>}) {
  const valuation=data.valuation as Record<string,unknown>;
  const concentration=data.concentration as Record<string,unknown>;
  const positions=(valuation.positions as Array<Record<string,unknown>>)||[];
  const historical=data.historical_risk as Record<string,unknown>|null;
  const allocation=data.allocation as Record<string,unknown>|undefined;
  const sectorRows=(allocation?.sector_allocation as Array<Record<string,unknown>>)||[];
  const classRows=(allocation?.asset_class_allocation as Array<Record<string,unknown>>)||[];
  const allocationWarnings=(allocation?.warnings as string[])||[];
  return <>{allocation&&<div className="panel portfolio-allocation"><p className="eyebrow">ALLOCATION & DIVERSIFICATION AUDIT</p><h3>Exposure by sector and asset class</h3><div className="result-grid"><div className="result-tile"><span>Sector label coverage</span><strong>{Number(allocation.sector_classification_coverage_percent).toFixed(1)}%</strong></div><div className="result-tile"><span>Asset-class label coverage</span><strong>{Number(allocation.asset_class_classification_coverage_percent).toFixed(1)}%</strong></div><div className="result-tile"><span>Effective sector count</span><strong>{Number(allocation.effective_sector_count).toFixed(2)}</strong></div><div className="result-tile"><span>Effective asset-class count</span><strong>{Number(allocation.effective_asset_class_count).toFixed(2)}</strong></div></div><div className="table-wrap"><table><thead><tr><th>Sector</th><th>Value</th><th>Weight</th><th>Holdings</th></tr></thead><tbody>{sectorRows.map((row,index)=><tr key={String(row.label)+"-"+index}><td>{String(row.label)}</td><td>{currency(Number(row.market_value))}</td><td>{Number(row.weight_percent).toFixed(2)}%</td><td>{Number(row.position_count)}</td></tr>)}</tbody></table></div><div className="table-wrap"><table><thead><tr><th>Asset class</th><th>Value</th><th>Weight</th><th>Holdings</th></tr></thead><tbody>{classRows.map((row,index)=><tr key={String(row.label)+"-"+index}><td>{String(row.label)}</td><td>{currency(Number(row.market_value))}</td><td>{Number(row.weight_percent).toFixed(2)}%</td><td>{Number(row.position_count)}</td></tr>)}</tbody></table></div>{allocationWarnings.map((warning,index)=><p className="disclaimer-text" role="note" key={index}>⚠ {warning}</p>)}<p className="disclaimer-text">{String((allocation.xai as Record<string,unknown>)?.method||"")}. HHI includes Unclassified exposure. Labels are user-supplied, not verified.</p></div>}<div className="panel portfolio-results"><p className="eyebrow">ANALYSIS REPORT</p><div className="result-grid"><div className="result-tile"><span>Market value</span><strong>{currency(Number(valuation.total_market_value))}</strong></div><div className="result-tile"><span>Unrealized P/L</span><strong>{currency(Number(valuation.total_unrealized_pl))}</strong></div><div className="result-tile"><span>Largest position</span><strong>{Number(concentration.largest_position_percent).toFixed(2)}%</strong></div><div className="result-tile"><span>Concentration index</span><strong>{Number(concentration.hhi_concentration_index).toFixed(0)}</strong></div></div><div className="table-wrap"><table><thead><tr><th>Asset</th><th>Value</th><th>Weight</th><th>P/L</th></tr></thead><tbody>{positions.map((p,index)=><tr key={index}><td>{String(p.name)}</td><td>{currency(Number(p.market_value))}</td><td>{Number(p.weight_percent).toFixed(2)}%</td><td>{currency(Number(p.unrealized_pl))}</td></tr>)}</tbody></table></div></div>{historical&&<div className="panel portfolio-historical-risk"><p className="eyebrow">HISTORICAL RISK · SUPPLIED RETURNS</p><h3>Empirical loss measures</h3><div className="result-grid"><div className="result-tile"><span>95% VaR · per period</span><strong>{Number(historical.historical_var_95_percent).toFixed(2)}%</strong></div><div className="result-tile"><span>95% CVaR · per period</span><strong>{Number(historical.historical_cvar_95_percent).toFixed(2)}%</strong></div><div className="result-tile"><span>99% VaR · per period</span><strong>{Number(historical.historical_var_99_percent).toFixed(2)}%</strong></div><div className="result-tile"><span>99% CVaR · per period</span><strong>{Number(historical.historical_cvar_99_percent).toFixed(2)}%</strong></div></div><p className="disclaimer-text">{String(historical.risk_measure_method)}. Tail counts: 95% {String(historical.tail_observations_95)}, 99% {String(historical.tail_observations_99)} of {String(historical.observations)} observations. These are empirical per-period loss measures, not forward-looking predictions.</p>{Boolean(historical.sample_warning)&&<p className="error-banner" role="note">{String(historical.sample_warning)}</p>}</div>}</>;
}

type PaperTradingProps = {
  portfolio: PaperPortfolio | null;
  statistics: PaperStatistics | null;
  control: PaperTradingControl | null;
  onToggleControl: (enabled: boolean) => void;
  onRefresh: () => Promise<void>;
  orders: PaperOrder[];
  form: PaperOrderForm;
  onFormChange: (key:keyof PaperOrderForm,value:string) => void;
  onSubmit: (event:FormEvent) => void;
  onReset: () => void;
  onImportBackup: (file: File) => void;
  notice: string;
  error: string;
  busy: boolean;
};
function PaperTrading({portfolio,statistics,control,onToggleControl,onRefresh,orders,form,onFormChange,onSubmit,onReset,onImportBackup,notice,error,busy}:PaperTradingProps) {
  return <section className="paper-page">
    <div className="page-heading"><div><p className="eyebrow">SIMULATED ORDERS ONLY</p><h1>Paper trading</h1><p className="muted">Practice order flows with a local cash ledger. Entered prices are simulation inputs, never live quotes.</p></div><span className="mode-tag"><Coins size={14}/> Simulation</span></div>
    {notice&&<p className="muted" role="status">{notice}</p>}
    <div className="paper-account-grid">
      <div className="paper-account-card"><span>Cash available</span><strong>{portfolio?currency(Number(portfolio.cash_balance)):"Loading…"}</strong></div>
      <div className="paper-account-card"><span>Simulated equity</span><strong>{portfolio?currency(Number(portfolio.equity)):"Loading…"}</strong></div>
      <div className="paper-account-card"><span>Open position value</span><strong>{portfolio?currency(Number(portfolio.total_market_value)):"Loading…"}</strong></div>
      <div className="paper-account-card"><span>Unrealized P/L</span><strong>{portfolio?currency(Number(portfolio.total_unrealized_pl)):"Loading…"}</strong></div>
    </div>
    {control&&<div className={control.enabled?"paper-control-banner enabled":"paper-control-banner paused"} role="status"><div className="paper-control-copy"><strong>{control.drawdown_guard.status==="TRIGGERED"?"Portfolio drawdown lock is active":control.enabled?"Simulated order entry is enabled":"Simulated order entry is paused"}</strong><p>{control.drawdown_guard.status==="TRIGGERED"?"New BUYs are blocked; only SELLs that reduce existing holdings are allowed.":control.enabled?"New orders can be submitted to the local simulator.":"New simulated orders are blocked. Existing positions and history remain unchanged."}</p>{!control.enabled&&control.reason&&<small>Pause reason: {control.reason}</small>}</div><button type="button" className={control.enabled?"secondary-button":"primary-button"} onClick={()=>onToggleControl(!control.enabled)} disabled={busy || control.drawdown_guard.status==="TRIGGERED"}>{control.drawdown_guard.status==="TRIGGERED"?"Drawdown lock latched":control.enabled?"Pause new orders":"Resume orders"}</button></div>}
    <PaperRiskControls control={control} portfolio={portfolio} busy={busy} onUpdated={onRefresh}/>
    {control&&<p className="disclaimer-text" role="note">Per-order simulation cap: {control.limit_enabled&&control.max_order_notional!==null?currency(Number(control.max_order_notional)):"disabled (unlimited)"} gross notional (buy and sell). Per-symbol cap: {control.position_limit_enabled&&control.max_position_notional!==null?currency(Number(control.max_position_notional)):"disabled (unlimited)"} projected gross holding value after a BUY at the entered fill price. Fees are excluded. Configure FINAI_PAPER_MAX_ORDER_NOTIONAL and FINAI_PAPER_MAX_POSITION_NOTIONAL in the backend environment.</p>}
    <div className="paper-layout">
      <div className="panel"><h2>Place simulated order</h2><form className="position-form" onSubmit={onSubmit}>
        <Field label="Symbol" value={form.symbol} onChange={v=>onFormChange("symbol",v)} inputType="text" placeholder="e.g. NIFTY"/>
        <label className="field"><span>Side</span><select value={form.side} onChange={e=>onFormChange("side",e.target.value as PaperSide)}><option value="BUY">Buy</option><option value="SELL">Sell</option></select></label>
        <Field label="Quantity" value={form.quantity} onChange={v=>onFormChange("quantity",v)}/>
        <Field label="Order price (₹)" value={form.price} onChange={v=>onFormChange("price",v)}/>
        {form.side==="BUY"&&<>
          <Field label="Sector classification (when sector cap is active)" value={form.sector} onChange={v=>onFormChange("sector",v)} inputType="text" placeholder="e.g. Information Technology"/>
          <Field label="Issuer / legal entity (when issuer cap is active)" value={form.issuer} onChange={v=>onFormChange("issuer",v)} inputType="text" placeholder="e.g. ABC Holdings Ltd"/>
        </>}
        <button className="primary-button" type="submit" disabled={busy || !control || (!control.enabled && (form.side==="BUY" || !control.risk_reducing_sells))}>{busy?"Processing…":form.side==="BUY"?"Simulate buy":"Simulate sell"}</button>
      </form>{error&&<div className="error-banner">{error}</div>}<button className="text-button paper-reset" onClick={onReset} disabled={busy}>Reset simulation account</button></div>
      <div className="panel"><div className="panel-title-row"><h2>Positions</h2><span className="muted">{portfolio?.positions.length??0} symbols</span></div>{portfolio?.positions.length? <div className="table-wrap"><table><thead><tr><th>Symbol</th><th>Sector</th><th>Issuer</th><th>Qty</th><th>Avg. cost</th><th>Last simulated price</th><th>Unrealized</th></tr></thead><tbody>{portfolio.positions.map(p=><tr key={p.symbol}><td>{p.symbol}</td><td>{p.sector??"Unclassified"}</td><td>{p.issuer??"Unclassified"}</td><td>{p.quantity}</td><td>{currency(Number(p.average_cost))}</td><td>{currency(Number(p.last_simulated_price))}</td><td>{currency(Number(p.unrealized_pl))}</td></tr>)}</tbody></table></div>:<div className="empty-state"><Wallet size={22}/><p>No paper positions yet</p><span>Simulate a buy order to populate the ledger.</span></div>}</div>
    </div>
    {statistics&&<div className="panel paper-stats-panel">
      <div className="panel-title-row"><h2>Performance statistics</h2><span className="muted">{statistics.order_count} orders · all history</span></div>
      <div className="result-grid">
        <div className="result-tile"><span>Total realized P/L</span><strong>{currency(Number(statistics.total_realized_pl))}</strong></div>
        <div className="result-tile"><span>Fees paid</span><strong>{currency(Number(statistics.total_fees))}</strong></div>
        <div className="result-tile"><span>Sell-order win rate</span><strong>{Number(statistics.win_rate_percent).toFixed(2)}%</strong></div>
        <div className="result-tile"><span>Profit factor</span><strong>{statistics.profit_factor??"—"}</strong></div>
      </div>
      <p className="muted">Net equity return: {currency(Number(statistics.total_return))} ({Number(statistics.total_return_percent).toFixed(2)}%) · Gross turnover: {currency(Number(statistics.gross_turnover))} · {statistics.winning_sells} winning / {statistics.losing_sells} losing sells</p>
      <div className="panel-title-row"><h3>Per-symbol totals</h3></div>
      {statistics.per_symbol.length?<div className="table-wrap"><table><thead><tr><th>Symbol</th><th>Orders</th><th>Open qty</th><th>Buy value</th><th>Sell value</th><th>Fees</th><th>Realized P/L</th></tr></thead><tbody>{statistics.per_symbol.map(item=><tr key={item.symbol}><td>{item.symbol}</td><td>{item.order_count}</td><td>{item.open_quantity}</td><td>{currency(Number(item.gross_buy_value))}</td><td>{currency(Number(item.gross_sell_value))}</td><td>{currency(Number(item.fees))}</td><td>{currency(Number(item.realized_pl))}</td></tr>)}</tbody></table></div>:<div className="empty-state"><Activity size={22}/><p>No completed simulation activity</p></div>}
    </div>}
    <PaperJournalPanel orders={orders} />
    <div className="panel paper-orders-panel"><div className="panel-title-row"><h2>Order history</h2><div style={{display:"flex",alignItems:"center",gap:10}}><span className="muted">Latest {orders.length} fills</span><a className="secondary-button" style={{padding:"6px 9px",textDecoration:"none"}} href={api.paperExportUrl()} download="finai-paper-trading-backup.json">Export backup</a><label className="secondary-button" style={{padding:"6px 9px",cursor:busy?"not-allowed":"pointer"}}><Upload size={14}/> Restore backup<input type="file" accept=".json,application/json" hidden disabled={busy} onChange={event=>{const file=event.currentTarget.files?.[0];if(file)onImportBackup(file);event.currentTarget.value="";}}/></label></div></div>{orders.length? <div className="table-wrap"><table><thead><tr><th>Order</th><th>Symbol</th><th>Side</th><th>Quantity</th><th>Fill</th><th>Fees</th><th>Realized P/L</th></tr></thead><tbody>{orders.map(order=><tr key={order.order_id}><td>#{order.order_id}</td><td>{order.symbol}</td><td><span className={order.side==="BUY"?"side-buy":"side-sell"}>{order.side}</span></td><td>{order.quantity}</td><td>{currency(Number(order.price))}</td><td>{currency(Number(order.fees))}</td><td>{currency(Number(order.realized_pl))}</td></tr>)}</tbody></table></div>:<div className="empty-state"><Activity size={22}/><p>No orders yet</p><span>Your simulated order history will appear here.</span></div>}</div>
    <p className="disclaimer-text">{portfolio?.disclaimer??"Local-only paper trading simulation. No brokerage connection or real money."}</p>
  </section>;
}

