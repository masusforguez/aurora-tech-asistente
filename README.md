# Proyecto 1 — Un asistente para una empresa

Asistente interno de **Aurora Tech** (empresa ficticia de consultoría tecnológica) que
resuelve dudas de RRHH e IT con la documentación interna de la empresa y prepara
acciones administrativas reales con **aprobación humana**.

Implementado con **DeepAgents + LangGraph**, RAG léxico con **BM25**, un modelo gratuito
con *tool calling* de OpenRouter (`meta/muse-ember-1.1:free` por defecto), trazas en
**Langfuse** y una única interfaz **Streamlit** que se ejecuta en local.

## Qué hace

| Petición | Qué hace el agente | Intervención humana |
|---|---|---|
| «¿Cuántos días de vacaciones me corresponden?» | Busca en el manual y responde citando documento y sección | Ninguna |
| «Quiero pedir vacaciones del 20 al 31 de julio» | Busca la política y prepara la solicitud `SOL-AAAA-NNNN` | Aprueba o rechaza el registro |
| «Mi portátil no arranca, abre una incidencia» | Clasifica la prioridad y prepara la incidencia `INC-AAAA-NNNN` | Aprueba o rechaza el registro |
| «¿Cómo se reembolsan los gastos de viaje?» | Busca en la política de gastos y cita la fuente | Ninguna |
| «Consulta el estado de la incidencia …» | Lee el registro y devuelve el estado | Ninguna |
| «Redacta un correo a mi responsable (con su dirección)» | Redacta y guarda un borrador `MAIL-AAAA-NNNN.md` | Revisa, edita y envía por su cuenta |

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
# Modelo gratuito con tool calling.
OPENROUTER_MODEL=meta/muse-ember-1.1:free
```

> El modelo por defecto usa la capa `:free` de OpenRouter, así que la demo no consume
> saldo. Los modelos gratuitos cambian de nombre y de disponibilidad con frecuencia: si
> `check_setup.py` da 404, consulta el catálogo actual y elige otro con `tools` en
> `supported_parameters`. `recursive/flint-v1.1:free` es otra alternativa gratuita, y
> `openai/gpt-4o-mini` una de pago más rápida.

Opcionalmente, crea un proyecto gratuito en [Langfuse Cloud](https://cloud.langfuse.com)
y añade `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` y `LANGFUSE_BASE_URL`. Sin claves,
las trazas se guardan en `data/trazas/trazas.jsonl` y se muestran en la interfaz.

Verifica el entorno y arranca:

```bash
python scripts/check_setup.py
streamlit run streamlit_app.py   # http://localhost:8501
```

En Windows también puedes arrancar la aplicación con `run.bat`.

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

La aplicación tiene dos áreas accesibles desde la navegación lateral:

- **Área clientes** (`pages/1_Clientes.py`): chat con accesos directos a consultas
  frecuentes en la pantalla inicial. Si una solicitud de la conversación se aprueba
  o rechaza en RRHH, al volver a esta área se añade una actualización con el estado vigente.
- **Acciones pendientes**: detalles y botones **Aprobar todo** y **Rechazar todo** en
  la conversación, visibles también en móvil.
- **Trazas**: últimos turnos, herramientas usadas, `trace_id` y enlace a Langfuse.
- **Documentos**: índice de la documentación interna cargada en la barra lateral.
- **Diagnóstico**: configuración del modelo y estado de Langfuse, plegados en la barra
  lateral para no distraer durante el uso normal.
- **Área RRHH** (`pages/2_RRHH.py`): bandeja con contadores y filtros para solicitudes
  pendientes, aprobadas y rechazadas; muestra el detalle y el historial de revisión.
  RR. HH. puede aprobar o rechazar y guardar quién revisó, la fecha y un comentario.
  Las solicitudes nuevas quedan como `pendiente_revision`; los registros antiguos con
  estado `registrada` siguen apareciendo como pendientes.

La bandeja de RR. HH. queda bloqueada hasta configurar `HR_DASHBOARD_PASSWORD` en `.env`.
Es una contraseña compartida; el nombre del revisor se guarda como etiqueta y no se
verifica como identidad. Las solicitudes se guardan en JSONL local, por lo que para uso
con datos reales hace falta autenticación individual y almacenamiento persistente externo.

Las skills de Copilot del proyecto están en `.github/skills/`. Incluyen `antislop-ui` y
`antislop-layoutmobile` de [anti-slop](https://github.com/miqdadbadjuber/anti-slop), y
`frontend-design` y `webapp-testing` de
[Anthropic Skills](https://github.com/anthropics/skills), con las licencias y recursos
que acompañan a sus repositorios. Solo afectan al trabajo de desarrollo, no a la
aplicación. La dirección visual de la interfaz está documentada en
[DESIGN.md](DESIGN.md).

## Estructura

```
.github/skills/        Skills para el trabajo de desarrollo
.streamlit/            Configuración de Streamlit
agent/                 Lógica del agente, configuración, RAG, herramientas y trazas
data/docs/             Documentos internos de Aurora Tech
data/registro/         Registros JSONL locales (solicitudes, incidencias y correos)
data/salidas/          Borradores generados
data/trazas/           Trazas locales
docs/MEMORIA.md        Memoria del proyecto
docs/GUION_VIDEO.md    Guion del vídeo de presentación
docs/arquitectura/     Diagrama HTML autónomo y SVG
pages/                 Áreas de Streamlit: clientes y RRHH
scripts/               Herramientas de comprobación, demo y reinicio
tests/                 Pruebas offline de RAG, almacén, herramientas, HITL e interfaz
streamlit_app.py       Entrada y navegación de áreas; debe permanecer en la raíz
DESIGN.md              Guía visual leída por las skills de diseño
requirements*.txt      Dependencias de ejecución y desarrollo
run.bat                Arranque local en Windows
.env.example           Plantilla de configuración; el .env real permanece local
```

Diagrama: [Arquitectura de Aurora Tech](docs/arquitectura/diagrama-arquitectura.html).

![Diagrama de arquitectura de Aurora Tech](docs/arquitectura/diagrama-arquitectura.svg)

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

La validación en vivo con las peticiones de la batería de pruebas y los `trace_id`
obtenidos está documentada en `docs/MEMORIA.md` (§6.4).

## Cómo probarlo en local

El proyecto se ejecuta en local; no requiere despliegue en la nube. Pasos desde cero:

1. Crea el entorno e instala dependencias (ver **Arranque rápido**):
   ```bash
   python -m venv .venv
   .venv\Scripts\activate          # Windows
   pip install -r requirements-dev.txt
   copy .env.example .env          # Windows (cp en macOS/Linux)
   ```
2. Rellena `.env` con tu `OPENROUTER_API_KEY` (modelo gratuito por defecto) y, si quieres
   trazas en la nube, con las claves de Langfuse. Sin claves de Langfuse, las trazas se
   guardan en `data/trazas/trazas.jsonl`.
3. Comprueba el entorno:
   ```bash
   python scripts/check_setup.py
   pytest -q
   ```
4. Arranca la interfaz:
   ```bash
   streamlit run streamlit_app.py   # http://localhost:8501
   ```
   En Windows también con `run.bat`.
5. Para la demo desde cero con identificadores `0001`: `python scripts/reset_demo.py`.
6. El área RRHH (`pages/2_RRHH.py`) pide la contraseña `HR_DASHBOARD_PASSWORD` de `.env`.

> `MemorySaver` guarda las conversaciones en memoria del proceso: al reiniciar la app se
> pierden los hilos, aunque los registros JSONL y los borradores permanecen en disco.

## Privacidad y límites

- No se envían correos ni se notifica a nadie: solo se escriben borradores locales.
- No se deben introducir datos personales reales de clientes en la demo.
- El agente no sustituye una decisión de RRHH, IT o Seguridad.
- RAG léxico (BM25): muy fiable con términos exactos, pero no captura sinónimos que no
  aparezcan en los documentos. Ver `docs/MEMORIA.md` para las mejoras previstas.

## Entrega

- Repositorio con código y `docs/MEMORIA.md`.
- Instrucciones para ejecutarlo en local (ver **Cómo probarlo en local**).
- Vídeo corto siguiendo `docs/GUION_VIDEO.md`.
- Enlace público a varias trazas de Langfuse (ver `docs/MEMORIA.md` §6.4).
