"""Prueba offline del bucle del agente y de la aprobación humana.

Usa un modelo de prueba con respuestas fijas para no depender de OpenRouter. Se apoya en las mismas
piezas que la aplicación: deepagents, interrupt_on, MemorySaver y tools.
"""

from __future__ import annotations

import pytest
from deepagents import create_deep_agent
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from agent import agent as agent_module
from agent import config
from agent.tools import TOOLS


class ScriptedChatModel(BaseChatModel):
    responses: list[AIMessage]
    index: int = 0

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def bind_tools(self, tools, **kwargs):  # noqa: ANN001, ANN003
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):  # noqa: ANN001, ANN003
        position = min(self.index, len(self.responses) - 1)
        self.index += 1
        return ChatResult(generations=[ChatGeneration(message=self.responses[position])])


def _tool_call(name: str, args: dict, call_id: str) -> AIMessage:
    return AIMessage(
        content="",
        tool_calls=[
            {"name": name, "args": args, "id": call_id, "type": "tool_call"}
        ],
    )


@pytest.fixture
def almacen_temporal(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "REGISTRY_DIR", tmp_path / "registro")
    monkeypatch.setattr(config, "DRAFTS_DIR", tmp_path / "salidas" / "borradores")
    monkeypatch.setattr(config, "BASE_DIR", tmp_path)
    return tmp_path


def test_el_agente_usa_rag_y_responde():
    model = ScriptedChatModel(
        responses=[
            _tool_call(
                "buscar_documentos",
                {"consulta": "días de vacaciones", "max_resultados": 2},
                "call_rag",
            ),
            AIMessage(content="Tienes 23 días laborables de vacaciones."),
        ]
    )
    deep_agent = create_deep_agent(
        model=model,
        tools=TOOLS,
        system_prompt="Eres un asistente interno.",
        checkpointer=MemorySaver(),
    )

    result = deep_agent.invoke(
        {"messages": [{"role": "user", "content": "¿Cuántos días de vacaciones tengo?"}]},
        config={"configurable": {"thread_id": "rag-test"}},
    )

    assert "23" in agent_module._last_ai_text(result)
    assert "buscar_documentos" in agent_module._collect_tools(result)


def test_la_accion_sensible_no_se_ejecuta_sin_aprobacion(almacen_temporal):
    model = ScriptedChatModel(
        responses=[
            _tool_call(
                "preparar_solicitud",
                {
                    "tipo": "vacaciones",
                    "empleado": "Ana García",
                    "resumen": "Vacaciones del 20 al 31 de julio",
                    "detalles": "10 días laborables",
                },
                "call_solicitud",
            ),
            AIMessage(content="He preparado la solicitud; falta tu aprobación."),
        ]
    )
    deep_agent = create_deep_agent(
        model=model,
        tools=TOOLS,
        system_prompt="Eres un asistente interno.",
        interrupt_on={
            "preparar_solicitud": {"allowed_decisions": ["approve", "reject"]}
        },
        checkpointer=MemorySaver(),
    )
    cfg = {"configurable": {"thread_id": "hitl-test"}}

    result = deep_agent.invoke(
        {"messages": [{"role": "user", "content": "Pide vacaciones del 20 al 31 de julio."}]},
        config=cfg,
    )

    pending = agent_module._extract_pending(result)
    assert len(pending) == 1
    assert pending[0].name == "preparar_solicitud"
    assert pending[0].args["empleado"] == "Ana García"
    assert not (almacen_temporal / "registro" / "solicitudes.jsonl").exists()

    result = deep_agent.invoke(
        Command(resume={"decisions": [{"type": "approve"}]}), config=cfg
    )

    registry = almacen_temporal / "registro" / "solicitudes.jsonl"
    assert registry.exists()
    assert "SOL-" in registry.read_text(encoding="utf-8")
    assert agent_module._extract_pending(result) == []


def test_el_rechazo_no_escribe_nada(almacen_temporal):
    model = ScriptedChatModel(
        responses=[
            _tool_call(
                "registrar_incidencia_ti",
                {
                    "titulo": "Portátil no arranca",
                    "descripcion": "Pantalla negra",
                    "prioridad": "alta",
                    "empleado": "Luis Pérez",
                },
                "call_incidencia",
            ),
            AIMessage(content="No se ha registrado la incidencia."),
        ]
    )
    deep_agent = create_deep_agent(
        model=model,
        tools=TOOLS,
        system_prompt="Eres un asistente interno.",
        interrupt_on={
            "registrar_incidencia_ti": {"allowed_decisions": ["approve", "reject"]}
        },
        checkpointer=MemorySaver(),
    )
    cfg = {"configurable": {"thread_id": "hitl-reject"}}

    result = deep_agent.invoke(
        {"messages": [{"role": "user", "content": "Registra una incidencia."}]},
        config=cfg,
    )
    assert agent_module._extract_pending(result)

    deep_agent.invoke(
        Command(
            resume={
                "decisions": [
                    {"type": "reject", "message": "El usuario lo ha rechazado."}
                ]
            }
        ),
        config=cfg,
    )

    assert not (almacen_temporal / "registro" / "incidencias.jsonl").exists()
