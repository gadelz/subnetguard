"""Human-readable + JSON report generation."""
from __future__ import annotations

import json

from .detect import Finding, run_all
from .simulate import Scenario


def evaluate(sc: Scenario, findings: list[Finding]) -> dict:
    """Score findings against injected ground truth (for seeded scenarios)."""
    t = sc.ground_truth
    caught = {
        "weight_copy": any(f.kind == "weight_copy" and
                           set(f.actors) & set(t["copycat_validators"]) for f in findings),
        "collusion": any(f.kind == "collusion" and
                         set(f.actors) & set(t["colluding_validators"]) for f in findings),
        "sybil": any(f.kind == "sybil" and
                     set(f.actors) & set(t["sybil_miners"]) for f in findings),
    }
    expected = {
        "weight_copy": bool(t["copycat_validators"]),
        "collusion": bool(t["colluding_validators"]),
        "sybil": bool(t["sybil_miners"]),
    }
    return {"expected": expected, "caught": caught,
            "false_positives": sum(1 for k in expected if caught[k] and not expected[k]),
            "missed": sum(1 for k in expected if expected[k] and not caught[k])}


def report_dict(sc: Scenario) -> dict:
    findings = run_all(sc)
    return {
        "scenario": sc.name,
        "miners": len(sc.miners),
        "validators": len(sc.validators),
        "top_emissions": [
            {"miner": m.uid, "emission_share": round(sc.emissions[m.uid], 4),
             "quality": round(m.quality, 3)}
            for m in sorted(sc.miners, key=lambda m: -sc.emissions[m.uid])[:5]
        ],
        "findings": [
            {"kind": f.kind, "actors": f.actors, "score": f.score, "detail": f.detail}
            for f in findings
        ],
        "ground_truth_check": evaluate(sc, findings),
    }


def render_text(sc: Scenario) -> str:
    r = report_dict(sc)
    lines = [f"SubnetGuard report — scenario '{sc.name}' "
             f"({r['miners']} miners, {r['validators']} validators)", ""]
    lines.append("Top emissions:")
    for e in r["top_emissions"]:
        lines.append(f"  miner {e['miner']:>2}  {e['emission_share']:.2%}  quality {e['quality']}")
    lines.append("")
    if r["findings"]:
        lines.append(f"Findings ({len(r['findings'])}):")
        for f in r["findings"]:
            lines.append(f"  [{f['kind']}] {f['detail']}")
    else:
        lines.append("Findings: none — no gaming pattern detected.")
    gt = r["ground_truth_check"]
    lines.append("")
    lines.append(f"Ground-truth check: expected={gt['expected']} caught={gt['caught']} "
                 f"false_positives={gt['false_positives']} missed={gt['missed']}")
    return "\n".join(lines)


def render_json(sc: Scenario) -> str:
    return json.dumps(report_dict(sc), indent=2)
