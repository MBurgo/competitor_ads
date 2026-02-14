"""Shared utilities for the Competitive Intelligence Radar."""

from __future__ import annotations

import os
from typing import Any, Optional

import streamlit as st

try:
    from openai import OpenAI
except Exception:
    OpenAI = None

try:
    import google.generativeai as genai
except Exception:
    genai = None


def _get_from_secrets(path: str) -> Optional[Any]:
    try:
        cur: Any = st.secrets
        for part in path.split("."):
            try:
                cur = cur[part]
            except Exception:
                return None
        return cur
    except Exception:
        return None


def get_secret(path: str, default: Optional[str] = None) -> Optional[str]:
    v = _get_from_secrets(path)
    if v is not None and str(v).strip():
        return str(v).strip()

    env_key = path.upper().replace(".", "_")
    v2 = os.getenv(env_key)
    if v2 and v2.strip():
        return v2.strip()

    return default


def get_openai_client() -> Optional[OpenAI]:
    if OpenAI is None:
        return None
    api_key = get_secret("openai.api_key") or get_secret("OPENAI_API_KEY")
    if not api_key:
        return None
    try:
        return OpenAI(api_key=api_key)
    except Exception:
        return None


def get_gemini_client() -> Optional[Any]:
    if genai is None:
        return None
    api_key = get_secret("google.api_key") or get_secret("GOOGLE_API_KEY")
    if not api_key:
        return None
    try:
        genai.configure(api_key=api_key)
        return genai
    except Exception:
        return None
