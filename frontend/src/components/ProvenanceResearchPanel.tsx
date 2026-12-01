import { useEffect, useState, type FormEvent } from "react";
import { ExternalLink, ShieldCheck, Sparkles, Database, Search } from "lucide-react";
import { api, type KnowledgeDocument, type ProvenanceRankPayload, type ProvenanceRankResponse, type ProvenanceStoredListResponse, type ProvenanceStoredDetailResponse, type TemporalCheckPayload, type TemporalCheckResponse } from "../api/client";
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

function temporalExamplePayload(): string {
  const now = new Date();
  const days = (offset: number) => new Date(now.getTime() - offset * 24 * 60 * 60 * 1000).toISOString();
  return JSON.stringify({
    now: now.toISOString(),
    records: [
      {label: "Recent circular", source_uri: "https://example.org/recent", published_at: days(15), valid_from: days(30), valid_until: days(-30), freshness_window_days: 90},
      {label: "Older filing", source_uri: "https://example.org/filing", published_at: days(240), valid_until: days(100), freshness_window_days: 180},
      {label: "Undated policy", source_uri: "https://example.org/policy", valid_from: days(20), valid_until: days(-60)}
    ]
  }, null, 2);
}

function safeSource(value?: string | null): string | null {
  if (!value) return null;
  try {
    const parsed = new URL(value);
    return parsed.protocol === "https:" ? parsed.href : null;
  } catch {
    return null;
  }
}

