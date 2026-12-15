import asyncio
import json

import httpx
import pytest

from backend.services import groq_service


VALID_AI_RESULT = {
    "explanation": "The API property was renamed.",
    "impact": "Frontend code using name may break.",
    "suggested_fix": "Update name to full_name.",
    "fixed_code": "interface User { full_name: string; }",
}


def make_response(data, status_code=200):
    return httpx.Response(
        status_code=status_code,
        json=data,
        request=httpx.Request("POST", groq_service.GROQ_API_URL),
    )


def run_async(coro):
    return asyncio.run(coro)


def test_groq_service_success(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")

    async def mock_post(self, url, **kwargs):
        assert url == groq_service.GROQ_API_URL
        assert kwargs["headers"]["Authorization"] == "Bearer test-key"
        assert kwargs["json"]["model"] == groq_service.GROQ_MODEL

        return make_response({
            "choices": [{
                "message": {
                    "content": json.dumps(VALID_AI_RESULT)
                }
            }]
        })

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)

    result = run_async(
        groq_service.generate_ai_analysis(
            "name changed to full_name",
            "interface User { name: string; }",
        )
    )

    assert result["explanation"] == VALID_AI_RESULT["explanation"]
    assert result["fixed_code"] == VALID_AI_RESULT["fixed_code"]
    assert result["validation"]["valid"] is True


def test_groq_service_missing_api_key(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)

    with pytest.raises(RuntimeError, match="GROQ_API_KEY"):
        run_async(
            groq_service.generate_ai_analysis(
                "some diff",
                "interface User {}",
            )
        )


def test_groq_service_provider_error(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")

    async def mock_post(self, url, **kwargs):
        return make_response({"error": "provider error"}, 500)

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)

    with pytest.raises(groq_service.GroqAPIError) as exc:
        run_async(
            groq_service.generate_ai_analysis(
                "some diff",
                "interface User {}",
            )
        )

    assert exc.value.status_code == 500


def test_groq_service_invalid_json(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")

    async def mock_post(self, url, **kwargs):
        return make_response({
            "choices": [{
                "message": {"content": "not valid json"}
            }]
        })

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)

    with pytest.raises(ValueError, match="invalid AI response"):
        run_async(
            groq_service.generate_ai_analysis(
                "some diff",
                "interface User {}",
            )
        )


def test_groq_service_missing_response_fields(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")

    async def mock_post(self, url, **kwargs):
        return make_response({
            "choices": [{
                "message": {
                    "content": json.dumps({
                        "explanation": "Some explanation"
                    })
                }
            }]
        })

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)

    with pytest.raises(ValueError, match="missing required fields"):
        run_async(
            groq_service.generate_ai_analysis(
                "some diff",
                "interface User {}",
            )
        )


def test_groq_service_empty_fixed_code(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")

    result_data = {
        **VALID_AI_RESULT,
        "fixed_code": "",
    }

    async def mock_post(self, url, **kwargs):
        return make_response({
            "choices": [{
                "message": {
                    "content": json.dumps(result_data)
                }
            }]
        })

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)

    result = run_async(
        groq_service.generate_ai_analysis(
            "some diff",
            "interface User {}",
        )
    )

    assert result["fixed_code"] == ""
    assert result["validation"]["valid"] is False


def test_groq_service_invalid_typescript(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")

    result_data = {
        **VALID_AI_RESULT,
        "fixed_code": "interface User {",
    }

    async def mock_post(self, url, **kwargs):
        return make_response({
            "choices": [{
                "message": {
                    "content": json.dumps(result_data)
                }
            }]
        })

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)

    result = run_async(
        groq_service.generate_ai_analysis(
            "some diff",
            "interface User {}",
        )
    )

    assert result["validation"]["valid"] is False
    assert result["fixed_code"] == "interface User {"


def test_groq_service_timeout_propagates(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")

    async def mock_post(self, url, **kwargs):
        raise httpx.ReadTimeout("provider timeout")

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)

    with pytest.raises(httpx.ReadTimeout):
        run_async(
            groq_service.generate_ai_analysis(
                "some diff",
                "interface User {}",
            )
        )
