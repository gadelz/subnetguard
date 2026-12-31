"""CLI: python -m subnetguard <scenario|all> [--seed N] [--json] [--serve]"""
from __future__ import annotations

import argparse
import sys

from .report import render_json, render_text
from .simulate import SCENARIOS, build_scenario


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="subnetguard",
                                description="Detect incentive gaming in Bittensor-style subnets (local simulation).")
    p.add_argument("scenario", nargs="?", default="all",
                   choices=SCENARIOS + ["all"], help="seeded scenario to run")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--miners", type=int, default=24)
    p.add_argument("--validators", type=int, default=10)
    p.add_argument("--json", action="store_true", help="emit JSON instead of text")
    p.add_argument("--serve", action="store_true", help="serve web UI on :8765")
    args = p.parse_args(argv)

    if args.serve:
        from .web import serve
        serve(port=8765)
        return 0

    names = SCENARIOS if args.scenario == "all" else [args.scenario]
    for i, name in enumerate(names):
        sc = build_scenario(name, seed=args.seed,
                            n_miners=args.miners, n_validators=args.validators)
        print(render_json(sc) if args.json else render_text(sc))
        if i < len(names) - 1:
            print("\n" + "-" * 64 + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
