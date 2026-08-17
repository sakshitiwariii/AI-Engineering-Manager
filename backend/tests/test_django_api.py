import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

User = get_user_model()


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def test_user(db):
    return User.objects.create_user(
        email="testuser@example.com",
        full_name="Test User",
        password="password123",
    )


@pytest.mark.django_db
def test_health_check(api_client):
    response = api_client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.data["status"] in ["healthy", "degraded"]


@pytest.mark.django_db
def test_register_user(api_client):
    payload = {
        "email": "newuser@example.com",
        "full_name": "New User",
        "password": "password123",
    }
    response = api_client.post("/api/v1/auth/register", payload, format="json")
    assert response.status_code == 201
    assert response.data["email"] == "newuser@example.com"


@pytest.mark.django_db
def test_login_user(api_client, test_user):
    payload = {
        "email": "testuser@example.com",
        "password": "password123",
    }
    response = api_client.post("/api/v1/auth/login", payload, format="json")
    assert response.status_code == 200
    assert "access_token" in response.data


@pytest.mark.django_db
def test_project_crud(api_client, test_user):
    api_client.force_authenticate(user=test_user)

    # Create project
    res = api_client.post("/api/v1/projects", {"name": "Demo Project", "description": "Test"}, format="json")
    assert res.status_code == 201
    project_id = res.data["id"]

    # List projects
    res = api_client.get("/api/v1/projects")
    assert res.status_code == 200
    assert res.data["total"] == 1

    # Get project detail
    res = api_client.get(f"/api/v1/projects/{project_id}")
    assert res.status_code == 200
    assert res.data["name"] == "Demo Project"
