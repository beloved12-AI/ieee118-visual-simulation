from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


def test_network_metadata():
    response = client.get("/api/v1/network")
    assert response.status_code == 200
    data = response.json()
    assert data["buses"] == 118
    assert data["branches"] == 186
    assert data["lines"] + data["transformers"] == 186


def test_power_flow_returns_solver_classification():
    response = client.post("/api/v1/powerflow/run", json={"enforce_q_lims": False})
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "converged"
    assert data["classification"] == "solver-verified runtime result"
    assert len(data["buses"]) == 118
    assert len(data["branches"]) == 186


def test_bus_76_setpoint_is_not_used_as_validation_assertion():
    response = client.post("/api/v1/powerflow/run", json={"enforce_q_lims": False})
    assert response.status_code == 200
    bus_76 = next(bus for bus in response.json()["buses"] if bus["bus"] == 76)
    assert isinstance(bus_76["voltage_pu"], float)
    # Deliberately do not assert 0.943 pu: this is a PV voltage setpoint in
    # the reference case, not independent evidence that the solver is valid.
