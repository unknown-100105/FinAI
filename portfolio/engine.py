from math import sqrt, ceil, isfinite
from statistics import mean, stdev
from typing import Dict, List, Optional


def _finite_number(value, label: str) -> float:
    """Convert an untrusted numeric input and reject booleans/NaN/infinity."""
    if isinstance(value, bool):
        raise ValueError(f"{label} must be a finite numeric value.")
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        raise ValueError(f"{label} must be a finite numeric value.") from None
    if not isfinite(result):
        raise ValueError(f"{label} must be a finite numeric value.")
    return result


class PortfolioEngine:

    @staticmethod
    def valuation(
        assets: List[Dict],
    ) -> Dict:

        if not assets:
            raise ValueError("Portfolio cannot be empty.")

        total_value = 0.0
        total_cost = 0.0

        positions = []

        for asset in assets:

            name = str(asset["name"])

            quantity = _finite_number(asset["quantity"], f"Quantity for {name}")
            current_price = _finite_number(asset["current_price"], f"Current price for {name}")

            if quantity < 0:
                raise ValueError(
                    f"Quantity cannot be negative for {name}."
                )

            if current_price < 0:
                raise ValueError(
                    f"Current price cannot be negative for {name}."
                )

            market_value = quantity * current_price
            if not isfinite(market_value):
                raise ValueError(f"Market value for {name} exceeds the supported numeric range.")

            cost_basis = asset.get("cost_basis")

            if cost_basis is not None:
                cost_basis = _finite_number(cost_basis, f"Cost basis for {name}")

                if cost_basis < 0:
                    raise ValueError(
                        f"Cost basis cannot be negative for {name}."
                    )

            else:
                cost_basis = market_value

            unrealized_pl = market_value - cost_basis

            total_value += market_value
            total_cost += cost_basis
            if not isfinite(total_value) or not isfinite(total_cost):
                raise ValueError("Portfolio totals exceed the supported numeric range.")

            positions.append({
                "name": name,
                "quantity": quantity,
                "current_price": current_price,
                "market_value": round(market_value, 2),
                "cost_basis": round(cost_basis, 2),
                "unrealized_pl": round(unrealized_pl, 2),
            })

        for position in positions:

            if total_value > 0:
                weight = (
                    position["market_value"]
                    / total_value
                    * 100
                )
            else:
                weight = 0.0

            position["weight_percent"] = round(
                weight,
                2
            )

        total_pl = total_value - total_cost

        return {
            "total_market_value": round(
                total_value,
                2
            ),
            "total_cost_basis": round(
                total_cost,
                2
            ),
            "total_unrealized_pl": round(
                total_pl,
                2
            ),
            "positions": positions,
        }

    @staticmethod
    def concentration(
        valuation: Dict,
    ) -> Dict:

        positions = valuation["positions"]

        weights = [
            position["weight_percent"]
            for position in positions
        ]

        largest_position = (
            max(weights)
            if weights
            else 0.0
        )

        hhi = sum(
            (weight / 100) ** 2
            for weight in weights
        )

        # HHI-like concentration index scaled to 0–10000.
        hhi_score = hhi * 10000

        return {
            "largest_position_percent": round(
                largest_position,
                2
            ),
            "hhi_concentration_index": round(
                hhi_score,
                2
            ),
            "high_concentration_flag": (
                largest_position >= 50
            ),
        }

    @staticmethod
    def annualized_volatility(
        periodic_returns: List[float],
        periods_per_year: int = 252,
    ) -> float:

        if len(periodic_returns) < 2:
            raise ValueError(
                "At least two return observations are required."
            )

        if periods_per_year <= 0:
            raise ValueError(
                "Periods per year must be greater than zero."
            )

        values = [
            _finite_number(value, "Return")
            for value in periodic_returns
        ]

        return round(
            stdev(values)
            * sqrt(periods_per_year)
            * 100,
            4
        )

    @staticmethod
    def sharpe_ratio(
        periodic_returns: List[float],
        risk_free_rate_annual: float = 0.0,
        periods_per_year: int = 252,
    ) -> float:

        if len(periodic_returns) < 2:
            raise ValueError(
                "At least two return observations are required."
            )

        if periods_per_year <= 0:
            raise ValueError(
                "Periods per year must be greater than zero."
            )

        values = [
            _finite_number(value, "Return")
            for value in periodic_returns
        ]
        risk_free_rate_annual = _finite_number(risk_free_rate_annual, "Annual risk-free rate")

        mean_periodic_return = mean(values)

        annualized_return = (
            mean_periodic_return
            * periods_per_year
        )

        annualized_volatility = (
            stdev(values)
            * sqrt(periods_per_year)
        )

        if annualized_volatility == 0:
            raise ValueError(
                "Sharpe ratio cannot be calculated "
                "when volatility is zero."
            )

        excess_return = (
            annualized_return
            - float(risk_free_rate_annual)
        )

        return round(
            excess_return / annualized_volatility,
            4
        )

    @staticmethod
    def maximum_drawdown(
        periodic_returns: List[float],
    ) -> float:

        if not periodic_returns:
            raise ValueError(
                "Return series cannot be empty."
            )

        wealth = 1.0
        peak = 1.0
        maximum_drawdown = 0.0

        for periodic_return in periodic_returns:

            numeric_return = _finite_number(periodic_return, "Return")
            if numeric_return < -1:
                raise ValueError("A periodic return cannot be less than -100 percent.")
            wealth *= (1 + numeric_return)
            if not isfinite(wealth):
                raise ValueError("Return series exceeds the supported numeric range.")

            if wealth > peak:
                peak = wealth

            if peak > 0:
                drawdown = (
                    wealth - peak
                ) / peak

                maximum_drawdown = min(
                    maximum_drawdown,
                    drawdown
                )

        return round(
            abs(maximum_drawdown) * 100,
            4
        )

    @staticmethod
    def historical_var_cvar(
        periodic_returns: List[float],
        confidence_level: float,
    ) -> Dict:
        """Empirical per-period loss VaR/CVaR using nearest-rank convention.

        Loss is the negative of return. CVaR averages losses greater than or equal
        to the VaR threshold, so tied boundary values are included in the tail.
        """
        if len(periodic_returns) < 2:
            raise ValueError("At least two return observations are required.")
        confidence = float(confidence_level)
        if not isfinite(confidence) or not 0.5 <= confidence < 1.0:
            raise ValueError("Confidence level must be finite and between 0.5 and 1.0 (exclusive).")
        losses = []
        for value in periodic_returns:
            try:
                numeric = float(value)
            except (TypeError, ValueError, OverflowError):
                raise ValueError("Returns must be finite numeric values.") from None
            if not isfinite(numeric):
                raise ValueError("Returns must be finite numeric values.")
            losses.append(-numeric)
        losses.sort()
        rank = max(1, min(len(losses), ceil(confidence * len(losses))))
        var_loss = losses[rank - 1]
        tail = [loss for loss in losses if loss >= var_loss]
        cvar_loss = mean(tail)
        return {
            "confidence_level": confidence,
            "var_percent": round(var_loss * 100, 4),
            "cvar_percent": round(cvar_loss * 100, 4),
            "tail_observations": len(tail),
            "observations": len(losses),
            "method": "nearest-rank empirical loss quantile; CVaR is mean loss at or beyond the VaR threshold",
        }

    @staticmethod
    def risk_report(
        assets: List[Dict],
        periodic_returns: Optional[List[float]] = None,
        risk_free_rate_annual: float = 0.0,
        periods_per_year: int = 252,
    ) -> Dict:

        valuation = PortfolioEngine.valuation(
            assets
        )

        concentration = PortfolioEngine.concentration(
            valuation
        )

        report = {
            "valuation": valuation,
            "concentration": concentration,
            "historical_risk": None,
        }

        if periodic_returns is not None:

            volatility = (
                PortfolioEngine.annualized_volatility(
                    periodic_returns,
                    periods_per_year,
                )
            )

            sharpe = PortfolioEngine.sharpe_ratio(
                periodic_returns,
                risk_free_rate_annual,
                periods_per_year,
            )

            drawdown = (
                PortfolioEngine.maximum_drawdown(
                    periodic_returns
                )
            )

            var_95 = PortfolioEngine.historical_var_cvar(periodic_returns, 0.95)
            var_99 = PortfolioEngine.historical_var_cvar(periodic_returns, 0.99)
            sample_warning = (
                "Fewer than 100 observations: 95% tail has at most 5 observations and 99% tail at most 1; estimates are sample-sensitive."
 if len(periodic_returns) < 100 else
                "Fewer than 1,000 observations: 99% tail has at most 10 observations; estimates are sample-sensitive."
 if len(periodic_returns) < 1000 else None
            )
            report["historical_risk"] = {
                "observations": len(periodic_returns),
                "historical_var_95_percent": var_95["var_percent"],
                "historical_cvar_95_percent": var_95["cvar_percent"],
                "historical_var_99_percent": var_99["var_percent"],
                "historical_cvar_99_percent": var_99["cvar_percent"],
                "tail_observations_95": var_95["tail_observations"],
                "tail_observations_99": var_99["tail_observations"],
                "risk_measure_method": var_95["method"],
                "sample_warning": sample_warning,
                "periods_per_year": periods_per_year,
                "annualized_volatility_percent": volatility,
                "sharpe_ratio": sharpe,
                "maximum_drawdown_percent": drawdown,
                "risk_free_rate_annual": (
                    risk_free_rate_annual
                ),
                "source": (
                    "user_supplied_return_series"
                ),
            }

        return report


