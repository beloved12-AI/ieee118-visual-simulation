# IEEE-118 FastAPI backend

This backend loads the published IEEE 118-bus benchmark through
`pandapower.networks.case118()` and calculates AC power-flow results at runtime.

## Local setup

Use Python 3.11 or 3.12.

```bash
cd backend
python -m venv .venv
# macOS/Linux
source .venv/bin/activate
# Windows PowerShell
# .venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs.

## Endpoints

- `GET /health`
- `GET /api/v1/network`
- `GET /api/v1/buses`
- `GET /api/v1/branches`
- `POST /api/v1/powerflow/run`
- `POST /api/v1/contingency/n-1`
- `POST /api/v1/resilience/assessment`

Power-flow and contingency results are computed by pandapower. N-1 analysis
removes each in-service line and transformer in turn, then attempts a fresh
AC power-flow solution. The resilience score is explicitly a project-defined
heuristic based on convergence and voltage/loading thresholds; it is not an
IEEE or NERC compliance rating.

Reactive-power limit enforcement is configurable. It defaults to false to
keep the base AC power-flow run distinct from a run with generator Q limits
enforced. Compare both modes when validating PV-bus voltage behaviour.

## Deployment

The root `render.yaml` defines a Render web service. Set `CORS_ORIGINS`
to a comma-separated list of exact frontend origins in the hosting dashboard.
