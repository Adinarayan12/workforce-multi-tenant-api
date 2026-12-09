import uuid
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.database import engine
from app.main import app


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _login(client: TestClient, workspace_code: str, email: str, password: str) -> str:
    res = client.post(
        "/auth/login",
        json={
            "workspace_code": workspace_code,
            "email": email,
            "password": password,
        },
    )
    assert res.status_code == 200, f"Login failed: {res.text}"
    return res.json()["access_token"]


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def two_tenants(client: TestClient):
    suffix = uuid.uuid4().hex[:8]
    created_companies: list[dict] = []

    try:
        # 1. Register Alpha Corp (Admin: Alice)
        alpha_res = client.post(
            "/companies",
            json={
                "name": f"Alpha Corp {suffix}",
                "workspace_code": f"alpha_{suffix}",
                "admin_full_name": "Alice",
                "admin_email": "alice@example.com",
                "admin_password": "alicepassword123",
            },
        )
        assert alpha_res.status_code == 201, alpha_res.text
        alpha_body = alpha_res.json()
        alpha_company = alpha_body.get("company", alpha_body)
        created_companies.append(alpha_company)

        alpha_code = alpha_company["workspace_code"]
        alice_token = _login(client, alpha_code, "alice@example.com", "alicepassword123")

        # 2. Onboard Member (Bob) inside Alpha Corp
        bob_res = client.post(
            "/users",
            headers=_auth_header(alice_token),
            json={
                "full_name": "Bob",
                "email": "bob@example.com",
                "password": "bobpassword123",
                "role": "member",
            },
        )
        assert bob_res.status_code == 201, bob_res.text
        bob_id = bob_res.json()["id"]
        bob_token = _login(client, alpha_code, "bob@example.com", "bobpassword123")

        # 3. Register Beta Labs (Admin: Charlie)
        beta_res = client.post(
            "/companies",
            json={
                "name": f"Beta Labs {suffix}",
                "workspace_code": f"beta_{suffix}",
                "admin_full_name": "Charlie",
                "admin_email": "charlie@example.com",
                "admin_password": "charliepassword123",
            },
        )
        assert beta_res.status_code == 201, beta_res.text
        beta_body = beta_res.json()
        beta_company = beta_body.get("company", beta_body)
        created_companies.append(beta_company)

        beta_code = beta_company["workspace_code"]
        charlie_token = _login(client, beta_code, "charlie@example.com", "charliepassword123")

        yield {
            "alice_headers": _auth_header(alice_token),
            "bob_headers": _auth_header(bob_token),
            "bob_id": bob_id,
            "charlie_headers": _auth_header(charlie_token),
        }
    finally:
        # Drop temporary tenant schemas & delete their public.companies rows
        with engine.begin() as conn:
            for comp in created_companies:
                schema_name = comp["schema_name"]
                ws_code = comp["workspace_code"]
                conn.execute(text(f'DROP SCHEMA IF EXISTS "{schema_name}" CASCADE'))
                conn.execute(
                    text("DELETE FROM public.companies WHERE workspace_code = :code"),
                    {"code": ws_code},
                )