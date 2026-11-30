"""Demo del agente por terminal, útil para grabar el vídeo sin navegador."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

from agent import agent, config  # noqa: E402


def _print_pending(pending) -> None:
    print("\n--- Acciones pendientes de aprobación ---")
    for i, action in enumerate(pending, start=1):
        print(f"{i}. {action.name}")
        for key, value in action.args.items():
            print(f"   - {key}: {value}")
        print(f"   Decisiones permitidas: {', '.join(action.allowed_decisions)}")
    print("-----------------------------------------")


def _ask_decisions(pending) -> list[dict]:
    raw = input("Aprobar todo (a), rechazar todo (r) o cancelar (c): ").strip().lower()
    if raw == "c":
        return []
    if raw == "a":
        return [{"type": "approve"} for _ in pending]
    return [
        {
            "type": "reject",
            "message": (
                "El usuario ha rechazado esta acción. No la ejecutes ni la reintentes."
            ),
        }
        for _ in pending
    ]


def main() -> int:
    if not config.has_llm_key():
        print(
            "Falta OPENROUTER_API_KEY. Copia .env.example a .env y añade tu clave."
        )
        return 1

    print("Aurora Tech — asistente interno (demo CLI)")
    print("Escribe 'salir' para terminar.\n")
    empleado = input(
        f"Empleado [{config.DEFAULT_EMPLOYEE}]: "
    ).strip() or config.DEFAULT_EMPLOYEE
    thread_id = agent.new_thread_id()

    while True:
        try:
            message = input("\nTú: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not message:
            continue
        if message.lower() in {"salir", "exit", "quit"}:
            break

        try:
            result = agent.run_turn(thread_id, message, empleado)
        except Exception as exc:  # noqa: BLE001
            print(f"\n[Error] {exc}")
            continue

        print(f"\nAsistente: {result.answer or '(sin respuesta de texto)'}")
        if result.tools_used:
            print(f"Herramientas: {', '.join(result.tools_used)}")
        if result.trace_id:
            print(f"Trace ID: {result.trace_id}")

        while result.pending:
            _print_pending(result.pending)
            decisions = _ask_decisions(result.pending)
            if not decisions:
                print("Acciones canceladas (no se ha ejecutado nada).")
                break
            try:
                result = agent.resume_turn(
                    thread_id,
                    decisions,
                    empleado,
                    decision_label="cli",
                )
            except Exception as exc:  # noqa: BLE001
                print(f"\n[Error] {exc}")
                break
            print(f"\nAsistente: {result.answer or '(sin respuesta de texto)'}")
            if result.trace_id:
                print(f"Trace ID: {result.trace_id}")

    print("\nHasta luego.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
