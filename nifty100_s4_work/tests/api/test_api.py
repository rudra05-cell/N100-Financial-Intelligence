"""tests/api/test_api.py — Sprint 6 API integration tests"""
import sys; sys.path.insert(0,".")
import pytest
from fastapi.testclient import TestClient
from src.api.main import app

@pytest.fixture(scope="module")
def client():
    return TestClient(app)

def test_health_200(client):
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "ok"
    assert "db_row_counts" in data
    assert data["db_row_counts"]["companies"] == 92

def test_companies_returns_92(client):
    r = client.get("/api/v1/companies")
    assert r.status_code == 200
    assert len(r.json()) == 92

def test_company_tcs(client):
    r = client.get("/api/v1/companies/TCS")
    assert r.status_code == 200
    assert r.json()["id"] == "TCS"

def test_company_invalid_404(client):
    r = client.get("/api/v1/companies/INVALID999")
    assert r.status_code == 404

def test_company_lowercase_normalised(client):
    r = client.get("/api/v1/companies/tcs")
    assert r.status_code == 200
    assert r.json()["id"] == "TCS"

def test_pl_tcs_has_data(client):
    r = client.get("/api/v1/companies/TCS/pl")
    assert r.status_code == 200
    data = r.json()
    assert len(data) >= 10

def test_ratios_tcs_10_years(client):
    r = client.get("/api/v1/companies/TCS/ratios")
    assert r.status_code == 200
    assert len(r.json()) >= 10

def test_screener_roe_filter(client):
    r = client.get("/api/v1/screener?min_roe=15")
    assert r.status_code == 200
    data = r.json()
    assert data["count"] >= 10
    for co in data["results"]:
        if co.get("return_on_equity_pct") is not None:
            assert float(co["return_on_equity_pct"]) >= 15

def test_screener_combined_filters(client):
    r = client.get("/api/v1/screener?min_roe=15&max_de=1")
    assert r.status_code == 200
    assert r.json()["count"] >= 5

def test_sectors_returns_10(client):
    r = client.get("/api/v1/sectors")
    assert r.status_code == 200
    assert len(r.json()) >= 10

def test_sector_financials(client):
    r = client.get("/api/v1/sectors/Financials/companies")
    assert r.status_code == 200
    assert r.json()["count"] >= 15

def test_sector_unknown_404(client):
    r = client.get("/api/v1/sectors/UnknownSector999")
    assert r.status_code == 404

def test_peers_it_services(client):
    r = client.get("/api/v1/peers/IT Services")
    assert r.status_code == 200
    assert r.json()["count"] >= 4

def test_peers_unknown_404(client):
    r = client.get("/api/v1/peers/Unknown Group 999")
    assert r.status_code == 404

def test_market_cap_tcs(client):
    r = client.get("/api/v1/market-cap/TCS")
    assert r.status_code == 200
    assert len(r.json()) >= 3

def test_portfolio_stats(client):
    r = client.get("/api/v1/portfolio/stats")
    assert r.status_code == 200
    data = r.json()
    assert data["companies"] == 92
    assert "return_on_equity_pct" in data["metrics"]

def test_documents_tcs(client):
    r = client.get("/api/v1/companies/TCS/documents")
    assert r.status_code == 200
    assert r.json()["count"] >= 5

def test_peer_compare_tcs(client):
    r = client.get("/api/v1/companies/TCS/peers/compare")
    assert r.status_code == 200
