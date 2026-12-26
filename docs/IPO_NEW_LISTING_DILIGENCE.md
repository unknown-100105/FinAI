# IPO / new-listing diligence endpoint

POST /api/v1/trading-intelligence/ipo/diligence provides a deterministic prospectus-review checklist, separate from secondary-market equity signals. It does not reinterpret the unresolved user acronym “EPO”.

The disclosure_coverage_percent field measures required-field completeness only, not issuer quality, valuation, expected listing return or probability. Supplied fields are marked USER_SUPPLIED_UNVERIFIED and must be verified against the filed prospectus and audited statements. Missing fields produce INSUFFICIENT_DATA. Negative growth, negative EBITDA margin, high debt/equity, short promoter lock-up and low fresh-issue share are surfaced as review flags, not automatic investment decisions.

The endpoint always returns trading_decision=NO_TRADE, live_market_data=false and broker_execution=false. Exchange-specific allotment, listing, lot, settlement and tax rules remain external metadata requirements. No filing parser, feed or broker integration is implied.
