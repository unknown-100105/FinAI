import { useEffect, useMemo, useState } from "react";
import { api, type PaperOrder, type PaperJournalEntry, type PaperJournalAttribution } from "../api/client";
import "./PaperJournalPanel.css";

const money = (value: string | number) => new Intl.NumberFormat("en-IN", {
  style: "currency", currency: "INR", maximumFractionDigits: 2
}).format(Number(value));
const strategies = [
  "manual", "trend_following", "momentum", "mean_reversion", "breakout",
  "pairs_statistical_arbitrage", "market_neutral", "hedging", "event_driven",
  "options_multileg", "scalping_research"
];

type Props = { orders: PaperOrder[] };

export default function PaperJournalPanel({orders}: Props) {
  const [entries,setEntries] = useState<PaperJournalEntry[]>([]);
  const [attribution,setAttribution] = useState<PaperJournalAttribution|null>(null);
  const [selectedOrderIds,setSelectedOrderIds] = useState<number[]>([]);
  const [selectedEntryId,setSelectedEntryId] = useState("");
  const [strategyId,setStrategyId] = useState("manual");
  const [setup,setSetup] = useState("");
  const [thesis,setThesis] = useState("");
  const [entryReason,setEntryReason] = useState("");
  const [exitReason,setExitReason] = useState("");
  const [emotion,setEmotion] = useState("");
  const [lesson,setLesson] = useState("");
  const [rating,setRating] = useState("");
  const [tags,setTags] = useState("");
  const [error,setError] = useState("");
  const [notice,setNotice] = useState("");
  const [busy,setBusy] = useState(false);

  async function refresh() {
    const [journal,stats] = await Promise.all([api.paperJournal(200),api.paperAttribution()]);
    setEntries(journal.entries);
    setAttribution(stats);
  }

  useEffect(() => {
    void refresh().catch(err => setError(err instanceof Error ? err.message : "Could not load journal."));
  }, [orders.length, orders[0]?.order_id]);

  const selectedEntry = useMemo(
    () => entries.find(entry => String(entry.journal_id) === selectedEntryId) ?? null,
    [entries,selectedEntryId]
  );
  const linkedElsewhere = useMemo(() => new Set(
    entries.filter(entry => !selectedEntry || entry.journal_id !== selectedEntry.journal_id)
      .flatMap(entry => entry.order_ids)
  ),[entries,selectedEntry]);
  const availableOrders = orders.filter(order => !linkedElsewhere.has(order.order_id)
    && !(selectedEntry?.order_ids.includes(order.order_id) ?? false));
  const selectedOrders = availableOrders.filter(order => selectedOrderIds.includes(order.order_id));
  const selectedSymbol = selectedOrders[0]?.symbol;
  const validGroup = selectedOrders.length > 0
    && selectedOrders.length <= 20
    && selectedOrders.every(order => order.symbol === selectedSymbol)
    && (selectedEntry !== null || selectedOrders.some(order => order.side === "BUY"));
  const canSave = !busy && (selectedEntry ? (selectedOrderIds.length === 0 || validGroup) : validGroup);

  function clearForm() {
    setSelectedEntryId("");
    setSelectedOrderIds([]);
    setStrategyId("manual");
    setSetup(""); setThesis(""); setEntryReason(""); setExitReason("");
    setEmotion(""); setLesson(""); setRating(""); setTags("");
  }

  function chooseEntry(value:string) {
    setSelectedEntryId(value);
    setSelectedOrderIds([]);
    const entry = entries.find(item => String(item.journal_id) === value);
    if (!entry) { clearForm(); return; }
    setStrategyId(entry.strategy_id);
    setSetup(entry.setup); setThesis(entry.thesis); setEntryReason(entry.entry_reason);
    setExitReason(entry.exit_reason); setEmotion(entry.emotional_state);
    setLesson(entry.lesson); setRating(entry.rating === null ? "" : String(entry.rating));
    setTags(entry.tags.join(", "));
  }

  async function save() {
    setError(""); setNotice(""); setBusy(true);
    const payload = {
      strategy_id:strategyId, setup, thesis, entry_reason:entryReason, exit_reason:exitReason,
      emotional_state:emotion, lesson, rating:rating ? Number(rating) : null,
      tags:tags.split(",").map(value=>value.trim()).filter(Boolean)
    };
    try {
      if (selectedEntry) {
        await api.paperJournalUpdate(selectedEntry.journal_id,{
          ...payload,
          ...(selectedOrderIds.length ? {order_ids:selectedOrderIds} : {})
        });
        setNotice("Journal entry updated. Linked fill snapshots and attribution were refreshed.");
      } else {
        await api.paperJournalCreate({...payload,order_ids:selectedOrderIds});
        setNotice("Trade journal entry saved against the selected paper fills.");
      }
      await refresh();
      setSelectedOrderIds([]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save journal entry.");
    } finally {
      setBusy(false);
    }
  }

  const closedEntries = entries.filter(entry => entry.status === "CLOSED");
  return <section className="panel paper-journal-panel">
    <div className="panel-title-row">
      <div><p className="eyebrow">PAPER TRADING · REVIEW LOOP</p><h2>Trade journal & performance attribution</h2></div>
      <a className="secondary-button" href={api.paperJournalExportUrl()} download="finai-paper-journal-backup.json">Export journal</a>
    </div>
    <p className="muted">Group simulated fills into a trade, record the thesis and review, then attribute realized results by strategy, setup, exit reason and tags.</p>
    <div className="pj-summary">
      <div><span>Fully closed trades</span><strong>{attribution?.journaled_trade_count ?? "—"}</strong></div>
      <div><span>Partially closed</span><strong>{attribution?.partially_closed_journal_entry_count ?? "—"}</strong></div>
      <div><span>Journal coverage</span><strong>{attribution ? String(attribution.journal_coverage_percent) + "%" : "—"}</strong></div>
      <div><span>Closed-trade realized P/L</span><strong>{attribution ? money(attribution.journaled_realized_pl) : "—"}</strong></div>
      <div><span>Unlinked sell orders</span><strong>{attribution?.unlinked_sell_order_count ?? "—"}</strong></div>
    </div>
    <div className="pj-editor">
      <div className="pj-editor-heading">
        <h3>{selectedEntry ? "Review " + selectedEntry.symbol + " · entry #" + selectedEntry.journal_id : "Create a trade review"}</h3>
        {selectedEntry && <button type="button" className="text-button" onClick={clearForm}>New entry</button>}
      </div>
      <label className="field"><span>Existing journal entry</span>
        <select value={selectedEntryId} onChange={event=>chooseEntry(event.target.value)}>
          <option value="">Create a new entry</option>
          {entries.map(entry=><option key={entry.journal_id} value={entry.journal_id}>#{entry.journal_id} · {entry.symbol} · {entry.strategy_id} · {entry.status}</option>)}
        </select>
      </label>
      <div className="pj-order-picker">
        <strong>{selectedEntry ? "Attach later fills (optional)" : "Select paper fills for one symbol"}</strong>
        <span className="muted">Only local simulated fills are available. One journal entry cannot mix symbols or reuse an already-linked fill.</span>
        {availableOrders.length ? availableOrders.slice(0,100).map(order=><label className="pj-order-option" key={order.order_id}>
          <input type="checkbox" checked={selectedOrderIds.includes(order.order_id)} onChange={event=>setSelectedOrderIds(current=>event.target.checked?[...current,order.order_id]:current.filter(id=>id!==order.order_id))}/>
          <span>#{order.order_id} · {order.symbol} · {order.side} {order.quantity} @ {money(order.price)}</span>
          <small>{new Date(order.created_at).toLocaleString("en-IN")} · realized {money(order.realized_pl)}</small>
        </label>) : <p className="muted">No unlinked recent fills are available. Place a simulated order first.</p>}
        {selectedOrders.length>0 && <p className="pj-selection">Selected {selectedOrders.length} fill(s) for {selectedSymbol}. {selectedOrders.length>20?"A single save can link at most 20 fills.":selectedOrders.some(order=>order.side==="BUY")?"BUY basis present.":"Add a BUY fill before creating a new trade entry."}</p>}
      </div>
      <div className="pj-fields">
        <label className="field"><span>Strategy</span><select value={strategyId} onChange={event=>setStrategyId(event.target.value)}>{strategies.map(value=><option key={value} value={value}>{value.replaceAll("_"," ")}</option>)}</select></label>
        <label className="field"><span>Setup</span><input value={setup} maxLength={80} onChange={event=>setSetup(event.target.value)} placeholder="e.g. breakout retest"/></label>
        <label className="field"><span>Rating (1–5)</span><select value={rating} onChange={event=>setRating(event.target.value)}><option value="">Not rated</option>{[1,2,3,4,5].map(value=><option key={value} value={value}>{value}</option>)}</select></label>
        <label className="field"><span>Emotional state</span><input value={emotion} maxLength={120} onChange={event=>setEmotion(event.target.value)} placeholder="e.g. calm, rushed, uncertain"/></label>
        <label className="field"><span>Entry reason</span><textarea rows={2} value={entryReason} maxLength={1000} onChange={event=>setEntryReason(event.target.value)}/></label>
        <label className="field"><span>Trade thesis</span><textarea rows={3} value={thesis} maxLength={2000} onChange={event=>setThesis(event.target.value)}/></label>
        <label className="field"><span>Exit reason</span><textarea rows={2} value={exitReason} maxLength={500} onChange={event=>setExitReason(event.target.value)}/></label>
        <label className="field"><span>Lesson / next action</span><textarea rows={2} value={lesson} maxLength={2000} onChange={event=>setLesson(event.target.value)}/></label>
        <label className="field"><span>Tags (comma separated, max 8)</span><input value={tags} onChange={event=>setTags(event.target.value)} placeholder="planned, earnings, risk-control"/></label>
      </div>
      <div className="pj-actions">
        <button type="button" className="primary-button" onClick={save} disabled={!canSave}>{busy?"Saving…":selectedEntry?"Save review / attach fills":"Save trade review"}</button>
        {selectedEntry && <span className="muted">Existing linked fills: {selectedEntry.order_ids.map(id=>"#"+id).join(", ")}</span>}
      </div>
      {error&&<p className="error-banner" role="alert">{error}</p>}
      {notice&&<p className="pj-notice" role="status">{notice}</p>}
    </div>
    <div className="pj-lower-grid">
      <div>
        <h3>Journal history</h3>
        {entries.length ? <div className="table-wrap"><table><thead><tr><th>Trade</th><th>Strategy / setup</th><th>Status</th><th>Realized P/L</th><th>Review</th></tr></thead><tbody>
          {entries.map(entry=><tr key={entry.journal_id}>
            <td><strong>{entry.symbol}</strong><small>#{entry.journal_id} · {entry.order_ids.length} fills</small></td>
            <td>{entry.strategy_id}<small>{entry.setup||"No setup label"}</small></td>
            <td><span className={"pj-status "+entry.status.toLowerCase()}>{entry.status.replaceAll("_"," ")}</span></td>
            <td>{money(entry.total_realized_pl)}</td>
            <td><button type="button" className="text-button" onClick={()=>chooseEntry(String(entry.journal_id))}>Review</button></td>
          </tr>)}
        </tbody></table></div> : <p className="muted">No journal entries yet. Link a BUY fill to start a trade review.</p>}
      </div>
      <div>
        <h3>Strategy attribution</h3>
        {attribution?.by_strategy.length ? <div className="table-wrap"><table><thead><tr><th>Strategy</th><th>Trades</th><th>Win rate</th><th>Net realized</th><th>Profit factor</th></tr></thead><tbody>
          {attribution.by_strategy.map(row=><tr key={row.label}><td>{row.label}</td><td>{row.trade_count}</td><td>{row.win_rate_percent}%</td><td>{money(row.total_realized_pl)}</td><td>{row.profit_factor??"—"}</td></tr>)}
        </tbody></table></div> : <p className="muted">Closed, linked paper trades will appear here. Open trades are excluded from win-rate attribution.</p>}
        {attribution&&<p className="muted">Unlinked realized P/L: {money(attribution.unlinked_realized_pl)}. Journaled closed trades: {closedEntries.length}.</p>}
      </div>
    </div>
    <p className="disclaimer-text">User-entered labels and order grouping drive attribution. Paper fills use simulator average-cost accounting. This is a learning journal, not tax-lot accounting, broker reconciliation or evidence of strategy edge. Export the journal separately from the paper-account backup.</p>
  </section>;
}
