"""N-1 branch outage analysis and transparent heuristic resilience scoring."""
from __future__ import annotations

from copy import deepcopy
from typing import Any

from .case import load_case, solve_case


def run_n1(enforce_q_lims: bool = False) -> dict[str, Any]:
    base = load_case()
    contingencies: list[dict[str, Any]] = []

    candidates = (
        [("line", int(idx)) for idx in base.line.index]
        + [("transformer", int(idx)) for idx in base.trafo.index]
    )
    for branch_type, branch_idx in candidates:
        case = deepcopy(base)
        if branch_type == "line":
            case.line.at[branch_idx, "in_service"] = False
            branch = case.line.loc[branch_idx]
            branch_id = f"line-{branch_idx}"
            from_bus, to_bus = int(branch.from_bus) + 1, int(branch.to_bus) + 1
        else:
            case.trafo.at[branch_idx, "in_service"] = False
            branch = case.trafo.loc[branch_idx]
            branch_id = f"trafo-{branch_idx}"
            from_bus, to_bus = int(branch.hv_bus) + 1, int(branch.lv_bus) + 1

        item: dict[str, Any] = {
            "outage": branch_id,
            "branch_type": branch_type,
            "from_bus": from_bus,
            "to_bus": to_bus,
        }
        try:
            solve_case(case, enforce_q_lims=enforce_q_lims)
            voltages = case.res_bus.loc[case.bus.in_service, "vm_pu"]
            line_overloads = int((case.res_line.loading_percent > 100.0).sum())
            trafo_overloads = int((case.res_trafo.loading_percent > 100.0).sum())
            low_voltage = int((voltages < 0.95).sum())
            high_voltage = int((voltages > 1.05).sum())
            item.update({
                "status": "converged",
                "minimum_voltage_pu": float(voltages.min()),
                "maximum_voltage_pu": float(voltages.max()),
                "low_voltage_bus_count": low_voltage,
                "high_voltage_bus_count": high_voltage,
                "overloaded_line_count": line_overloads,
                "overloaded_transformer_count": trafo_overloads,
                "secure_by_thresholds": (
                    low_voltage == 0 and high_voltage == 0
                    and line_overloads == 0 and trafo_overloads == 0
                ),
            })
        except (RuntimeError, ValueError) as exc:
            item.update({
                "status": "not_converged",
                "error": str(exc),
                "secure_by_thresholds": False,
            })
        contingencies.append(item)

    return {
        "analysis": "single-branch N-1 outage screening",
        "classification": "solver-verified scenario outcomes; threshold-based security flags",
        "assumptions": {
            "one_in_service_branch_outaged_per_case": True,
            "voltage_limits_pu": [0.95, 1.05],
            "overload_limit_percent": 100.0,
            "generator_q_limits_enforced": enforce_q_lims,
        },
        "tested": len(contingencies),
        "converged": sum(x["status"] == "converged" for x in contingencies),
        "secure": sum(x["secure_by_thresholds"] for x in contingencies),
        "contingencies": contingencies,
    }


def resilience_summary(n1_result: dict[str, Any]) -> dict[str, Any]:
    """Return a project-defined heuristic index, not a standards-certified metric."""
    total = n1_result["tested"]
    converged = n1_result["converged"]
    secure = n1_result["secure"]
    convergence_ratio = converged / total if total else 0.0
    secure_ratio = secure / total if total else 0.0
    score = round(100.0 * (0.5 * convergence_ratio + 0.5 * secure_ratio), 2)
    return {
        "metric_name": "N-1 operational resilience screening index",
        "score": score,
        "scale": "0-100",
        "classification": "heuristic project metric; not an IEEE/NERC compliance rating",
        "formula": "100 × (0.5 × converged_contingencies/total + 0.5 × secure_contingencies/total)",
        "contingencies_tested": total,
        "converged_contingencies": converged,
        "secure_contingencies": secure,
        "interpretation": (
            "Measures convergence and threshold-based post-outage security "
            "for the tested single-branch outages only."
        ),
    }
