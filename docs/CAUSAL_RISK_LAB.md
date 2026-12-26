# Causal Risk Lab

The Causal Risk Lab is a **research-only** workspace for exploring assumed systemic-risk pathways, structural counterfactual scenarios, and graph-discovery baselines using user-supplied data.

## Available in this branch

- Interactive counterfactual scenario workspace with rate, supply, oil, credit and USD/INR shock controls.
- Portfolio allocation profiles, including the current manually entered portfolio.
- A fixed linear structural causal model (SCM) over an explicit, assumed dependency graph.
- Seeded Gaussian / Student-t scenario sampling and tail summaries.
- Caller-supplied sample discovery using a linear NOTEARS baseline and lagged Ridge screening.
- Stability assessment and explicit graph validation APIs.

## Local run

Install the normal FinAI dependencies, including the CPU-only scientific packages in `requirements.txt`, then start the API and frontend as described in [the Windows runbook](CLONE_AND_TEST_WINDOWS.md).

Open **Causal Risk Lab** in the left navigation.

## API

- `GET /api/v1/causal-risk/graph`
- `GET /api/v1/causal-risk/architecture`
- `POST /api/v1/causal-risk/counterfactual`
- `POST /api/v1/causal-risk/discover/notears`
- `POST /api/v1/causal-risk/discover/dynamic`
- `POST /api/v1/causal-risk/discover/graph`
- `POST /api/v1/causal-risk/discover/stability`
- `POST /api/v1/causal-risk/discover/graph/validate`
- `POST /api/v1/causal-risk/tail-scenarios`
- `GET /api/v1/causal-risk/research-status`

The market-proxy discovery path is deliberately not exposed in this integration because the current branch does not have the provider interface expected by the historical research branch. No market prices or correlations are fabricated. Supply a validated sample matrix or an explicit correlation matrix instead.

## Method and validation boundaries

The counterfactual engine uses a fixed, manually specified linear graph and coefficients. It evaluates interventions under that structural assumption; this is **not** evidence that the graph is correctly identified from observational data.

The contemporaneous discovery route uses a compact linear NOTEARS research baseline. The temporal route uses lagged Ridge screening and is **not** the full constrained DYNOTEARS algorithm. Discovery results are candidates for review, not automatic replacements for the default graph.

TGAT and GFlowNet source modules are preserved in the research package, but they are not connected to the default Lab runtime. They are not trained, deployed or used to make a prediction by this integration.

All outputs are hypothetical scenario analysis. They are not causal effects established by empirical identification, calibrated market forecasts, investment advice, trading signals or authorization for live orders. No broker connection or order execution is provided.

## Completion gates

Before describing this as empirically validated, FinAI still needs source lineage and timestamp validation, chronological train/holdout splits, baseline comparisons, graph/confounder review, multi-seed stability analysis, out-of-sample evaluation, independent reproduction and a security review.
