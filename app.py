"""Interfaz Gradio del asistente interno de Aurora Tech."""

from __future__ import annotations

import atexit
import os

import gradio as gr

from agent import agent, config, rag, tracing

EXAMPLES = [
    "¿Cuántos días de vacaciones me corresponden y con cuánta antelación debo pedirlas?",
    "Quiero pedir vacaciones del 20 al 31 de julio.",
    "Mi portátil no arranca, registra una incidencia de prioridad alta.",
    "¿Cómo se reembolsan los gastos de un viaje de trabajo?",
    "Consulta el estado de la última incidencia registrada.",
    "Redacta un correo a mi responsable pidiendo teletrabajo los martes.",
]


def _status_text() -> str:
    parts = [f"**Modelo:** `{config.OPENROUTER_MODEL}`"]
    parts.append(
        "**OpenRouter:** clave detectada"
        if config.has_llm_key()
        else "**OpenRouter:** ⚠️ falta `OPENROUTER_API_KEY` en `.env`"
    )
    parts.append(f"**Langfuse:** {tracing.status()}")
    if not tracing.is_enabled():
        parts.append("Las trazas se guardan en `data/trazas/trazas.jsonl`.")
    return " · ".join(parts)


def _langfuse_help() -> str:
    if tracing.is_enabled():
        return (
            "Las trazas se envían a Langfuse. Abre el proyecto y filtra por la etiqueta "
            "`aurora-tech` para ver cada conversación."
        )
    return (
        "Langfuse no está configurado. Añade `LANGFUSE_PUBLIC_KEY` y "
        "`LANGFUSE_SECRET_KEY` al `.env` para enviar trazas a "
        "[cloud.langfuse.com](https://cloud.langfuse.com). Mientras tanto se guardan "
        "en local y se muestran en esta pestaña."
    )


def _pending_rows(pending: list[dict]) -> list[list]:
    rows: list[list] = []
    for i, action in enumerate(pending, start=1):
        args = action.get("args", {}) or {}
        summary = " · ".join(f"{k}: {v}" for k, v in list(args.items())[:3])
        rows.append(
            [
                i,
                action.get("name", ""),
                summary[:220],
                ", ".join(action.get("allowed_decisions", [])),
            ]
        )
    return rows


def _pending_markdown(pending: list[dict]) -> str:
    lines = []
    for i, action in enumerate(pending, start=1):
        args = action.get("args", {}) or {}
        detail = "\n".join(f"  - **{k}:** {v}" for k, v in args.items())
        lines.append(f"{i}. `{action.get('name')}`\n{detail}")
    return "\n".join(lines)


def _trace_rows(limit: int = 20) -> list[list]:
    rows: list[list] = []
    for trace in tracing.read_traces(limit):
        rows.append(
            [
                trace.get("timestamp", ""),
                trace.get("empleado", ""),
                (trace.get("mensaje", "") or "")[:70],
                ", ".join(trace.get("herramientas", []) or []),
                trace.get("trace_id", "") or "(local)",
            ]
        )
    return rows


def _fallback_answer(result) -> str:
    if result.has_pending:
        return (
            "He preparado la acción. Revísala en **Acciones pendientes** y apruébala "
            "o recházala antes de que se registre."
        )
    return "No he podido generar una respuesta. Inténtalo de nuevo."


def _with_trace(answer: str, result) -> str:
    if getattr(result, "trace_url", ""):
        return (
            f"{answer}\n\n_Traza Langfuse: "
            f"[{result.trace_id[:8]}]({result.trace_url})_"
        )
    if getattr(result, "trace_id", ""):
        return f"{answer}\n\n_Traza local: `{result.trace_id}`"
    return answer


