import uuid
import pytest
import httpx
from main import app


@pytest.fixture
async def client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.mark.asyncio
async def test_health_check(client: httpx.AsyncClient):
    response = await client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] in ["ok", "degraded"]
    assert data["service"] == "ai-engineering-manager-fastapi"


@pytest.mark.asyncio
async def test_auth_and_project_flow(client: httpx.AsyncClient):
    random_suffix = uuid.uuid4().hex[:6]
    email = f"user_{random_suffix}@example.com"
    password = "secretPassword123"
    full_name = "FastAPI Tester"

    # 1. Register
    reg_resp = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "full_name": full_name},
    )
    assert reg_resp.status_code == 201
    user_data = reg_resp.json()
    assert user_data["email"] == email
    assert user_data["full_name"] == full_name
    assert "id" in user_data

    # 2. Login
    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login_resp.status_code == 200
    token_data = login_resp.json()
    assert "access_token" in token_data
    token = token_data["access_token"]
    auth_headers = {"Authorization": f"Bearer {token}"}

    # 3. Get /me
    me_resp = await client.get("/api/v1/auth/me", headers=auth_headers)
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == email

    # 4. Create Project
    proj_resp = await client.post(
        "/api/v1/projects",
        json={"name": "FastAPI Test Project", "description": "Testing FastAPI"},
        headers=auth_headers,
    )
    assert proj_resp.status_code == 201
    project = proj_resp.json()
    assert project["name"] == "FastAPI Test Project"
    project_id = project["id"]

    # 5. List Projects
    list_resp = await client.get("/api/v1/projects", headers=auth_headers)
    assert list_resp.status_code == 200
    projects_list = list_resp.json()
    assert projects_list["total"] >= 1
    assert any(p["id"] == project_id for p in projects_list["items"])

    # 6. Get Project Detail
    detail_resp = await client.get(f"/api/v1/projects/{project_id}", headers=auth_headers)
    assert detail_resp.status_code == 200
    assert detail_resp.json()["id"] == project_id

    # 7. List Reports
    reports_resp = await client.get("/api/v1/reports", headers=auth_headers)
    assert reports_resp.status_code == 200
    assert "items" in reports_resp.json()


@pytest.mark.asyncio
async def test_auth_validation_errors(client: httpx.AsyncClient):
    # Short password validation
    resp = await client.post(
        "/api/v1/auth/register",
        json={"email": "badpass@example.com", "password": "123", "full_name": "Bad Pass"},
    )
    assert resp.status_code == 422  # Pydantic validation error

    # Invalid login
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "nonexistent@example.com", "password": "wrongpassword"},
    )
    assert resp.status_code == 401

