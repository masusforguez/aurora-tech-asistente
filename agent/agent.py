"""Orquestación del agente DeepAgents con aprobación humana y trazas."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any

from . import config, tracing
from .prompts import SYSTEM_PROMPT
from .tools import TOOLS

_TRACE_TAGS = ["aurora-tech", "asistente-interno", "demo"]

_agent = None
_checkpointer = None


@dataclass
class PendingAction:
    name: str
    args: dict[str, Any]
    allowed_decisions: list[str] = field(default_factory=lambda: ["approve", "reject"])

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "args": self.args,
            "allowed_decisions": self.allowed_decisions,
        }


@dataclass
class TurnResult:
    answer: str
    pending: list[PendingAction]
    thread_id: str
    trace_id: str = ""
    trace_url: str = ""
    tools_used: list[str] = field(default_factory=list)

    @property
    def has_pending(self) -> bool:
        return bool(self.pending)


def new_thread_id() -> str:
    return uuid.uuid4().hex


def _build_model():
    from langchain_openai import ChatOpenAI

    headers = {
        "HTTP-Referer": config.OPENROUTER_SITE_URL,
        "X-Title": config.OPENROUTER_APP_NAME,
    }
    return ChatOpenAI(
        model=config.OPENROUTER_MODEL,
        api_key=config.OPENROUTER_API_KEY or "not-configured",
        base_url=config.OPENROUTER_BASE_URL,
        temperature=0,
        max_retries=0,
        timeout=30,
        default_headers=headers,
    )


def get_agent():
    global _agent, _checkpointer
    if _agent is not None:
        return _agent

    from deepagents import create_deep_agent
    from langgraph.checkpoint.memory import MemorySaver

    _checkpointer = MemorySaver()
    interrupt_on = (
        {
            "preparar_solicitud": {"allowed_decisions": ["approve", "reject"]},
            "registrar_incidencia_ti": {"allowed_decisions": ["approve", "reject"]},
            "guardar_borrador_correo": {
                "allowed_decisions": ["approve", "edit", "reject"]
            },
        }
        if config.REQUIRE_HUMAN_APPROVAL
        else {}
    )

    _agent = create_deep_agent(
        model=_build_model(),
        tools=TOOLS,
        system_prompt=SYSTEM_PROMPT,
        interrupt_on=interrupt_on,
        checkpointer=_checkpointer,
    )
    return _agent


def _invoke(agent_obj, payload, cfg: dict[str, Any]):
    """Invoca el agente traduciendo errores habituales de OpenRouter a mensajes útiles."""
    try:
        return agent_obj.invoke(payload, config=cfg)
    except Exception as exc:
        text = str(exc)
        if "Insufficient credits" in text or "Error code: 402" in text:
            raise RuntimeError(
                "OpenRouter no tiene créditos para el modelo configurado. Usa un "
                "modelo gratuito con tool calling "
                "(OPENROUTER_MODEL=baidu/ernie-5.5-flash-preview:free) o añade "
                "créditos en https://openrouter.ai/settings/credits."
            ) from exc
        if "Error code: 429" in text or "rate-limited" in text:
            raise RuntimeError(
                "El modelo está limitado temporalmente (429). Reintenta en unos "
                "segundos o cambia a otra alternativa gratuita "
                "(OPENROUTER_MODEL=baidu/ernie-5.5-flash-preview:free)."
            ) from exc
        raise


def _build_config(thread_id: str, empleado: str) -> dict[str, Any]:
    cfg: dict[str, Any] = {
        "configurable": {"thread_id": thread_id},
        "metadata": {
            "langfuse_session_id": thread_id,
            "langfuse_user_id": empleado,
            "langfuse_tags": _TRACE_TAGS,
        },
        "recursion_limit": 40,
    }
    handler = tracing.get_callback_handler()
    if handler is not None:
        cfg["callbacks"] = [handler]
    return cfg


def _content_to_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        pieces: list[str] = []
        for item in content:
            if isinstance(item, str):
                pieces.append(item)
            elif isinstance(item, dict):
                if item.get("type") == "text" or "text" in item:
                    pieces.append(str(item.get("text", "")))
        return "\n".join(p for p in pieces if p)
    return str(content or "")


def _last_ai_text(result: dict[str, Any]) -> str:
    messages = result.get("messages", []) or []
    for message in reversed(messages):
        msg_type = getattr(message, "type", "")
        if msg_type in {"ai", "assistant"}:
            text = _content_to_text(getattr(message, "content", "")).strip()
            if text:
                return text
    return ""


def _collect_tools(result: dict[str, Any]) -> list[str]:
    messages = result.get("messages", []) or []
    names: list[str] = []
    for message in messages:
        for call in getattr(message, "tool_calls", None) or []:
            name = call.get("name") if isinstance(call, dict) else None
            if name and name not in names:
                names.append(name)
        if getattr(message, "type", "") == "tool":
            name = getattr(message, "name", None)
            if name and name not in names:
                names.append(name)
    return names


def _extract_pending(result: dict[str, Any]) -> list[PendingAction]:
    pending: list[PendingAction] = []
    interrupts = result.get("__interrupt__") or []
    for interrupt in interrupts:
        value = getattr(interrupt, "value", interrupt)
        if not isinstance(value, dict):
            continue
        configs = {
            cfg.get("action_name"): cfg for cfg in value.get("review_configs", [])
        }
        for action in value.get("action_requests", []):
            name = str(action.get("name", ""))
            if not name:
                continue
            review = configs.get(name, {})
            pending.append(
                PendingAction(
                    name=name,
                    args=dict(action.get("args", {}) or {}),
                    allowed_decisions=list(
                        review.get("allowed_decisions", ["approve", "reject"])
                    ),
                )
            )
    return pending


def _build_turn_result(
    result: dict[str, Any],
    thread_id: str,
    empleado: str,
    mensaje: str,
    decision: str = "",
    request_id: str = "",
) -> TurnResult:
    pending = _extract_pending(result)
    answer = _last_ai_text(result)
    tools_used = _collect_tools(result)
    trace_id = tracing.last_trace_id()
    url = tracing.trace_url(trace_id)
    tracing.flush_async()

    tracing.log_trace(
        {
            "session_id": thread_id,
            "empleado": empleado,
            "mensaje": mensaje,
            "decision": decision,
            "respuesta": answer,
            "herramientas": tools_used,
            "acciones_pendientes": [p.name for p in pending],
            "request_id": request_id,
            "trace_id": trace_id,
            "trace_url": url,
        }
    )
    return TurnResult(
        answer=answer,
        pending=pending,
        thread_id=thread_id,
        trace_id=trace_id,
        trace_url=url,
        tools_used=tools_used,
    )


def run_turn(
    thread_id: str,
    mensaje: str,
    empleado: str = config.DEFAULT_EMPLOYEE,
    request_id: str = "",
) -> TurnResult:
    if not config.has_llm_key():
        raise RuntimeError(
            "Falta OPENROUTER_API_KEY. Copia .env.example a .env y añade tu clave "
            "de OpenRouter antes de usar el agente."
        )
    agent = get_agent()
    cfg = _build_config(thread_id, empleado)
    content = f"Empleado actual: {empleado}.\nPetición: {mensaje}"
    result = _invoke(
        agent,
        {"messages": [{"role": "user", "content": content}]},
        cfg,
    )
    return _build_turn_result(
        result, thread_id, empleado, mensaje, request_id=request_id
    )


def resume_turn(
    thread_id: str,
    decisions: list[dict[str, Any]],
    empleado: str = config.DEFAULT_EMPLOYEE,
    decision_label: str = "decisión humana",
    request_id: str = "",
) -> TurnResult:
    if not config.has_llm_key():
        raise RuntimeError(
            "Falta OPENROUTER_API_KEY. Copia .env.example a .env y añade tu clave "
            "de OpenRouter antes de usar el agente."
        )
    if not decisions:
        raise ValueError("No hay decisiones que aplicar.")

    from langgraph.types import Command

    agent = get_agent()
    cfg = _build_config(thread_id, empleado)
    result = _invoke(agent, Command(resume={"decisions": decisions}), cfg)
    return _build_turn_result(
        result,
        thread_id,
        empleado,
        mensaje="Revisión de acciones pendientes",
        decision=decision_label,
        request_id=request_id,
    )
