# Portfolio stress sensitivity

`POST /api/v1/portfolio/stress-test` applies user-defined shocks to manual
holdings. This is sensitivity analysis—not a forecast, VaR, causal model, systemic
risk prediction, or investment recommendation.

Example:
```json
{
  "scenario_name":"Market drawdown",
  "assets":[
    {"name":"NIFTY ETF","quantity":10,"current_price":200,"sector":"Index","asset_class":"Equity"},
    {"name":"Gold ETF","quantity":5,"current_price":100,"sector":"Gold","asset_class":"Commodity"}
  ],
  "market_shock_percent":-15,
  "sector_shocks":{"Index":-5},
  "asset_class_shocks":{"Commodity":3},
  "holding_shocks":{"NIFTY ETF":-2}
}
```

Each layer accepts -100% to +100%. Shocks are added (not compounded): market +
sector + class + holding. Combined losses are floored at -100% per holding; gains
are not capped. Names and classifications match case-insensitively and must refer
to supplied holdings. Duplicate holdings are allowed; a holding-specific shock is
applied to all rows with that name.

The response includes baseline/stressed totals, net change, gross losses/gains,
position changes, gross-loss contribution shares and an XAI assumptions block.

Limitations: no covariance, liquidity, volatility, tax, slippage, default,
changing weights, time dynamics, or contagion is modeled. The frontend currently
offers market-wide and per-holding shocks; the API supports sector and asset-class
shocks for clients with classifications.
