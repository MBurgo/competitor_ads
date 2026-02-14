"""LLM helpers for the Radar app."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

import streamlit as st

from utils import get_openai_client, get_gemini_client


DEFAULT_MODEL = "gpt-4.1"
FAST_MODEL = "gpt-4o-mini"
MODELS = ["gpt-4.1", "o3", "gpt-4o", "gpt-4o-mini"]


def extract_json_object(text: str) -> Optional[Dict[str, Any]]:
    if not text:
        return None
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return None
    blob = text[start : end + 1]
    try:
        obj = json.loads(blob)
        return obj if isinstance(obj, dict) else None
    except Exception:
        return None


def query_openai(
    messages: List[Dict[str, str]],
    model: str = DEFAULT_MODEL,
    temperature: float = 0.7,
    max_tokens: Optional[int] = None,
) -> str:
    client = get_openai_client()
    if client is None:
        return "Error: OpenAI client not configured. Add openai.api_key to Streamlit secrets."

    try:
        kwargs: Dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
        }
        if max_tokens:
            kwargs["max_tokens"] = int(max_tokens)
        resp = client.chat.completions.create(**kwargs)
        return (resp.choices[0].message.content or "").strip()
    except Exception as e:
        return f"Error: {e}"


def query_json(
    messages: List[Dict[str, str]],
    model: str = DEFAULT_MODEL,
    temperature: float = 0.4,
) -> Optional[Dict[str, Any]]:
    """Query and parse JSON response."""
    raw = query_openai(messages, model=model, temperature=temperature)
    if raw.startswith("Error:"):
        return {"error": raw}
    return extract_json_object(raw)
