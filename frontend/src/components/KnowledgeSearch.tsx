import { useState, type FormEvent } from "react";
import { ExternalLink, Search } from "lucide-react";
import { api, type KnowledgeSearchResponse } from "../api/client";
import "./KnowledgeSearch.css";
import ProvenanceResearchPanel from "./ProvenanceResearchPanel";

function safeHttpUrl(value?: string | null): string | null {
  if (!value) return null;
  try {
    const parsed = new URL(value);
    return parsed.protocol === "https:" || parsed.protocol === "http:" ? parsed.href : null;
  } catch {
    return null;
  }
}

export default function KnowledgeSearch() {
  const [query, setQuery] = useState("");
  const [topK, setTopK] = useState("5");
  const [result, setResult] = useState<KnowledgeSearchResponse | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function search(event: FormEvent) {
    event.preventDefault();
    const cleanQuery = query.trim();
    if (cleanQuery.length < 3 || loading) return;
    setError("");
    setResult(null);
    setLoading(true);
    try {
      setResult(await api.knowledgeSearch({ query: cleanQuery, top_k: Number(topK) }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Knowledge search is unavailable.");
    } finally {
      setLoading(false);
    }
  }

  return <section className="knowledge-page">
    <div className="page-heading">
      <div>
        <p className="eyebrow">LOCAL EVIDENCE</p>
        <h1>Knowledge search</h1>
        <p className="muted">Search FinAI's offline finance corpus and inspect retrieval provenance.</p>
      </div>
      <span className="mode-tag"><Search size={14}/> Offline RAG</span>
    </div>
    <div className="panel knowledge-search-panel">
      <form className="knowledge-search-form" onSubmit={search}>
        <label className="field">
          <span>Search question or keywords</span>
          <input value={query} onChange={event=>setQuery(event.target.value)} minLength={3} maxLength={1000} placeholder="e.g. SIP, diversification, loan interest" required/>
        </label>
        <label className="field">
          <span>Evidence count</span>
          <select value={topK} onChange={event=>setTopK(event.target.value)}>
            <option value="3">3 sources</option>
            <option value="5">5 sources</option>
            <option value="8">8 sources</option>
            <option value="10">10 sources</option>
          </select>
        </label>
        <button className="primary-button knowledge-submit" type="submit" disabled={loading||query.trim().length<3}><Search size={15}/>{loading?"Searching…":"Search corpus"}</button>
      </form>
    </div>
    {error&&<div className="error-banner knowledge-error">{error}</div>}
    {result&&<div className="knowledge-results">
      <div className="knowledge-results-summary">
        <span className="mode-tag">{result.retrieval_method}</span>
        <span className="muted">{result.evidence_count} excerpts returned</span>
        <span className="muted">{result.documents.filter(doc=>doc.temporal?.freshness_state==="STALE").length} stale</span>
        <span className="muted">{result.documents.filter(doc=>!doc.temporal||doc.temporal.freshness_state==="UNKNOWN").length} undated</span>
      </div>
      {result.retrieval_warning&&<div className="notice-panel knowledge-warning"><div><strong>Retrieval mode notice</strong><p>{result.retrieval_warning}</p></div></div>}
      {result.documents.length===0?<div className="panel empty-state"><Search size={22}/><p>No evidence found</p><span>Try a different keyword or build/import a larger corpus.</span></div>:<div className="knowledge-result-list">
        {result.documents.map(doc=>{
          const link=safeHttpUrl(doc.url);
          return <article className="panel knowledge-result" key={doc.document_id}>
            <div className="knowledge-meta">{doc.source||"Local corpus"}{doc.date? " · "+doc.date : ""}</div>
            {(()=>{const temporal=doc.temporal;const state=temporal?.freshness_state||"UNKNOWN";const age=temporal?.age_days;return <div className={`knowledge-temporal-meta state-${state.toLowerCase()}`}>
              <span className="knowledge-freshness-pill">{state}</span>
              <span>{age===null||age===undefined?"Age unknown":age<0?`${Math.abs(age).toFixed(0)} days in future`:`${age.toFixed(0)} days old`}</span>
              <span>{temporal?.date_verified?"Date verified":"Corpus date unverified"}</span>
              {temporal?.freshness_score!==null&&temporal?.freshness_score!==undefined&&<span>Heuristic score {temporal.freshness_score.toFixed(3)}</span>}
              {temporal?.warnings?.map((warning,index)=><small key={index}>{warning}</small>)}
            </div>})()}
            <h2>{doc.title||"Retrieved excerpt"}</h2>
            <p>{doc.text}</p>
            <div className="knowledge-result-foot">
              <span>RRF score {Number(doc.fused_score||0).toFixed(5)}</span>
              {link&&<a href={link} target="_blank" rel="noopener noreferrer">Open source <ExternalLink size={13}/></a>}
            </div>
            {doc.provenance&&<div className="knowledge-provenance-meta" aria-label="Retrieved evidence identity">
              <span><strong>Evidence ID</strong> <code>{doc.provenance.evidence_id}</code></span>
              <span title={doc.provenance.content_sha256}><strong>SHA-256</strong> <code>{doc.provenance.content_sha256.slice(0,16)}…</code></span>
              <span><strong>Retrieved</strong> {new Date(doc.provenance.retrieved_at).toLocaleString()}</span>
              <small>Content identity only; external source not independently verified.</small>
            </div>}
          </article>;
        })}
      </div>}
      <p className="disclaimer-text">{result.disclaimer}</p>
    </div>}
    <ProvenanceResearchPanel documents={result?.documents} />
  </section>;
}
