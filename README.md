# Proyecto 1 — Un asistente para una empresa

Asistente interno de **Aurora Tech** (empresa ficticia de consultoría tecnológica) que
resuelve dudas de RRHH e IT con la documentación interna de la empresa y prepara
acciones administrativas reales con **aprobación humana**.

Implementado con **DeepAgents + LangGraph**, RAG léxico con **BM25**, modelo gratuito
`nvidia/nemotron-3-ultra-550b-a55b:free` vía **OpenRouter**, trazas en **Langfuse** e
interfaces en **Gradio** y **Streamlit**.

> **Sobre el despliegue:** el proyecto se diseñó también para un Space de Hugging Face e
> incluye `app.py` (Gradio) y `scripts/deploy_hf.py`. Sin embargo, Hugging Face exige
> ahora el plan **PRO** para alojar Spaces de Gradio/Docker en CPU gratuita (la API
> devuelve `402 Payment Required`). Como la entrega debe poder probarse sin pagar, la
> demo pública usa la alternativa gratuita: **Streamlit Community Cloud** con
> `streamlit_app.py`. La rúbrica acepta Gradio, Streamlit o similar.

## Qué hace

| Petición | Qué hace el agente | Intervención humana |
|---|---|---|
| «¿Cuántos días de vacaciones me corresponden?» | Busca en el manual y responde citando documento y sección | Ninguna |
| «Quiero pedir vacaciones del 20 al 31 de julio» | Busca la política y prepara la solicitud `SOL-AAAA-NNNN` | Aprueba o rechaza el registro |
| «Mi portátil no arranca, abre una incidencia» | Clasifica la prioridad y prepara la incidencia `INC-AAAA-NNNN` | Aprueba o rechaza el registro |
| «¿Cómo se reembolsan los gastos de viaje?» | Busca en la política de gastos y cita la fuente | Ninguna |
| «Consulta el estado de la incidencia …» | Lee el registro y devuelve el estado | Ninguna |
| «Redacta un correo pidiendo teletrabajo» | Redacta y guarda un borrador `MAIL-AAAA-NNNN.md` | Revisa, edita y envía por su cuenta |

El agente **nunca envía correos ni escribe en el registro sin aprobación**. Esa pausa es
una interrupción de LangGraph configurada con `interrupt_on` y un `MemorySaver`.

