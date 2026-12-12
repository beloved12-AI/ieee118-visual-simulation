from __future__ import annotations

from copy import deepcopy

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..services.case import (
    branch_records, bus_records, load_case, network_summary,
    solution_payload, solve_case,
)
from ..services.contingency import run_n1, resilience_summary

router = APIRouter(prefix="/api/v1", tags=["IEEE-118"])


class PowerFlowRequest(BaseModel):
    enforce_q_lims: bool = Field(
        default=False,
        description="Enforce generator reactive-power limits; may change PV/PQ bus treatment.",
    )


class ContingencyRequest(BaseModel):
    enforce_q_lims: bool = False


@router.get("/network")
def get_network():
    net = load_case()
    return network_summary(net)


@router.get("/buses")
def get_buses():
    return {"count": 118, "buses": bus_records(load_case())}


@router.get("/branches")
def get_branches():
    records = branch_records(load_case())
    return {"count": len(records), "branches": records}


@router.post("/powerflow/run")
def run_power_flow(request: PowerFlowRequest):
    net = load_case()
    try:
        solve_case(net, enforce_q_lims=request.enforce_q_lims)
        return solution_payload(net, request.enforce_q_lims)
    except RuntimeError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/contingency/n-1")
def n1_contingency(request: ContingencyRequest):
    try:
        return run_n1(enforce_q_lims=request.enforce_q_lims)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"N-1 analysis failed: {exc}") from exc


@router.post("/resilience/assessment")
def assess_resilience(request: ContingencyRequest):
    try:
        n1 = run_n1(enforce_q_lims=request.enforce_q_lims)
        return {
            "baseline": {
                "case": "IEEE 118-bus test system",
                "branch_outage_screening": "completed",
            },
            "resilience": resilience_summary(n1),
            "contingency_summary": {
                "tested": n1["tested"],
                "converged": n1["converged"],
                "secure": n1["secure"],
            },
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Resilience assessment failed: {exc}") from exc
