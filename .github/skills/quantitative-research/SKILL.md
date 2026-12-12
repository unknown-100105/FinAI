---
name: quantitative-research
description: "Use when proposing, evaluating, or researching trading strategies, instruments, signals, statistical relationships, or market hypotheses for FinAI. Covers research design, baselines, econometrics, multiple testing, robustness, and evidence reporting."
---

# Quantitative Research

## Mission

Produce falsifiable, reproducible research. Separate an economically plausible hypothesis from an attractive chart, an in-sample fit, or a backtest result. Treat every strategy and instrument as research until its evidence gates are satisfied.

## Required workflow

1. **Define the question before coding.** State the instrument universe, venue, timeframe, decision horizon, intended use, economic mechanism, expected edge, failure modes, and conditions under which the hypothesis should be rejected.
2. **Inspect the existing implementation first.** Search the relevant code under trading_intelligence/, research/, portfolio/ and finance_engine/. Reuse established calculations and contracts. Do not create a second implementation of an existing indicator, allocator, strategy registry or statistic without a documented reason.
3. **Establish data fitness.** Record source, retrieval method, event time, observation time, timezone, currency, venue, instrument identity, adjustment policy, missingness, duplicates, coverage and known survivorship or selection bias. Never silently replace missing real data with synthetic data.
4. **Write the hypothesis and test plan.** Define the target, features, labels, benchmark, evaluation metric, null hypothesis, calibration window, validation window and untouched holdout before inspecting holdout results. Avoid changing the hypothesis after seeing holdout performance.
5. **Build simple baselines first.** Compare against buy-and-hold where meaningful, cash/no-trade, naive or seasonal-naive forecasts, simple statistical methods and existing deterministic FinAI strategies. A complex method must demonstrate incremental value over a relevant baseline.
6. **Use appropriate inference.** Check sample size, stationarity assumptions, serial dependence, heteroskedasticity, parameter stability, regime changes and uncertainty. Apply a defensible multiple-testing correction when searching many signals, pairs, features or parameter combinations. Report the search universe and correction method.
7. **Test robustness.** Vary reasonable parameters, periods, market regimes, universes, costs and missing-data assumptions. Include negative controls and counterexamples. Prefer pre-registered or frozen specifications over repeated tuning.
8. **Report failures as well as successes.** Include rejected hypotheses, sensitivity, confidence intervals or uncertainty where appropriate, sample counts, data limitations and reproducibility details. Do not promote a strategy based on a single headline metric.

## Financial research rules

- Distinguish a trading strategy from an AI/ML model. Trend following, pairs trading, options spreads and arbitrage are strategy concepts; ARIMA, GARCH, gradient boosting and transformers are model families.
- Do not interpret correlation as causation. Causal claims require a defensible identification strategy, assumptions and counterfactual validation.
- For pairs research, separate calibration from frozen holdout, report hedge-ratio estimation and residual diagnostics, and account for pair-universe multiple testing.
- For derivatives and arbitrage, identify the actual contract/venue context and list missing contract, margin, borrow, funding, settlement, liquidity and execution evidence. A suitability label is not proof that the opportunity is executable.
- Include fees, spread, slippage, financing, taxes, borrow and market impact when material. If they cannot be estimated, label the result gross or illustrative rather than net.
- Do not recommend live deployment, position sizes or orders from research-only evidence.

## Deliverable checklist

A research result should state: question and hypothesis; data provenance and sample; methodology; baselines; calibration/validation/holdout design; metrics and uncertainty; multiple-testing treatment; transaction-cost assumptions; robustness and counterexamples; limitations; reproducibility instructions; and a clear decision of reject, continue research, or eligible for a later review.

## FinAI boundaries

Use the deterministic finance and risk engines for arithmetic and hard controls. Never use an LLM as the source of truth for financial calculations. Do not fabricate datasets, prices, performance, citations or benchmark values. Mark unavailable evidence as unavailable and unmeasured values as not measured. Preserve the literal unresolved identifiers stair, STAI and EPO; do not infer or silently rename them.