def respond(message, history, thread_id, empleado, pending_state):
    history = history or []
    if not message or not message.strip():
        return (
            history,
            "",
            thread_id,
            pending_state,
            _pending_rows(pending_state),
            _trace_rows(),
            _status_text(),
        )

    history = history + [{"role": "user", "content": message}]
    if pending_state:
        history.append(
            {
                "role": "assistant",
                "content": (
                    "Antes de continuar, revisa las **acciones pendientes** y apruébalas "
                    "o recházalas. Así evitamos dejar una escritura a medias."
                ),
            }
        )
        return (
            history,
            "",
            thread_id,
            pending_state,
            _pending_rows(pending_state),
            _trace_rows(),
            _status_text(),
        )
    try:
        result = agent.run_turn(thread_id, message, empleado)
        answer = result.answer or _fallback_answer(result)
        pending = [action.to_dict() for action in result.pending]
        if pending:
            answer += (
                "\n\n### Acciones pendientes de aprobación\n"
                + _pending_markdown(pending)
                + "\n\nApruébalas o recházalas en el panel derecho."
            )
        history.append({"role": "assistant", "content": _with_trace(answer, result)})
        return (
            history,
            "",
            thread_id,
            pending,
            _pending_rows(pending),
            _trace_rows(),
            _status_text(),
        )
    except Exception as exc:  # noqa: BLE001 - queremos mostrarlo en la UI
        history.append({"role": "assistant", "content": f"⚠️ **Error:** {exc}"})
        return (
            history,
            "",
            thread_id,
            pending_state,
            _pending_rows(pending_state),
            _trace_rows(),
            _status_text(),
        )


def decide(history, thread_id, empleado, pending_state, decision: str):
    history = history or []
    if not pending_state:
        return (
            history,
            pending_state,
            _pending_rows(pending_state),
            _trace_rows(),
            _status_text(),
        )

    decisions = []
    accion = (
        "✅ Apruebo las acciones pendientes."
        if decision == "approve"
        else "❌ Rechazo las acciones pendientes."
    )
    history = history + [{"role": "user", "content": accion}]
    for action in pending_state:
        allowed = action.get("allowed_decisions", ["approve", "reject"])
        if decision == "approve" and "approve" in allowed:
            decisions.append({"type": "approve"})
        elif decision == "reject" and "reject" in allowed:
            decisions.append(
                {
                    "type": "reject",
                    "message": (
                        "El usuario ha rechazado esta acción. No la ejecutes ni la "
                        "reintentes; ofrece una alternativa si tiene sentido."
                    ),
                }
            )
        elif "reject" in allowed:
            decisions.append(
                {
                    "type": "reject",
                    "message": "La decisión solicitada no está permitida para esta acción.",
                }
            )
        else:
            decisions.append({"type": "reject"})

    try:
        result = agent.resume_turn(
            thread_id, decisions, empleado, decision_label=decision
        )
        answer = result.answer or _fallback_answer(result)
        pending = [action.to_dict() for action in result.pending]
        if pending:
            answer += (
                "\n\n### Quedan acciones pendientes\n"
                + _pending_markdown(pending)
                + "\n\nRevisa el panel derecho."
            )
        history.append({"role": "assistant", "content": _with_trace(answer, result)})
        return (
            history,
            pending,
            _pending_rows(pending),
            _trace_rows(),
            _status_text(),
        )
    except Exception as exc:  # noqa: BLE001
        history.append({"role": "assistant", "content": f"⚠️ **Error:** {exc}"})
        return (
            history,
            pending_state,
            _pending_rows(pending_state),
            _trace_rows(),
            _status_text(),
        )


def clear_all():
    return (
        [],
        "",
        agent.new_thread_id(),
        [],
        [],
        _trace_rows(),
        _status_text(),
    )


def refresh_traces():
    return _trace_rows(), _status_text()


