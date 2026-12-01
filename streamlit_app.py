"""Navegación principal de las áreas de Aurora Tech."""

from __future__ import annotations

import os

import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

st.set_page_config(page_title="Aurora Tech", layout="wide")

_SECRET_KEYS = (
    "OPENROUTER_API_KEY",
    "OPENROUTER_MODEL",
    "OPENROUTER_SITE_URL",
    "OPENROUTER_APP_NAME",
    "LANGFUSE_PUBLIC_KEY",
    "LANGFUSE_SECRET_KEY",
    "LANGFUSE_BASE_URL",
    "HR_DASHBOARD_PASSWORD",
    "REQUIRE_HUMAN_APPROVAL",
)

try:
    for _key in _SECRET_KEYS:
        if _key in st.secrets:
            os.environ.setdefault(_key, str(st.secrets[_key]))
except StreamlitSecretNotFoundError as exc:
    if exc.error_id != "no-secrets-found":
        raise

navigation = st.navigation(
    {
        "Áreas": [
            st.Page(
                "pages/1_Clientes.py",
                title="Área clientes",
                icon=":material/support_agent:",
                default=True,
            ),
            st.Page(
                "pages/2_RRHH.py",
                title="Área RRHH",
                icon=":material/groups:",
            ),
        ]
    }
)
navigation.run()