## Arranque rápido

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements-dev.txt
cp .env.example .env      # Windows: copy .env.example .env
```

Edita `.env` y añade tu clave de OpenRouter:

```env
OPENROUTER_API_KEY=sk-or-v1-...
# Modelo gratuito con tool calling (no requiere créditos).
OPENROUTER_MODEL=nvidia/nemotron-3-ultra-550b-a55b:free
```

> La cuenta de OpenRouter del proyecto no tiene créditos, así que la demo usa un modelo
> `:free` con *tool calling*. Si añades créditos, puedes cambiar a
> `openai/gpt-4o-mini` para obtener más calidad y menos límites de peticiones. Si el
> modelo gratuito devuelve `429`, prueba
> `OPENROUTER_MODEL=baidu/ernie-5.5-flash-preview:free`.

Opcionalmente, crea un proyecto gratuito en [Langfuse Cloud](https://cloud.langfuse.com)
y añade `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` y `LANGFUSE_BASE_URL`. Sin claves,
las trazas se guardan en `data/trazas/trazas.jsonl` y se muestran en la interfaz.

Verifica el entorno y arranca:

```bash
python scripts/check_setup.py
python app.py                    # Interfaz Gradio: http://localhost:7860
streamlit run streamlit_app.py   # Interfaz Streamlit: http://localhost:8501
```

Demo por terminal (útil para el vídeo):

```bash
python scripts/demo_cli.py
```

Reiniciar los registros de la demo (los identificadores vuelven a 0001):

```bash
python scripts/reset_demo.py
```

Tests offline (no necesitan clave de API):

```bash
pytest -q
```

## Interfaz

Hay dos interfaces con el mismo backend:

- **Gradio (`app.py`)**: chat, selector de empleado, tabla de acciones pendientes,
  pestaña de trazas y de documentos.
- **Streamlit (`streamlit_app.py`)**: chat, selector de empleado, aprobaciones y trazas
  en la barra lateral. Es la interfaz que se despliega en Streamlit Community Cloud.

Ambas incluyen:

- **Chat** con el asistente.
- **Acciones pendientes**: herramienta, argumentos y decisiones permitidas. Botones
  **Aprobar todo** y **Rechazar todo**.
- **Trazas**: últimos turnos, herramientas usadas, `trace_id` y enlace a Langfuse.
- **Documentos**: índice de la documentación interna cargada.

## Estructura

```
app.py                 Interfaz Gradio
streamlit_app.py       Interfaz Streamlit (Streamlit Community Cloud)
agent/                 Configuración, RAG BM25, herramientas, agente y trazas
data/docs/             8 documentos internos de Aurora Tech
data/registro/         solicitudes.jsonl, incidencias.jsonl, correos.jsonl
data/salidas/borradores/  Borradores Markdown generados
data/trazas/           Registro local de trazas
scripts/               check_setup.py, demo_cli.py, reset_demo.py y deploy_hf.py
tests/                 Tests offline de RAG, almacén, herramientas y HITL
docs/MEMORIA.md        Documento de la asignatura (PLN, arquitectura, límites)
docs/GUION_VIDEO.md    Guion escena a escena
```

## Cómo funciona, en una frase

El modelo interpreta la petición, decide si necesita documentación (`buscar_documentos`),
y cuando la respuesta exige una acción llama a una herramienta con argumentos
estructurados; DeepAgents pausa antes de ejecutarla, la interfaz pide aprobación humana y,
solo entonces, la herramienta escribe el registro y el borrador.

## Trazas y evaluación

Cada turno se envía a Langfuse con `session_id`, `user_id` y etiquetas
`aurora-tech`, `asistente-interno` y `demo`. En la traza se ven la llamada al modelo, las
herramientas, la interrupción y la reanudación tras la aprobación. Si no hay claves, el
panel de trazas muestra el resumen local.

La validación en vivo con las seis peticiones y los `trace_id` obtenidos está documentada
en `docs/MEMORIA.md` (§6.4).

## Despliegue elegido: Streamlit Community Cloud (gratuito)

Hugging Face exige ahora una suscripción **PRO** para alojar Spaces de Gradio/Docker en
CPU gratuita (la API devuelve `402 Payment Required`). Por eso la demo pública usa
Streamlit Community Cloud, que es gratuito y acepta Streamlit como interfaz.

1. Entra en https://share.streamlit.io e inicia sesión con GitHub.
2. **New app** → repositorio `masusforguez/aurora-tech-asistente`, rama `main`,
   archivo principal `streamlit_app.py`.
3. En **Advanced settings**, selecciona Python 3.12 y pega los secrets en formato TOML:
   ```toml
   OPENROUTER_API_KEY = "sk-or-v1-..."
   OPENROUTER_MODEL = "nvidia/nemotron-3-ultra-550b-a55b:free"
   LANGFUSE_PUBLIC_KEY = "pk-lf-..."
   LANGFUSE_SECRET_KEY = "sk-lf-..."
   LANGFUSE_BASE_URL = "https://cloud.langfuse.com"
   ```
4. Pulsa **Deploy** y espera al build.
5. La URL será similar a `https://<usuario>-aurora-tech-asistente.streamlit.app`.
   Puedes fijar un subdominio desde la configuración de la app.

Streamlit Cloud instala `requirements.txt` y ejecuta `streamlit_app.py`. La app copia los
secrets a variables de entorno antes de cargar `agent/config.py`.

## Alternativa: Hugging Face Spaces (requiere PRO)

> La cuenta gratuita de Hugging Face ya no permite crear Spaces de Gradio o Docker en
> CPU gratuita; la API responde `402`. El script sigue disponible para cuentas con PRO.

El script `scripts/deploy_hf.py` automatiza el despliegue:

1. Crea un token **Write** en Hugging Face y guárdalo en `.hf_token`.
2. Ejecuta `python scripts/deploy_hf.py`.
3. El script crea el Space público, configura los secrets de OpenRouter y Langfuse,
   sube el proyecto y genera el `README.md` del Space con el frontmatter necesario
   (el README de GitHub se mantiene limpio).
4. Espera a que termine el build y muestra la URL.

También puedes crear el Space a mano, pero entonces tendrás que añadir el frontmatter
de Hugging Face al README del Space.

> `MemorySaver` guarda las conversaciones en memoria del proceso. Al reiniciar el Space
> se pierden los hilos abiertos; los registros de `data/` también son efímeros salvo que
> se configure almacenamiento persistente. Es suficiente para la demostración.

## Privacidad y límites

- No se envían correos ni se notifica a nadie: solo se escriben borradores locales.
- No se deben introducir datos personales reales de clientes en la demo.
- El agente no sustituye una decisión de RRHH, IT o Seguridad.
- RAG léxico (BM25): muy fiable con términos exactos, pero no captura sinónimos que no
  aparezcan en los documentos. Ver `docs/MEMORIA.md` para las mejoras previstas.

## Entrega

- Repositorio con código y `docs/MEMORIA.md`.
- Agente desplegado en Streamlit Community Cloud (o Space de Hugging Face con PRO).
- Vídeo corto siguiendo `docs/GUION_VIDEO.md`.
- Enlace público a varias trazas de Langfuse.