if __name__ == "__main__":

    engine = PortfolioEngine()

    assets = [
        {
            "name": "Asset_A",
            "quantity": 10,
            "current_price": 5000,
            "cost_basis": 45000,
        },
        {
            "name": "Asset_B",
            "quantity": 20,
            "current_price": 2000,
            "cost_basis": 42000,
        },
        {
            "name": "Asset_C",
            "quantity": 50,
            "current_price": 500,
            "cost_basis": 25000,
        },
    ]

    returns = [
        0.010,
        -0.005,
        0.008,
        -0.012,
        0.006,
        0.004,
        -0.003,
        0.009,
        -0.007,
        0.005,
    ]

    print("=" * 80)
    print("FinAI PORTFOLIO & RISK ENGINE TEST")
    print("=" * 80)

    valuation = engine.valuation(assets)

    print()
    print("VALUATION")
    print(valuation)

    concentration = engine.concentration(
        valuation
    )

    print()
    print("CONCENTRATION")
    print(concentration)

    report = engine.risk_report(
        assets=assets,
        periodic_returns=returns,
        risk_free_rate_annual=0.06,
        periods_per_year=252,
    )

    print()
    print("FULL RISK REPORT")
    print(report)

    print()
    print("PORTFOLIO & RISK ENGINE TEST COMPLETED")
