from fastapi.testclient import TestClient

from backend.app import app
from backend.routes import ai as ai_route
from backend.services.groq_service import GroqAPIError


client = TestClient(app)


VALID_REQUEST = {
    "backend_diff": "- name: string\n+ full_name: string",
    "frontend_code": "interface User { name: string; }",
}


MOCK_RESULT = {
    "model": "openai/gpt-oss-20b",
    "explanation": "The API property was renamed.",
    "impact": "Frontend code using name may break.",
    "suggested_fix": "Update frontend references to full_name.",
    "fixed_code": "interface User { full_name: string; }",
    "validation": {
        "valid": True,
        "errors": [],
        "declarations": [],
    },
    "note": "Review and test suggested code before using it.",
}


def test_ai_analysis_success(monkeypatch):
    async def mock_analysis(backend_diff, frontend_code):
        assert backend_diff == VALID_REQUEST["backend_diff"]
        assert frontend_code == VALID_REQUEST["frontend_code"]
        return MOCK_RESULT

    monkeypatch.setattr(
        ai_route,
        "generate_ai_analysis",
        mock_analysis,
    )

    response = client.post(
        "/api/v1/ai/analyze",
        json=VALID_REQUEST,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["model"] == "openai/gpt-oss-20b"
    assert data["explanation"] == MOCK_RESULT["explanation"]
    assert data["validation"]["valid"] is True


def test_ai_analysis_missing_fields():
    response = client.post(
        "/api/v1/ai/analyze",
        json={"backend_diff": "some change"},
    )

    assert response.status_code == 422


def test_ai_analysis_empty_fields():
    response = client.post(
        "/api/v1/ai/analyze",
        json={
            "backend_diff": "",
            "frontend_code": "",
        },
    )

    assert response.status_code == 422


def test_ai_analysis_input_exceeding_limit():
    response = client.post(
        "/api/v1/ai/analyze",
        json={
            "backend_diff": "a" * 500_001,
            "frontend_code": "interface User {}",
        },
    )

    assert response.status_code == 422


def test_ai_analysis_rate_limit(monkeypatch):
    async def mock_analysis(*args, **kwargs):
        raise GroqAPIError(429)

    monkeypatch.setattr(
        ai_route,
        "generate_ai_analysis",
        mock_analysis,
    )

    response = client.post(
        "/api/v1/ai/analyze",
        json=VALID_REQUEST,
    )

    assert response.status_code == 429


def test_ai_analysis_provider_error(monkeypatch):
    async def mock_analysis(*args, **kwargs):
        raise GroqAPIError(500)

    monkeypatch.setattr(
        ai_route,
        "generate_ai_analysis",
        mock_analysis,
    )

    response = client.post(
        "/api/v1/ai/analyze",
        json=VALID_REQUEST,
    )

    assert response.status_code == 502


def test_ai_analysis_missing_configuration(monkeypatch):
    async def mock_analysis(*args, **kwargs):
        raise RuntimeError("GROQ_API_KEY is not configured.")

    monkeypatch.setattr(
        ai_route,
        "generate_ai_analysis",
        mock_analysis,
    )

    response = client.post(
        "/api/v1/ai/analyze",
        json=VALID_REQUEST,
    )

    assert response.status_code == 503


def test_ai_analysis_accepts_maximum_field_lengths(monkeypatch):
    async def mock_analysis(backend_diff, frontend_code):
        assert len(backend_diff) == 500_000
        assert len(frontend_code) == 500_000
        return MOCK_RESULT

    monkeypatch.setattr(ai_route, "generate_ai_analysis", mock_analysis)

    response = client.post(
        "/api/v1/ai/analyze",
        json={
            "backend_diff": "a" * 500_000,
            "frontend_code": "b" * 500_000,
        },
    )

    assert response.status_code == 200


def test_ai_analysis_rejects_oversized_frontend_code():
    response = client.post(
        "/api/v1/ai/analyze",
        json={
            "backend_diff": "small diff",
            "frontend_code": "a" * 500_001,
        },
    )

    assert response.status_code == 422


def test_ai_analysis_timeout_returns_504(monkeypatch):
    import httpx

    async def mock_analysis(*args, **kwargs):
        raise httpx.ReadTimeout("provider timeout")

    monkeypatch.setattr(
        ai_route,
        "generate_ai_analysis",
        mock_analysis,
    )

    response = client.post(
        "/api/v1/ai/analyze",
        json=VALID_REQUEST,
    )

    assert response.status_code == 504
    assert response.json()["detail"] == "AI provider request timed out."


def test_ai_analysis_rejects_oversized_backend_diff():
    response = client.post(
        "/api/v1/ai/analyze",
        json={
            "backend_diff": "a" * 500_001,
            "frontend_code": "small frontend",
        },
    )

    assert response.status_code == 422


def test_ai_analysis_token_limit_returns_413(monkeypatch):
    from backend.services.groq_service import GroqInputTooLargeError

    async def mock_analysis(*args, **kwargs):
        raise GroqInputTooLargeError(100_001, 100_000)

    monkeypatch.setattr(ai_route, "generate_ai_analysis", mock_analysis)

    response = client.post(
        "/api/v1/ai/analyze",
        json=VALID_REQUEST,
    )

    assert response.status_code == 413
    assert "100,000-token limit" in response.json()["detail"]
