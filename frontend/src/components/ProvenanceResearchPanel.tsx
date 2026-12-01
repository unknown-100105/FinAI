import { useEffect, useState, type FormEvent } from "react";
import { ExternalLink, ShieldCheck, Sparkles } from "lucide-react";
import { api, type ProvenanceRankPayload, type ProvenanceRankResponse } from "../api/client";
import "./ProvenanceResearchPanel.css";

function examplePayload(): string {
  const now = new Date();
  const older = new Date(now.getTime() - 90 * 24 * 60 * 60 * 1000);
  return JSON.stringify({
    freshness_window_days: 180,
    records: [
      {
        content: "A diversified portfolio can reduce exposure to individual asset risk.",
        source_uri: "https://example.org/diversification",
        source_title: "Diversification example",
        retrieved_at: now.toISOString(),
        reliability: 0.8,
        evidence_kind: "document"
      },
      {
        content: "A sample reference on long-term investment planning.",
        source_uri: "https://example.org/planning",
        source_title: "Planning example",
        retrieved_at: older.toISOString(),
        reliability: 0.75,
        evidence_kind: "document"
      }
    ]
  }, null, 2);
}

function safeSource(value?: string): string | null {
  if (!value) return null;
  try {
    const parsed = new URL(value);
    return parsed.protocol === "https:" ? parsed.href : null;
  } catch {
    return null;
  }
}

export default function ProvenanceResearchPanel() {
  const [enabled, setEnabled] = useState(false);
  const [checked, setChecked] = useState(false);
  const [payloadText, setPayloadText] = useState(examplePayload);
  const [result, setResult] = useState<ProvenanceRankResponse | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let active = true;
    api.systemCapabilities().then(capabilities => {
      if (active) setEnabled(capabilities.research_features.includes("provenance_ranking"));
    }).catch(() => {
      if (active) setEnabled(false);
    }).finally(() => {
      if (active) setChecked(true);
    });
    return () => { active = false; };
  }, []);

  async function run(event: FormEvent) {
    event.preventDefault();
    if (!enabled || busy) return;
    setError("");
    setResult(null);
    let payload: ProvenanceRankPayload;
    try {
      const parsed: unknown = JSON.parse(payloadText);
      if (!parsed || typeof parsed !== "object" || !Array.isArray((parsed as {records?: unknown}).records)) {
        throw new Error("Payload must contain a records array.");
      }
      payload = parsed as ProvenanceRankPayload;
    } catch {
      setError("Enter valid JSON with a records array before running the experiment.");
      return;
    }
    setBusy(true);
    try {
      setResult(await api.provenanceRank(payload));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Provenance ranking is unavailable.");
    } finally {
      setBusy(false);
    }
  }

  if (!checked || !enabled) return null;

  return <section className="panel provenance-panel">
    <div className="provenance-heading">
      <div>
        <p className="eyebrow">RESEARCH ONLY · FEATURE FLAG ENABLED</p>
        <h2><ShieldCheck size={18}/> Evidence provenance ranking</h2>
        <p className="muted">Compare submitted evidence by assumed reliability and freshness. This experiment does not fetch or fact-check URLs.</p>
      </div>
      <span className="mode-tag"><Sparkles size={13}/> Local heuristic</span>
    </div>
    <form onSubmit={run} className="provenance-form">
      <label className="field">
        <span>Evidence JSON payload</span>
        <textarea value={payloadText} onChange={event=>setPayloadText(event.target.value)} rows={15} maxLength={128*1024} spellCheck={false} className="provenance-json" required/>
      </label>
      <div className="provenance-actions">
        <span className="muted">Maximum 128 KiB · Up to 20 evidence records</span>
        {enabled&&<button className="primary-button" type="submit" disabled={busy||!payloadText.trim()}>{busy?"Ranking…":"Rank evidence"}</button>}
      </div>
    </form>
    {error&&<div className="error-banner">{error}</div>}
    {result&&<div className="provenance-result">
      <div className="provenance-summary">
        <strong>{result.unique_count} unique records</strong>
        <span>{result.duplicates_removed} duplicate records removed</span>
        <span>Freshness window: {result.freshness_window_days} days</span>
      </div>
      {result.ranking.map(item=>{
        const source=safeSource(item.record.source_uri);
        return <article className="provenance-record" key={item.record.evidence_id}>
          <div className="provenance-rank-score"><span>#{item.rank}</span><strong>{item.score.toFixed(6)}</strong></div>
          <div className="provenance-record-body">
            <h3>{item.record.source_title}</h3>
            <p>{item.record.excerpt||"No excerpt supplied."}</p>
            <div className="provenance-record-meta">
              <span>{item.record.evidence_kind}</span>
              <span>Assumed reliability {item.record.reliability.toFixed(2)}</span>
              <span>{item.record.retrieved_at}</span>
              {source&&<a href={source} target="_blank" rel="noopener noreferrer">Source <ExternalLink size={12}/></a>}
            </div>
            <code>{item.record.evidence_id} · SHA-256 {item.record.content_sha256}</code>
          </div>
        </article>;
      })}
      <p className="disclaimer-text">{result.disclaimer}</p>
    </div>}
  </section>;
}
