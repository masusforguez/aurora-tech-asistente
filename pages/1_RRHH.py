"""Bandeja protegida de revisión de solicitudes de RR. HH."""

from __future__ import annotations

import hmac
import os

import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

st.set_page_config(page_title="Aurora Tech | RR. HH.", layout="wide")

try:
    if "HR_DASHBOARD_PASSWORD" in st.secrets:
        os.environ.setdefault(
            "HR_DASHBOARD_PASSWORD", str(st.secrets["HR_DASHBOARD_PASSWORD"])
        )
except StreamlitSecretNotFoundError:
    pass

from agent import config, store  # noqa: E402

_STATUS_LABELS = {
    "registrada": "Pendiente de revisión",
    "pendiente_revision": "Pendiente de revisión",
    "aprobada": "Aprobada",
    "rechazada": "Rechazada",
}


def _verify_login() -> None:
    entered = st.session_state.get("rrhh_password", "")
    configured = config.HR_DASHBOARD_PASSWORD
    valid = hmac.compare_digest(
        entered.encode("utf-8"),
        configured.encode("utf-8"),
    )
    st.session_state["rrhh_authenticated"] = valid
    st.session_state["rrhh_login_error"] = not valid
    st.session_state["rrhh_password"] = ""


def _login() -> bool:
    if not config.HR_DASHBOARD_PASSWORD:
        st.error(
            "El área de RR. HH. está bloqueada. Configura "
            "`HR_DASHBOARD_PASSWORD` en `.env` o en Streamlit Secrets."
        )
        return False

    if not st.session_state.get("rrhh_authenticated", False):
        with st.form("rrhh_login"):
            st.text_input(
                "Contraseña de RR. HH.",
                type="password",
                key="rrhh_password",
            )
            st.form_submit_button("Entrar", on_click=_verify_login)
        if st.session_state.get("rrhh_login_error"):
            st.error("Contraseña incorrecta.")
        return bool(st.session_state.get("rrhh_authenticated", False))
    return True


def _review_form(record: dict) -> None:
    request_id = record["id"]
    with st.form(f"review_{request_id}"):
        reviewer = st.text_input(
            "Nombre de quien revisa (etiqueta de auditoría)",
            key=f"reviewer_{request_id}",
        )
        comment = st.text_area(
            "Comentario para el historial (opcional)",
            key=f"comment_{request_id}",
        )
        approve_col, reject_col = st.columns(2)
        with approve_col:
            approve = st.form_submit_button(
                "Aprobar solicitud",
                type="primary",
                use_container_width=True,
            )
        with reject_col:
            reject = st.form_submit_button(
                "Rechazar solicitud",
                use_container_width=True,
            )

    if not (approve or reject):
        return
    if not reviewer.strip():
        st.error("Indica el nombre que se guardará como revisor.")
        return

    try:
        updated = store.review_solicitud(
            request_id,
            estado="aprobada" if approve else "rechazada",
            revisada_por=reviewer,
            comentario=comment,
        )
    except (OSError, ValueError) as exc:
        st.error(f"No se pudo actualizar la solicitud: {exc}")
        return
    if updated is None:
        st.error("La solicitud ya no existe en el registro.")
        return

    st.session_state["rrhh_flash"] = (
        f"{request_id}: {_STATUS_LABELS[updated['estado']].lower()}."
    )
    st.rerun()


st.markdown(
    """
    <style>
    .stApp, [data-testid="stAppViewContainer"] {
        background-color: #111315;
    }
    [data-testid="stMainBlockContainer"] {
        max-width: 1080px;
        padding-top: 2rem;
        padding-bottom: 3rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("Bandeja de RR. HH.")
st.caption("Revisa las solicitudes que ya ha confirmado cada empleado.")

if not _login():
    st.stop()

if st.button("Cerrar sesión de RR. HH."):
    st.session_state["rrhh_authenticated"] = False
    st.session_state["rrhh_login_error"] = False
    st.rerun()

flash = st.session_state.pop("rrhh_flash", "")
if flash:
    st.success(flash)

solicitudes = store.list_solicitudes()
pendientes = [item for item in solicitudes if store.is_solicitud_pending(item)]
aprobadas = [item for item in solicitudes if item.get("estado") == "aprobada"]
rechazadas = [item for item in solicitudes if item.get("estado") == "rechazada"]

metric_cols = st.columns(3)
metric_cols[0].metric("Pendientes", len(pendientes))
metric_cols[1].metric("Aprobadas", len(aprobadas))
metric_cols[2].metric("Rechazadas", len(rechazadas))

vista = st.radio(
    "Mostrar",
    ("Pendientes", "Todas", "Aprobadas", "Rechazadas"),
    horizontal=True,
)
if vista == "Pendientes":
    visibles = pendientes
elif vista == "Aprobadas":
    visibles = aprobadas
elif vista == "Rechazadas":
    visibles = rechazadas
else:
    visibles = solicitudes

if not visibles:
    st.info("No hay solicitudes en esta vista.")
    st.stop()

por_id = {item["id"]: item for item in visibles}
seleccion = st.selectbox(
    "Solicitud",
    options=list(por_id),
    format_func=lambda request_id: (
        f"{request_id} · {por_id[request_id].get('empleado', '')} · "
        f"{por_id[request_id].get('resumen', '')[:70]}"
    ),
)
record = por_id[seleccion]

st.subheader(f"{record.get('subtipo', 'Solicitud').capitalize()} · {record['id']}")
st.write(f"**Empleado:** {record.get('empleado', '—')}")
st.write(f"**Fecha de envío:** {record.get('creada_en', '—')}")
st.write(f"**Estado:** {_STATUS_LABELS.get(record.get('estado', ''), record.get('estado', '—'))}")
st.write("**Resumen**")
st.text(record.get("resumen", ""))
st.write("**Detalles**")
st.text(record.get("detalles", ""))

if store.is_solicitud_pending(record):
    st.divider()
    _review_form(record)
else:
    st.write(f"**Revisada por:** {record.get('revisada_por', '—')}")
    st.write(f"**Fecha de revisión:** {record.get('revisada_en', '—')}")
    st.write("**Comentario de revisión**")
    st.text(record.get("comentario_revision", "") or "Sin comentario.")
