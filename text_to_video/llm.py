"""Grok/xAI LLM client using OpenAI-compatible API."""

import os
from openai import OpenAI
from dotenv import load_dotenv

from .prompt import SYSTEM_PROMPT, FIX_CODE_PROMPT

load_dotenv()


def _get_client() -> OpenAI:
    api_key = os.environ.get("XAI_API_KEY")
    if not api_key:
        raise RuntimeError(
            "XAI_API_KEY not set. Add it to .env or export it in your shell."
        )
    return OpenAI(api_key=api_key, base_url="https://api.x.ai/v1")


def _call(system: str, user: str, max_tokens: int = 16000) -> str:
    client = _get_client()
    response = client.chat.completions.create(
        model="grok-3-fast",
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        max_tokens=max_tokens,
        temperature=0.3,
    )
    return response.choices[0].message.content


def generate_scene(description: str) -> tuple[str, str]:
    """Single LLM call: returns (plan, code) parsed from the response."""
    raw = _call(SYSTEM_PROMPT, description)
    plan, code = _parse_response(raw)
    code = _strip_fences(code)
    return plan, code


def fix_code(code: str, error: str) -> str:
    """Send broken code + error to LLM, get back fixed code."""
    user_msg = (
        f"BROKEN CODE:\n```python\n{code}\n```\n\n"
        f"ERROR:\n{error}\n\n"
        "Fix the code and return ONLY the corrected Python code."
    )
    fixed = _call(FIX_CODE_PROMPT, user_msg)
    fixed = _strip_fences(fixed)
    return fixed


def _parse_response(raw: str) -> tuple[str, str]:
    """Split LLM response on === PLAN === and === CODE === delimiters."""
    plan = ""
    code = raw  # fallback: treat entire response as code

    if "=== PLAN ===" in raw and "=== CODE ===" in raw:
        after_plan = raw.split("=== PLAN ===", 1)[1]
        plan, code = after_plan.split("=== CODE ===", 1)
        plan = plan.strip()
        code = code.strip()
    elif "=== CODE ===" in raw:
        plan, code = raw.split("=== CODE ===", 1)
        plan = plan.strip()
        code = code.strip()

    return plan, code


def _strip_fences(code: str) -> str:
    """Remove markdown code fences if present."""
    code = code.strip()
    if code.startswith("```python"):
        code = code[len("```python"):]
    elif code.startswith("```"):
        code = code[3:]
    if code.endswith("```"):
        code = code[:-3]
    return code.strip()
