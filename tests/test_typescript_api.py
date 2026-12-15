from fastapi.testclient import TestClient

from backend.app import app

client = TestClient(app)


def test_analyze_valid_typescript():
    response = client.post(
        "/api/v1/analyze-typescript",
        json={
            "source": """
            interface User {
                id: number;
                email?: string;
            }
            """
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["valid"] is True
    assert data["errors"] == []
    assert data["declarations"][0]["name"] == "User"
    assert data["declarations"][0]["properties"][1]["optional"] is True


def test_analyze_invalid_typescript():
    response = client.post(
        "/api/v1/analyze-typescript",
        json={
            "source": """
            interface User {
                id: number;
                name:
            """
        },
    )

    assert response.status_code == 200
    assert response.json()["valid"] is False
    assert len(response.json()["errors"]) > 0


def test_analyze_missing_source():
    response = client.post(
        "/api/v1/analyze-typescript",
        json={},
    )

    assert response.status_code == 422


def test_analyze_source_exceeding_limit():
    response = client.post(
        "/api/v1/analyze-typescript",
        json={
            "source": "a" * (1024 * 1024 + 1),
        },
    )

    assert response.status_code == 422


def test_compare_typescript_no_breaking_changes():
    response = client.post(
        "/api/v1/compare-typescript",
        json={
            "old_source": "interface User { id: number; }",
            "new_source": "interface User { id: number; name?: string; }",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["valid"] is True
    assert data["breaking"] is False


def test_compare_typescript_detects_breaking_change():
    response = client.post(
        "/api/v1/compare-typescript",
        json={
            "old_source": "interface User { id: number; name: string; }",
            "new_source": "interface User { id: number; }",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["breaking"] is True
    assert data["summary"]["total_breaking_changes"] == 1


def test_compare_typescript_missing_source():
    response = client.post(
        "/api/v1/compare-typescript",
        json={"old_source": "interface User { id: number; }"},
    )

    assert response.status_code == 422


def test_compare_typescript_source_exceeding_limit():
    response = client.post(
        "/api/v1/compare-typescript",
        json={
            "old_source": "interface User { id: number; }",
            "new_source": "a" * (1024 * 1024 + 1),
        },
    )

    assert response.status_code == 422


def test_compare_typescript_response_direction():
    response = client.post(
        "/api/v1/compare-typescript",
        json={
            "old_source": "interface User { email: string; }",
            "new_source": "interface User { email?: string; }",
            "direction": "response",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["direction"] == "response"
    assert data["breaking"] is True
    assert data["breaking_changes"][0]["kind"] == "property_became_optional"


def test_compare_typescript_invalid_direction():
    response = client.post(
        "/api/v1/compare-typescript",
        json={
            "old_source": "interface User { id: number; }",
            "new_source": "interface User { id: number; }",
            "direction": "invalid",
        },
    )

    assert response.status_code == 422
