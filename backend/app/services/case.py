"""IEEE 118-bus case loading and power-flow helpers.

The network is loaded from pandapower's published IEEE 118-bus test case.
All result values returned by this service are calculated at runtime.
"""
from __future__ import annotations

from typing import Any

import pandapower as pp
import pandapower.networks as pn
from pandapower.powerflow import LoadflowNotConverged


def load_case() -> pp.pandapowerNet:
    """Return a fresh IEEE-118 network for an isolated simulation."""
    net = pn.case118()
    if len(net.bus) != 118:
        raise RuntimeError(f"Expected 118 buses, found {len(net.bus)}")
    if len(net.line) + len(net.trafo) != 186:
        raise RuntimeError(
            "Unexpected IEEE-118 branch count: "
            f"{len(net.line)} lines + {len(net.trafo)} transformers"
        )
    return net


def solve_case(net: pp.pandapowerNet, enforce_q_lims: bool = False) -> None:
    """Run Newton-Raphson AC power flow in-place."""
    try:
        pp.runpp(
            net,
            algorithm="nr",
            init="flat",
            calculate_voltage_angles=True,
            enforce_q_lims=enforce_q_lims,
            max_iteration=30,
            tolerance_mva=1e-8,
            numba=False,
        )
    except LoadflowNotConverged as exc:
        raise RuntimeError("AC power flow did not converge") from exc
    if not bool(net.converged):
        raise RuntimeError("AC power flow did not converge")


def _bus_id(index: Any) -> int:
    """pandapower case118 uses zero-based row indices for bus numbering."""
    return int(index) + 1


def network_summary(net: pp.pandapowerNet) -> dict[str, Any]:
    return {
        "case": "IEEE 118-bus test system",
        "source": "pandapower.networks.case118",
        "source_classification": "published benchmark case; solver output calculated at runtime",
        "base_mva": float(net.sn_mva),
        "buses": int(len(net.bus)),
        "lines": int(len(net.line)),
        "transformers": int(len(net.trafo)),
        "branches": int(len(net.line) + len(net.trafo)),
        "generators": int(len(net.gen) + len(net.ext_grid)),
        "loads": int(len(net.load)),
        "slack_buses": int(len(net.ext_grid)),
    }


def bus_records(net: pp.pandapowerNet, solved: bool = False) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for idx, row in net.bus.iterrows():
        item: dict[str, Any] = {
            "bus": _bus_id(idx),
            "name": str(row.get("name", f"Bus {_bus_id(idx)}")),
            "base_kv": float(row.vn_kv),
            "in_service": bool(row.in_service),
        }
        if solved and idx in net.res_bus.index:
            result = net.res_bus.loc[idx]
            item.update({
                "voltage_pu": float(result.vm_pu),
                "angle_deg": float(result.va_degree),
            })
        records.append(item)
    return records


def branch_records(net: pp.pandapowerNet, solved: bool = False) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for idx, row in net.line.iterrows():
        item: dict[str, Any] = {
            "branch_id": f"line-{int(idx)}",
            "branch_type": "line",
            "from_bus": _bus_id(row.from_bus),
            "to_bus": _bus_id(row.to_bus),
            "in_service": bool(row.in_service),
            "max_loading_percent": float(row.max_loading_percent),
        }
        if solved and idx in net.res_line.index:
            result = net.res_line.loc[idx]
            item.update({
                "p_from_mw": float(result.p_from_mw),
                "q_from_mvar": float(result.q_from_mvar),
                "p_to_mw": float(result.p_to_mw),
                "q_to_mvar": float(result.q_to_mvar),
                "loading_percent": float(result.loading_percent),
                "loss_mw": float(result.pl_mw),
            })
        records.append(item)

    for idx, row in net.trafo.iterrows():
        item = {
            "branch_id": f"trafo-{int(idx)}",
            "branch_type": "transformer",
            "from_bus": _bus_id(row.hv_bus),
            "to_bus": _bus_id(row.lv_bus),
            "in_service": bool(row.in_service),
            "max_loading_percent": float(row.max_loading_percent),
        }
        if solved and idx in net.res_trafo.index:
            result = net.res_trafo.loc[idx]
            item.update({
                "p_from_mw": float(result.p_hv_mw),
                "q_from_mvar": float(result.q_hv_mvar),
                "p_to_mw": float(result.p_lv_mw),
                "q_to_mvar": float(result.q_lv_mvar),
                "loading_percent": float(result.loading_percent),
                "loss_mw": float(result.pl_mw),
            })
        records.append(item)
    return records


def solution_payload(net: pp.pandapowerNet, enforce_q_lims: bool) -> dict[str, Any]:
    buses = bus_records(net, solved=True)
    branches = branch_records(net, solved=True)
    voltages = [b["voltage_pu"] for b in buses if b["in_service"]]
    line_losses = float(net.res_line.pl_mw.sum()) if len(net.res_line) else 0.0
    trafo_losses = float(net.res_trafo.pl_mw.sum()) if len(net.res_trafo) else 0.0
    generation_mw = float(net.res_gen.p_mw.sum()) + float(net.res_ext_grid.p_mw.sum())
    demand_mw = float(net.res_load.p_mw.sum()) if len(net.res_load) else 0.0
    return {
        "status": "converged",
        "solver": "pandapower Newton-Raphson AC power flow",
        "case_source": "pandapower.networks.case118",
        "classification": "solver-verified runtime result",
        "assumptions": {
            "enforce_generator_q_limits": enforce_q_lims,
            "voltage_limits_pu": [0.95, 1.05],
            "branch_overload_threshold_percent": 100.0,
        },
        "iterations": int(net._ppc.get("iterations", 0)),
        "system": {
            **network_summary(net),
            "generation_mw": generation_mw,
            "demand_mw": demand_mw,
            "real_losses_mw": line_losses + trafo_losses,
            "minimum_voltage_pu": min(voltages),
            "maximum_voltage_pu": max(voltages),
            "minimum_voltage_bus": min(
                (b for b in buses if b["in_service"]),
                key=lambda b: b["voltage_pu"],
            )["bus"],
        },
        "buses": buses,
        "branches": branches,
    }
