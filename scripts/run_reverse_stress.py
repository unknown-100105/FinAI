"""Run the research reverse-stress solver against a JSON scenario file."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from research.portfolio_risk import reverse_stress_test


def main() -> int:
    parser = argparse.ArgumentParser(description="FinAI reverse-stress solver (research-only)")
    parser.add_argument("--input", required=True, help="JSON scenario input file")
    args = parser.parse_args()
    try:
        payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
        result = reverse_stress_test(
            assets=payload["assets"],
            target_loss_percent=payload["target_loss_percent"],
            scenario_name=payload.get("scenario_name", "Reverse stress"),
            sector_shocks=payload.get("sector_shocks"),
            asset_class_shocks=payload.get("asset_class_shocks"),
            holding_shocks=payload.get("holding_shocks"),
            market_shock_bounds=payload.get("market_shock_bounds", [-100, 100]),
        )
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
        print(f"Reverse-stress input/error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