def build_demo() -> gr.Blocks:
    config.ensure_dirs()

    with gr.Blocks(title="Aurora Tech — Asistente interno") as demo:
        gr.Markdown(
            "# 🤖 Aurora Tech — Asistente interno\n"
            "Consulta la documentación de RRHH e IT y prepara solicitudes, "
            "incidencias y borradores de correo. **Las acciones que escriben en el "
            "registro requieren tu aprobación.**"
        )

        with gr.Row():
            with gr.Column(scale=3):
                chatbot = gr.Chatbot(
                    height=520,
                    label="Conversación",
                    buttons=["copy"],
                )
                with gr.Row():
                    message = gr.Textbox(
                        placeholder="Escribe tu consulta y pulsa Enviar…",
                        show_label=False,
                        scale=4,
                    )
                    send = gr.Button("Enviar", variant="primary", scale=1)
                clear_btn = gr.Button("Nueva conversación", variant="secondary")
                gr.Examples(
                    examples=[[q] for q in EXAMPLES],
                    inputs=message,
                    label="Peticiones de ejemplo",
                )

            with gr.Column(scale=2):
                empleado = gr.Dropdown(
                    choices=config.EMPLOYEES,
                    value=config.DEFAULT_EMPLOYEE,
                    label="Empleado que consulta",
                )
                status = gr.Markdown(_status_text())

                with gr.Tabs():
                    with gr.Tab("Acciones pendientes"):
                        gr.Markdown(
                            "El agente pausa antes de escribir en el registro. "
                            "Aprueba o rechaza cada lote."
                        )
                        pending_df = gr.Dataframe(
                            headers=["#", "Herramienta", "Resumen", "Decisiones"],
                            value=[],
                            interactive=False,
                            wrap=True,
                            label="Pendientes",
                        )
                        with gr.Row():
                            approve_btn = gr.Button("Aprobar todo", variant="primary")
                            reject_btn = gr.Button("Rechazar todo", variant="stop")

                    with gr.Tab("Trazas"):
                        traces_df = gr.Dataframe(
                            headers=["Hora", "Empleado", "Mensaje", "Herramientas", "Trace ID"],
                            value=_trace_rows(),
                            interactive=False,
                            wrap=True,
                            label="Últimos turnos",
                        )
                        refresh_btn = gr.Button("Actualizar trazas")
                        gr.Markdown(_langfuse_help())

                    with gr.Tab("Documentos"):
                        gr.Markdown(rag.documents_as_markdown())

        thread_id = gr.State(agent.new_thread_id())
        pending_state = gr.State([])

        send_outputs = [
            chatbot,
            message,
            thread_id,
            pending_state,
            pending_df,
            traces_df,
            status,
        ]
        send.click(
            respond,
            inputs=[message, chatbot, thread_id, empleado, pending_state],
            outputs=send_outputs,
        )
        message.submit(
            respond,
            inputs=[message, chatbot, thread_id, empleado, pending_state],
            outputs=send_outputs,
        )

        decision_outputs = [chatbot, pending_state, pending_df, traces_df, status]
        approve_btn.click(
            lambda history, tid, emp, pending: decide(
                history, tid, emp, pending, "approve"
            ),
            inputs=[chatbot, thread_id, empleado, pending_state],
            outputs=decision_outputs,
        )
        reject_btn.click(
            lambda history, tid, emp, pending: decide(
                history, tid, emp, pending, "reject"
            ),
            inputs=[chatbot, thread_id, empleado, pending_state],
            outputs=decision_outputs,
        )

        clear_btn.click(
            clear_all,
            outputs=[
                chatbot,
                message,
                thread_id,
                pending_state,
                pending_df,
                traces_df,
                status,
            ],
        )
        refresh_btn.click(
            refresh_traces, outputs=[traces_df, status]
        )

    return demo


demo = build_demo()

if __name__ == "__main__":
    atexit.register(tracing.flush)
    atexit.register(tracing.shutdown)
    demo.queue()
    port = int(os.getenv("PORT", "7860"))
    url = f"http://127.0.0.1:{port}"
    print("=" * 64)
    print("Aurora Tech — Asistente interno")
    print(f"Servidor local: {url}")
    print("Deja esta ventana abierta. Pulsa Ctrl+C para detenerlo.")
    print("=" * 64, flush=True)
    demo.launch(
        server_name="0.0.0.0",
        server_port=port,
        inbrowser=not os.getenv("SPACE_ID"),
        show_error=True,
        theme=gr.themes.Soft(primary_hue="indigo"),
    )
