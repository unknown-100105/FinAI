import { useState, type FormEvent } from "react";
import { Activity, Loader2, Target } from "lucide-react";
import { api, type ReverseStressResult } from "../api/client";
import "./ReverseStressPanel.css";

type Asset = { name: string; quantity: number; current_price: number };
export default function ReverseStressPanel({ assets }: { assets: Asset[] }) {
  const [scenario, setScenario] = useState("Target drawdown");
  const [target, setTarget] = useState("25");
  const [lower, setLower] = useState("-100");
  const [upper, setUpper] = useState("100");
  const [result, setResult] = useState<ReverseStressResult | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function solve(event: FormEvent) {
    event.preventDefault();
    setError("");
    setResult(null);
    const loss = Number(target), lo = Number(lower), hi = Number(upper);
    if (!scenario.trim() || scenario.trim().length > 80 || !Number.isFinite(loss) || loss < 0 || loss > 100 ||
        !Number.isFinite(lo) || !Number.isFinite(hi) || lo < -100 || hi > 100 || lo > hi) {
      setError("Provide a scenario name, loss target from 0–100%, and valid market-shock bounds from −100% to +100%.");
      return;
    }
    if (!assets.length) {
      setError("Add portfolio holdings before solving a reverse-stress scenario.");
      return;
    }
    setBusy(true);
    try {
      setResult(await api.reverseStressPortfolio({
        scenario_name: scenario.trim(),
        target_loss_percent: loss,
        assets: assets.map(({ name, quantity, current_price }) => ({ name, quantity, current_price })),
        market_shock_bounds: [lo, hi],
      }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Reverse stress solver failed.");
    } finally {
      setBusy(false);
    }
  }

  return <section className="panel reverse-stress-panel">
    <div className="reverse-stress-heading">
      <div><p className="eyebrow">RESEARCH FEATURE · OPT-IN</p><h2>Reverse stress test</h2></div>
      <Target size={20}/>
    </div>
    <p className="muted">Solve for the market-wide shock that would reach a target portfolio loss, using your entered holdings and fixed shock bounds. This is a sensitivity solver—not a probability, prediction, or causal-risk model.</p>
    <form onSubmit={solve} className="reverse-stress-form">
      <label>Scenario name<input value={scenario} maxLength={80} onChange={e=>setScenario(e.target.value)}/></label>
      <label>Target loss (%)<input type="number" min="0" max="100" step="0.1" value={target} onChange={e=>setTarget(e.target.value)}/></label>
      <div className="reverse-stress-bounds">
        <label>Lower shock bound (%)<input type="number" min="-100" max="100" step="0.1" value={lower} onChange={e=>setLower(e.target.value)}/></label>
        <label>Upper shock bound (%)<input type="number" min="-100" max="100" step="0.1" value={upper} onChange={e=>setUpper(e.target.value)}/></label>
      </div>
      <button type="submit" className="primary-button" disabled={!assets.length||busy}>{busy?<Loader2 size={16}/>:<Activity size={16}/>} {busy?"Solving…":"Solve reverse stress"}</button>
    </form>
    {error&&<div className="error-banner" role="alert">{error}</div>}
    {result&&<div className="reverse-stress-results" role="status">
      <div className="result-grid">
        <div className="result-tile"><span>Required market shock</span><strong>{result.required_market_shock_percent.toFixed(3)}%</strong></div>
        <div className="result-tile"><span>Target loss</span><strong>{result.target_loss_percent.toFixed(3)}%</strong></div>
        <div className="result-tile"><span>Target portfolio value</span><strong>₹{result.target_portfolio_value.toLocaleString("en-IN",{maximumFractionDigits:2})}</strong></div>
        <div className="result-tile"><span>Achieved loss</span><strong>{result.achieved_loss_percent.toFixed(3)}%</strong></div>
      </div>
      <p className="reverse-stress-explain"><strong>Method:</strong> {result.xai.method}. The solution uses the supplied market-shock bounds and holds portfolio composition fixed.</p>
      <p className="reverse-stress-explain">{result.xai.limitations.join(" ")}</p>
    </div>}
    <p className="reverse-stress-disclaimer">Enable this feature on both sides: <code>FINAI_ENABLE_REVERSE_STRESS=1</code> (API) and <code>VITE_ENABLE_REVERSE_STRESS=true</code> (frontend build). The research route is disabled by default.</p>
  </section>;
}