export default function ProvenanceResearchPanel({documents}: {documents?: KnowledgeDocument[]}) {
  const [enabled, setEnabled] = useState(false);
  const [storeEnabled, setStoreEnabled] = useState(false);
  const [storeBusy, setStoreBusy] = useState(false);
  const [storeMessage, setStoreMessage] = useState("");
  const [storeError, setStoreError] = useState("");
  const [savedQuery, setSavedQuery] = useState("");
  const [savedRecords, setSavedRecords] = useState<ProvenanceStoredListResponse | null>(null);
  const [savedDetail, setSavedDetail] = useState<ProvenanceStoredDetailResponse | null>(null);
  const [checked, setChecked] = useState(false);
  const [payloadText, setPayloadText] = useState(examplePayload);
  const [result, setResult] = useState<ProvenanceRankResponse | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [temporalPayloadText, setTemporalPayloadText] = useState(temporalExamplePayload);
  const [temporalResult, setTemporalResult] = useState<TemporalCheckResponse | null>(null);
  const [temporalError, setTemporalError] = useState("");
  const [temporalBusy, setTemporalBusy] = useState(false);

  useEffect(() => {
    let active = true;
    api.systemCapabilities().then(capabilities => {
      if (active) { setEnabled(capabilities.research_features.includes("provenance_ranking")); setStoreEnabled(capabilities.research_features.includes("provenance_store")); }
    }).catch(() => {
      if (active) setEnabled(false);
    }).finally(() => {
      if (active) setChecked(true);
    });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    if (!documents?.length) return;
    const retrievedAt = new Date().toISOString();
    const records = documents.flatMap(document => {
      const source = safeSource(document.url);
      const content = (document.text || "").trim().slice(0, 5_000);
      if (!source || !content) return [];
      const title = (document.title || document.source || "Retrieved excerpt").trim().slice(0, 200);
      return [{
        content, source_uri: source, source_title: title || "Retrieved excerpt",
        retrieved_at: retrievedAt, reliability: 0.5,
        excerpt: content.slice(0, 2_000), evidence_kind: "document" as const,
      }];
    });
    if (records.length) {
      setPayloadText(JSON.stringify({freshness_window_days: 180, records}, null, 2));
      setStoreMessage(`Prepared ${records.length} retrieved source(s) for local provenance storage. Reliability 0.5 is an uncalibrated assumption.`);
    }
  }, [documents]);

  async function storeEvidence() {
    if (storeBusy) return;
    setStoreError("");
    setStoreMessage("");
    setSavedDetail(null);
    let payload: ProvenanceRankPayload;
    try {
      const parsed: unknown = JSON.parse(payloadText);
      if (!parsed || typeof parsed !== "object" || !Array.isArray((parsed as {records?: unknown}).records)) throw new Error("Invalid payload");
      payload = parsed as ProvenanceRankPayload;
    } catch {
      setStoreError("Enter valid JSON with a records array before storing.");
      return;
    }
    setStoreBusy(true);
    try {
      const result = await api.provenanceStore(payload);
      setStoreMessage(`${result.stored_count} new record(s) saved; ${result.input_count - result.stored_count} duplicate or already saved.`);
      setSavedRecords(await api.provenanceRecords("", 50));
    } catch (err) {
      setStoreError(err instanceof Error ? err.message : "Evidence storage is unavailable.");
    } finally {
      setStoreBusy(false);
    }
  }

  async function browseSaved(event: FormEvent) {
    event.preventDefault();
    setStoreError("");
    setSavedDetail(null);
    try {
      setSavedRecords(await api.provenanceRecords(savedQuery.trim(), 50));
    } catch (err) {
      setStoreError(err instanceof Error ? err.message : "Saved evidence search failed.");
    }
  }

  async function openSavedRecord(evidenceId: string) {
    setStoreError("");
    setSavedDetail(null);
    try {
      setSavedDetail(await api.provenanceRecord(evidenceId));
    } catch (err) {
      setStoreError(err instanceof Error ? err.message : "Could not load evidence record.");
    }
  }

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

  async function checkTemporal(event: FormEvent) {
    event.preventDefault();
    if (!enabled || temporalBusy) return;
    setTemporalError("");
    setTemporalResult(null);
    let payload: TemporalCheckPayload;
    try {
      const parsed: unknown = JSON.parse(temporalPayloadText);
      if (!parsed || typeof parsed !== "object" || !Array.isArray((parsed as {records?: unknown}).records)) throw new Error("Invalid payload");
      payload = parsed as TemporalCheckPayload;
    } catch {
      setTemporalError("Enter valid JSON with a records array.");
      return;
    }
    setTemporalBusy(true);
    try {
      setTemporalResult(await api.provenanceTemporalCheck(payload));
    } catch (err) {
      setTemporalError(err instanceof Error ? err.message : "Temporal evidence assessment failed.");
    } finally {
      setTemporalBusy(false);
    }
  }

  if (!checked || (!enabled && !storeEnabled)) return null;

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
        {storeEnabled&&<button className="secondary-button" type="button" onClick={storeEvidence} disabled={storeBusy||!payloadText.trim()}><Database size={14}/>{storeBusy?"Saving…":"Save to local ledger"}</button>}
      </div>
    </form>
    {enabled&&<section className="saved-provenance temporal-check">
      <div className="saved-provenance-heading">
        <div><h3><ShieldCheck size={16}/> Temporal evidence assessment</h3><p className="muted">Publication age and explicit validity are evaluated separately. Retrieval time is not treated as publication time.</p></div>
        <span className="mode-tag">Keyless · Local heuristic</span>
      </div>
      <form className="provenance-form" onSubmit={checkTemporal}>
        <label className="field"><span>Temporal evidence JSON</span>
          <textarea value={temporalPayloadText} onChange={event=>setTemporalPayloadText(event.target.value)} rows={8} maxLength={128*1024} spellCheck={false} className="provenance-json" required/>
        </label>
        <div className="provenance-actions"><span className="muted">Maximum 128 KiB · Up to 20 records</span><button className="primary-button" type="submit" disabled={temporalBusy||!temporalPayloadText.trim()}>{temporalBusy?"Assessing…":"Assess temporal evidence"}</button></div>
      </form>
      {temporalError&&<div className="error-banner">{temporalError}</div>}
      {temporalResult&&<div className="provenance-result">
        <div className="provenance-summary"><strong>{temporalResult.count} records assessed</strong><span>As of {temporalResult.as_of}</span><span>{temporalResult.method}</span></div>
        {temporalResult.results.map(item=>{
          const source=safeSource(item.source_uri);
          return <article className="provenance-record" key={item.label+item.as_of}>
            <div className="provenance-rank-score"><span>Freshness</span><strong>{item.freshness_score===null?"—":item.freshness_score.toFixed(3)}</strong></div>
            <div className="provenance-record-body">
              <h3>{item.label}</h3>
              <div className="provenance-record-meta"><span className="mode-tag">{item.freshness_state}</span><span className="mode-tag">{item.validity_state}</span><span>{item.published_at?"Published "+item.published_at:"Publication date unknown"}</span><span>{item.age_days===null?"Age unknown":item.age_days.toFixed(2)+" days old"}</span>{source&&<a href={source} target="_blank" rel="noopener noreferrer">Source <ExternalLink size={12}/></a>}</div>
              {item.warnings.length>0&&<ul>{item.warnings.map((warning,index)=><li key={index}>{warning}</li>)}</ul>}
            </div>
          </article>;
        })}
        <p className="disclaimer-text">{temporalResult.disclaimer}</p>
      </div>}
    </section>}
    {error&&<div className="error-banner">{error}</div>}{storeMessage&&<div className="notice-panel provenance-notice">{storeMessage}</div>}{storeError&&<div className="error-banner">{storeError}</div>}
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
{storeEnabled&&<section className="saved-provenance">
      <div className="saved-provenance-heading">
        <div><h3><Database size={16}/> Local evidence ledger</h3><p className="muted">Saved records persist across restarts in a local SQLite file. Search stored content and inspect the original submitted text.</p></div>
        <span className="mode-tag">Plaintext · Local disk</span>
      </div>
      <form className="saved-provenance-search" onSubmit={browseSaved}>
        <input value={savedQuery} onChange={event=>setSavedQuery(event.target.value)} placeholder="Search saved evidence" maxLength={200} aria-label="Search saved evidence"/>
        <button className="secondary-button" type="submit"><Search size={14}/>Search saved</button>
        <button className="secondary-button" type="button" onClick={()=>{setSavedQuery("");setStoreError("");api.provenanceRecords("",50).then(setSavedRecords).catch(err=>setStoreError(err instanceof Error?err.message:"Saved evidence search failed."));}}>Show latest</button>
      </form>
      {savedRecords&&<div className="saved-provenance-list">
        <div className="provenance-summary"><strong>{savedRecords.count} record(s)</strong><span>Query: {savedRecords.query||"latest"}</span><span>Top 50 maximum</span></div>
        {savedRecords.records.length===0?<p className="muted">No saved evidence matched.</p>:savedRecords.records.map(item=><button className="saved-provenance-item" type="button" key={item.record.evidence_id} onClick={()=>openSavedRecord(item.record.evidence_id)}>
          <span><strong>{item.record.source_title}</strong><small>{item.record.evidence_kind} · {item.record.retrieved_at}</small></span><span className="saved-provenance-score">{item.score.toFixed(5)}<small>score</small></span>
        </button>)}
      </div>}
      {savedDetail&&<article className="saved-provenance-detail">
        <h4>{savedDetail.record.source_title}</h4>
        <div className="provenance-record-meta"><span>{savedDetail.record.evidence_kind}</span><span>Freshness score {savedDetail.freshness_score.toFixed(6)}</span><span>SHA-256 {savedDetail.record.content_sha256}</span>{safeSource(savedDetail.record.source_uri)&&<a href={safeSource(savedDetail.record.source_uri) as string} target="_blank" rel="noopener noreferrer">Source <ExternalLink size={12}/></a>}</div>
        <pre>{savedDetail.content}</pre>
        <p className="disclaimer-text">{savedDetail.disclaimer}</p>
      </article>}
    </section>}
  </section>;
}
