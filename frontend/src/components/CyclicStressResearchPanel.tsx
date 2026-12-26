import { useEffect, useState, type FormEvent } from "react";
import { Activity, Loader2, ShieldAlert } from "lucide-react";
import { api, type CyclicStressResponse } from "../api/client";
import "./CyclicStressResearchPanel.css";

const SAMPLE = {
  scenario_name: "Bank-payments-retail feedback",
  nodes: [
    { id: "Bank", value: 100000 },
    { id: "Payments", value: 80000 },
    { id: "Retail", value: 120000 }
  ],
  edges: [
    { source: "Bank", target: "Payments", transmission_percent: 50, relation: "credit" },
    { source: "Payments", target: "Retail", transmission_percent: 50, relation: "services" },
    { source: "Retail", target: "Bank", transmission_percent: 20, relation: "settlement feedback" }
  ],
  direct_shocks: { Bank: -40 },
  max_iterations: 500,
  tolerance_percent: 0.000001
};

const fmt = (value: number) => new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 }).format(value);

export default function CyclicStressResearchPanel() {
  const [available, setAvailable] = useState(false);
  const [checked, setChecked] = useState(false);
  const [input, setInput] = useState(JSON.stringify(SAMPLE, null, 2));
  const [result, setResult] = useState<CyclicStressResponse | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let active = true;
    api.systemCapabilities()
      .then(capabilities => {
        if (active) setAvailable(capabilities.research_features.includes("cyclic_stress_propagation"));
      })
      .catch(() => {
        if (active) setAvailable(false);
      })
      .finally(() => {
        if (active) setChecked(true);
      });
    return () => { active = false; };
  }, []);

  async function run(e: FormEvent) {
    e.preventDefault();
    setError("");
    setResult(null);
    let payload: unknown;
    try {
      payload = JSON.parse(input);
      if (!payload || typeof payload !== "object" || Array.isArray(payload)) {
        throw new Error("Request JSON must be an object.");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Invalid JSON input.");
      return;
    }
    setBusy(true);
    try {
      setResult(await api.cyclicStress(payload as Parameters<typeof api.cyclicStress>[0]));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Cyclic stress simulation failed.");
    } finally {
      setBusy(false);
    }
  }

  if (!checked || !available) return null;
  return <section className="cyclic-research-panel panel">
    <div className="cyclic-panel-heading">
      <div>
        <p className="eyebrow">OPT-IN RESEARCH TOOL</p>
        <h2><Activity size={18}/> Cyclic feedback stress</h2>
      </div>
      <span className="mode-tag">Assumed network</span>
    </div>
    <p className="muted">Simulate bounded feedback across a user-defined exposure graph. Values are unitless; graph links and transmission coefficients are assumptions, not discovered dependencies.</p>
    <form onSubmit={run}>
      <label className="cyclic-input-label" htmlFor="cyclic-scenario-json">Scenario JSON</label>
      <textarea id="cyclic-scenario-json" value={input} onChange={e => setInput(e.target.value)} rows={15} spellCheck={false} aria-describedby="cyclic-json-help"/>
      <p id="cyclic-json-help" className="disclaimer-text">Up to 100 nodes and 500 edges. Incoming weights must total 90% or less per node. The solver may return an error if it does not converge.</p>
      <div className="cyclic-actions">
        <button className="primary-button" type="submit" disabled={busy}>{busy?<Loader2 size={15} className="cyclic-spinner"/>:<Activity size={15}/>} {busy?"Simulating…":"Run cyclic stress"}</button>
        <button className="secondary-button" type="button" onClick={()=>{setInput(JSON.stringify(SAMPLE,null,2));setResult(null);setError("");}} disabled={busy}>Reset example</button>
      </div>
    </form>
    {error&&<div className="error-banner" role="alert">{error}</div>}
    {result&&<div className="cyclic-results">
      <div className="cyclic-metrics">
        <div><span>Baseline total</span><strong>{fmt(result.analysis.baseline_total_value)}</strong></div>
        <div><span>Stressed total</span><strong>{fmt(result.analysis.stressed_total_value)}</strong></div>
        <div><span>Net change</span><strong className={result.analysis.net_change<0?"negative":result.analysis.net_change>0?"positive":""}>{fmt(result.analysis.net_change)} ({fmt(result.analysis.net_change_percent)}%)</strong></div>
        <div><span>Iterations / final delta</span><strong>{result.analysis.iterations} / {result.analysis.final_max_delta_percent.toExponential(2)}%</strong></div>
      </div>
      <div className="cyclic-table-wrap"><table className="cyclic-table"><thead><tr><th>Node</th><th>Shock</th><th>Baseline</th><th>Stressed</th><th>Change</th></tr></thead><tbody>{result.analysis.positions.map(row=><tr key={row.id}><td>{row.id}</td><td>{fmt(row.final_shock_percent)}%</td><td>{fmt(row.baseline_value)}</td><td>{fmt(row.stressed_value)}</td><td className={row.change<0?"negative":row.change>0?"positive":""}>{fmt(row.change)}</td></tr>)}</tbody></table></div>
      <div className="cyclic-xai">
        <strong>How this result was calculated</strong>
        <p>{result.analysis.xai.method}. {result.analysis.xai.calculation}</p>
        <p><strong>Convergence condition:</strong> {result.analysis.xai.convergence_condition}</p>
        <ul>{result.analysis.xai.limitations.map((item,index)=><li key={index}>{item}</li>)}</ul>
      </div>
    </div>}
    <div className="cyclic-warning"><ShieldAlert size={16}/><span>{result?.disclaimer??"Research sensitivity only—not a forecast, calibrated systemic-risk model, or investment recommendation."}</span></div>
  </section>;
}
