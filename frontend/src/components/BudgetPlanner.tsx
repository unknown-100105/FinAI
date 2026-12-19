import { useState, type FormEvent } from "react";
import { AlertCircle, CheckCircle2, PieChart, RefreshCw } from "lucide-react";
import { api, type BudgetResult } from "../api/client";
import "./BudgetPlanner.css";

const categories = [
  ["housing", "Housing / rent"],
  ["utilities", "Utilities"],
  ["groceries", "Groceries"],
  ["transport", "Transport"],
  ["healthcare", "Healthcare"],
  ["insurance", "Insurance"],
  ["debt_payments", "Debt payments"],
  ["education", "Education"],
  ["entertainment", "Entertainment"],
  ["subscriptions", "Subscriptions"],
  ["other", "Other expenses"],
] as const;

const money = (value: number) => new Intl.NumberFormat("en-IN", {style:"currency",currency:"INR",maximumFractionDigits:2}).format(value);
const percent = (value: number) => `${value.toFixed(2)}%`;

type Expenses = Record<(typeof categories)[number][0], string>;
const emptyExpenses = (): Expenses => Object.fromEntries(categories.map(([key]) => [key, "0"])) as Expenses;

export default function BudgetPlanner() {
  const [income, setIncome] = useState("");
  const [goal, setGoal] = useState("");
  const [expenses, setExpenses] = useState<Expenses>(emptyExpenses);
  const [result, setResult] = useState<BudgetResult | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function analyze(event: FormEvent) {
    event.preventDefault();
    setError("");
    setResult(null);
    const incomeValue = Number(income);
    const goalValue = Number(goal || "0");
    const numericExpenses = Object.fromEntries(categories.map(([key]) => [key, Number(expenses[key] || "0")]));
    if (!Number.isFinite(incomeValue) || incomeValue <= 0 || !Number.isFinite(goalValue) || goalValue < 0 || Object.values(numericExpenses).some(value => !Number.isFinite(value) || value < 0)) {
      setError("Enter a positive monthly income and non-negative, valid amounts in every expense field.");
      return;
    }
    setBusy(true);
    try {
      const response = await api.budget({monthly_income:incomeValue,monthly_savings_goal:goalValue,monthly_expenses:numericExpenses});
      setResult(response.result);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Budget analysis failed. Check that the local API is running.");
    } finally {
      setBusy(false);
    }
  }

  function clear() {
    setIncome("");
    setGoal("");
    setExpenses(emptyExpenses());
    setResult(null);
    setError("");
  }

  return <section className="budget-page">
    <header className="budget-header">
      <div>
        <p className="eyebrow">MONTHLY CASH FLOW · KEYLESS</p>
        <h1>Budget planner</h1>
        <p className="muted">See where your monthly income goes, estimate your surplus and compare an optional savings target.</p>
      </div>
      <span className="budget-tag"><PieChart size={14}/> Local analysis</span>
    </header>
    <form className="budget-form" onSubmit={analyze}>
      <div className="budget-income-grid">
        <label className="budget-field"><span>Net monthly income (₹)</span><input type="number" min="0.01" step="0.01" value={income} onChange={e=>setIncome(e.target.value)} required placeholder="e.g. 65000"/></label>
        <label className="budget-field"><span>Monthly savings goal (₹, optional)</span><input type="number" min="0" step="0.01" value={goal} onChange={e=>setGoal(e.target.value)} placeholder="e.g. 10000"/></label>
      </div>
      <div className="budget-expense-head"><div><h2>Monthly expenses</h2><p>Enter the amounts you actually spend or pay.</p></div><button className="budget-clear" type="button" onClick={clear}><RefreshCw size={14}/> Clear</button></div>
      <div className="budget-expense-grid">{categories.map(([key,label])=><label className="budget-field" key={key}><span>{label} (₹)</span><input type="number" min="0" step="0.01" value={expenses[key]} onChange={e=>setExpenses(current=>({...current,[key]:e.target.value}))}/></label>)}</div>
      <button className="budget-submit" type="submit" disabled={busy}>{busy?"Analyzing…":"Analyze monthly budget"}</button>
    </form>
    {error&&<div className="budget-error"><AlertCircle size={16}/><span>{error}</span></div>}
    {result&&<div className="budget-report">
      <div className="budget-report-title"><div><p className="eyebrow">CASH-FLOW SUMMARY</p><h2>Monthly snapshot</h2></div><span className={result.status==="DEFICIT"?"budget-status deficit":result.status==="BALANCED"?"budget-status balanced":"budget-status surplus"}>{result.status}</span></div>
      <div className="budget-metric-grid">
        <Metric label="Monthly income" value={money(result.monthly_income)}/>
        <Metric label="Total expenses" value={money(result.total_monthly_expenses)}/>
        <Metric label="Monthly balance" value={money(result.monthly_surplus)} note={percent(result.savings_rate_percent)+" of income"}/>
        <Metric label="Savings-goal gap" value={money(result.savings_goal_gap)} note={result.savings_goal_monthly>0?"To your entered goal":"No goal entered"}/>
      </div>
      <div className="budget-category-summary"><div className="budget-summary-card"><span>Essential expenses</span><strong>{money(result.essential_expenses_total)}</strong><small>{percent(result.essential_expense_ratio_percent)} of income</small></div><div className="budget-summary-card"><span>Discretionary expenses</span><strong>{money(result.discretionary_expenses_total)}</strong><small>{percent(result.discretionary_expense_ratio_percent)} of income</small></div><div className="budget-summary-card"><span>Debt-to-income</span><strong>{percent(result.debt_to_income_percent)}</strong><small>Debt payments / income</small></div></div>
      <div className="budget-table-wrap"><table><thead><tr><th>Category</th><th>Type</th><th>Amount</th><th>% of income</th><th>% of expenses</th></tr></thead><tbody>{result.categories.map(item=><tr key={item.key}><td>{item.label}</td><td>{item.classification}</td><td>{money(item.expense)}</td><td>{percent(item.percent_of_income)}</td><td>{percent(item.percent_of_expenses)}</td></tr>)}</tbody></table></div>
      <div className="budget-guidance"><h3><CheckCircle2 size={16}/> Insights</h3><ul>{result.recommendations.map((recommendation,index)=><li key={index}>{recommendation}</li>)}</ul></div>
      <p className="budget-disclaimer">{result.disclaimer}</p>
    </div>}
  </section>;
}

function Metric({label,value,note}:{label:string;value:string;note?:string}) {
  return <div className="budget-metric"><span>{label}</span><strong>{value}</strong>{note&&<small>{note}</small>}</div>;
}
