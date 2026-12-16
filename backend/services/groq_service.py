import json
import os
from pathlib import Path

import httpx
import openai_harmony as harmony
from dotenv import load_dotenv

from backend.services.typescript_ast import analyze_typescript


PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(dotenv_path=PROJECT_ROOT / ".env")

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL = "openai/gpt-oss-20b"
MAX_INPUT_TOKENS = 100_000

_HARMONY_ENCODING = harmony.load_harmony_encoding(
    harmony.HarmonyEncodingName.HARMONY_GPT_OSS
)


class GroqAPIError(Exception):
    def __init__(self, status_code: int):
        self.status_code = status_code
        super().__init__(f"Groq API returned HTTP {status_code}")


class GroqInputTooLargeError(Exception):
    def __init__(self, token_count: int, token_limit: int):
        self.token_count = token_count
        self.token_limit = token_limit
        super().__init__(
            f"AI input contains {token_count} tokens; limit is {token_limit}."
        )


def count_prompt_tokens(system_prompt: str, user_prompt: str) -> int:
    conversation = harmony.Conversation(messages=[
        harmony.Message(
            author=harmony.Author(role=harmony.Role.SYSTEM),
            content=[harmony.TextContent(text=system_prompt)],
        ),
        harmony.Message(
            author=harmony.Author(role=harmony.Role.USER),
            content=[harmony.TextContent(text=user_prompt)],
        ),
    ])
    return len(_HARMONY_ENCODING.render_conversation(conversation))


async def generate_ai_analysis(
    backend_diff: str,
    frontend_code: str,
) -> dict:
    api_key = os.getenv("GROQ_API_KEY")

    if not api_key:
        raise RuntimeError("GROQ_API_KEY is not configured.")

    system_prompt = """
You are an expert API compatibility engineer.

Analyze backend API changes and the supplied frontend TypeScript code.

Return ONLY a valid JSON object with these four string fields:
- explanation: Explain the API changes in simple language.
- impact: Explain how the changes can affect the frontend.
- suggested_fix: Give practical steps to fix the compatibility issue.
- fixed_code: Return the complete updated frontend TypeScript source.

Rules:
- Preserve existing code and behavior wherever possible.
- Do not invent API fields or endpoints.
- Do not claim that code has been tested.
- If a safe code fix cannot be determined, set fixed_code to an empty string.
- Do not include Markdown fences around JSON or TypeScript.
"""

    user_prompt = f"""
BACKEND API DIFF:
{backend_diff}

FRONTEND TYPESCRIPT SOURCE:
{frontend_code}
"""

    input_tokens = count_prompt_tokens(system_prompt, user_prompt)
    if input_tokens > MAX_INPUT_TOKENS:
        raise GroqInputTooLargeError(input_tokens, MAX_INPUT_TOKENS)

    payload = {
        "model": GROQ_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.2,
        "max_tokens": 4096,
        "response_format": {"type": "json_object"},
    }

    async with httpx.AsyncClient(timeout=httpx.Timeout(90.0, connect=10.0)) as client:
        response = await client.post(
            GROQ_API_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
        )

    if not response.is_success:
        raise GroqAPIError(response.status_code)

    try:
        content = response.json()["choices"][0]["message"]["content"]
        result = json.loads(content)
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise ValueError("Groq returned an invalid AI response.") from exc

    required_fields = ("explanation", "impact", "suggested_fix", "fixed_code")

    if not isinstance(result, dict) or any(
        not isinstance(result.get(field), str)
        for field in required_fields
    ):
        raise ValueError("Groq response is missing required fields.")

    fixed_code = result["fixed_code"]
    validation = (
        analyze_typescript(fixed_code)
        if fixed_code.strip()
        else {
            "valid": False,
            "errors": [{"message": "No suggested code was generated."}],
            "declarations": [],
        }
    )

    return {
        "model": GROQ_MODEL,
        "explanation": result["explanation"],
        "impact": result["impact"],
        "suggested_fix": result["suggested_fix"],
        "fixed_code": fixed_code,
        "validation": validation,
        "note": "Syntax validation does not guarantee semantic correctness. Review and test suggested code before using it.",
    }
