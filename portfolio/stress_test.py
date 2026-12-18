"""Transparent portfolio shock sensitivity. Not a forecast or causal model."""
from __future__ import annotations
from decimal import Decimal, InvalidOperation
from typing import Any

MAX_ASSETS=100
MAX_NAME=80
MAX_SHOCK=Decimal("100")

def _num(v: Any, label: str) -> Decimal:
    try: d=Decimal(str(v))
    except (InvalidOperation,ValueError,TypeError): raise ValueError(f"{label} must be finite.") from None
    if not d.is_finite(): raise ValueError(f"{label} must be finite.")
    return d

def _map(v: dict[str,Any]|None, label: str) -> dict[str,Decimal]:
    out={}
    for key,raw in (v or {}).items():
        if not isinstance(key,str) or not key.strip() or len(key.strip())>MAX_NAME: raise ValueError(f"{label} keys must be non-empty strings up to {MAX_NAME} characters.")
        k=key.strip().casefold()
        if k in out: raise ValueError(f"{label} has duplicate keys ignoring case: {key}.")
        shock=_num(raw,f"{label}[{key}]")
        if shock < -MAX_SHOCK or shock > MAX_SHOCK: raise ValueError(f"{label}[{key}] must be between -100 and 100.")
        out[k]=shock
    return out

def run_stress_test(assets: list[dict[str,Any]], scenario_name: str, market_shock_percent: Any=0,
                   sector_shocks: dict[str,Any]|None=None, asset_class_shocks: dict[str,Any]|None=None,
                   holding_shocks: dict[str,Any]|None=None) -> dict[str,Any]:
    """Apply additive shocks; same-name rows receive the same holding-specific shock."""
    if not isinstance(assets,list) or not assets or len(assets)>MAX_ASSETS: raise ValueError(f"Provide 1 to {MAX_ASSETS} assets.")
    if not isinstance(scenario_name,str) or not scenario_name.strip() or len(scenario_name.strip())>MAX_NAME: raise ValueError(f"scenario_name must be 1 to {MAX_NAME} characters.")
    market=_num(market_shock_percent,"market_shock_percent")
    if market < -MAX_SHOCK or market > MAX_SHOCK: raise ValueError("market_shock_percent must be between -100 and 100.")
    sectors=_map(sector_shocks,"sector_shocks"); classes=_map(asset_class_shocks,"asset_class_shocks"); shocks=_map(holding_shocks,"holding_shocks")
    normalized=[]; names=set(); known_sectors=set(); known_classes=set()
    for i,a in enumerate(assets):
        if not isinstance(a,dict): raise ValueError(f"assets[{i}] must be an object.")
        name=a.get("name")
        if not isinstance(name,str) or not name.strip() or len(name.strip())>MAX_NAME: raise ValueError(f"assets[{i}].name must be 1 to {MAX_NAME} characters.")
        name=name.strip(); nk=name.casefold(); names.add(nk)
        qty=_num(a.get("quantity"),f"assets[{i}].quantity"); price=_num(a.get("current_price"),f"assets[{i}].current_price")
        if qty<0 or price<0: raise ValueError("Quantity and current_price must be non-negative.")
        if qty>Decimal("1000000000") or price>Decimal("1000000000"): raise ValueError("Quantity and current_price must be at most 1,000,000,000.")
        sector=a.get("sector"); cls=a.get("asset_class")
        for key,label in ((sector,"sector"),(cls,"asset_class")):
            if key is not None and (not isinstance(key,str) or len(key.strip())>MAX_NAME): raise ValueError(f"assets[{i}].{label} must be a string up to {MAX_NAME} characters.")
        sector=(sector.strip() or None) if sector is not None else None; cls=(cls.strip() or None) if cls is not None else None
        if sector: known_sectors.add(sector.casefold())
        if cls: known_classes.add(cls.casefold())
        normalized.append({"name":name,"nk":nk,"qty":qty,"price":price,"sector":sector,"class":cls})
    unknown_sectors=set(sectors)-known_sectors; unknown_classes=set(classes)-known_classes; unknown_names=set(shocks)-names
    if unknown_sectors: raise ValueError("sector_shocks contains unknown sector(s): "+", ".join(sorted(unknown_sectors)))
    if unknown_classes: raise ValueError("asset_class_shocks contains unknown asset class(es): "+", ".join(sorted(unknown_classes)))
    if unknown_names: raise ValueError("holding_shocks contains unknown holding(s): "+", ".join(sorted(unknown_names)))
    rows=[]; base_total=Decimal("0"); stress_total=Decimal("0"); losses=Decimal("0"); gains=Decimal("0")
    for a in normalized:
        base=a["qty"]*a["price"]; applied=market
        if a["sector"]: applied+=sectors.get(a["sector"].casefold(),Decimal("0"))
        if a["class"]: applied+=classes.get(a["class"].casefold(),Decimal("0"))
        applied+=shocks.get(a["nk"],Decimal("0")); effective=max(Decimal("-100"),applied)
        stressed=base*(Decimal("1")+effective/Decimal("100")); change=stressed-base
        base_total+=base; stress_total+=stressed
        if change<0: losses+=-change
        elif change>0: gains+=change
        rows.append({"name":a["name"],"sector":a["sector"],"asset_class":a["class"],"baseline_value":round(float(base),2),"applied_shock_percent":round(float(effective),4),"stressed_value":round(float(stressed),2),"change":round(float(change),2)})
    net=stress_total-base_total; pct=net/base_total*100 if base_total>0 else Decimal("0")
    for row in rows:
        loss=max(Decimal("0"),-Decimal(str(row["change"])))
        row["gross_loss_contribution_percent"]=round(float(loss/losses*100),4) if losses>0 else 0.0
    return {"scenario_name":scenario_name.strip(),"market_shock_percent":round(float(market),4),"baseline_total_value":round(float(base_total),2),"stressed_total_value":round(float(stress_total),2),"net_change":round(float(net),2),"net_change_percent":round(float(pct),4),"gross_losses":round(float(losses),2),"gross_gains":round(float(gains),2),"positions":rows,"xai":{"method":"deterministic additive shock sensitivity","calculation":"baseline value × (1 + combined shock / 100)","shock_combination":"market + sector + asset class + holding; additive, not compounded","loss_floor":"-100% per holding","loss_contributions_denominator":"gross position losses before gain offsets","source":"user-entered holdings and scenario shocks","limitations":["Not a forecast, causal model, or systemic-risk prediction.","No covariance, liquidity, volatility, tax, slippage, default, changing weights, or dynamic feedback is modeled.","Holdings without classifications receive only market and holding-specific shocks."]}}
