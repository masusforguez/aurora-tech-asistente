"""Comprueba que el entorno del proyecto está listo."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

from agent import config, rag, tracing  # noqa: E402


def _ok(label: str, value: str) -> None:
    print(f"[OK]   {label}: {value}")


def _warn(label: str, value: str) -> None:
    print(f"[AVISO] {label}: {value}")


def _fail(label: str, value: str) -> None:
    print(f"[FALLO] {label}: {value}")


def main() -> int:
    failures = 0
    print(f"Python: {sys.version.split()[0]}")
    print(f"Proyecto: {ROOT}\n")

    config.ensure_dirs()
    _ok("Carpetas de datos", "listas")

    docs = rag.list_documents()
    if docs:
        _ok("Documentos", f"{len(docs)} documentos, {sum(len(v) for v in docs.values())} secciones")
    else:
        _fail("Documentos", "no se ha cargado ningún .md en data/docs")
        failures += 1

    hits = rag.search("vacaciones antelación", k=1)
    if hits:
        _ok("RAG BM25", f"mejor resultado: {hits[0].chunk.doc} › {hits[0].chunk.seccion}")
    else:
        _fail("RAG BM25", "la búsqueda no devuelve resultados")
        failures += 1

    if config.has_llm_key():
        _ok("OPENROUTER_API_KEY", "detectada")
        _ok("Modelo", config.OPENROUTER_MODEL)
        try:
            from langchain_openai import ChatOpenAI

            llm = ChatOpenAI(
                model=config.OPENROUTER_MODEL,
                api_key=config.OPENROUTER_API_KEY,
                base_url=config.OPENROUTER_BASE_URL,
                temperature=0,
                max_retries=0,
                timeout=30,
                default_headers={
                    "HTTP-Referer": config.OPENROUTER_SITE_URL,
                    "X-Title": config.OPENROUTER_APP_NAME,
                },
            )
            reply = llm.invoke("Responde únicamente: OK").content
            _ok("Llamada al modelo", str(reply).strip()[:80])
        except Exception as exc:  # noqa: BLE001
            _fail("Llamada al modelo", f"{type(exc).__name__}: {exc}")
            failures += 1
    else:
        _warn(
            "OPENROUTER_API_KEY",
            "no configurada; copia .env.example a .env y añade la clave",
        )
        failures += 1

    if config.has_langfuse_keys():
        result = tracing.auth_check()
        if result:
            _ok("Langfuse", f"autenticado en {config.LANGFUSE_BASE_URL}")
        else:
            _fail(
                "Langfuse",
                f"no autenticado ({tracing.error() or 'revisa las claves'})",
            )
            failures += 1
    else:
        _warn(
            "Langfuse",
            "sin claves; las trazas se guardarán en data/trazas/trazas.jsonl",
        )

    print()
    if failures:
        print(f"Revisa {failures} punto(s) antes de la demo.")
        return 1
    print("Todo listo. Arranca la interfaz con: streamlit run streamlit_app.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
