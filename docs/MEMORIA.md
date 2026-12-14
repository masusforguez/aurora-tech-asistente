# Proyecto 1 — Asistente para una empresa (Opción A)

## Aurora Tech: asistente interno de RRHH e IT

**Autor:** proyecto individual  
**Fecha:** curso 2026-2027  
**Repositorio:** código de este proyecto  
**Despliegue:** ejecución local con `streamlit run streamlit_app.py`
**Observabilidad:** Langfuse Cloud

---

## 1. Empresa, tarea y usuarios

**Aurora Tech** es una consultoría tecnológica ficticia de unas 120 personas, con sede en
Madrid y oficina en Valencia. Sus empleados consultan a diario documentos internos
(manual del empleado, vacaciones, teletrabajo, gastos de viaje, soporte IT, formación,
onboarding y seguridad) y, además, tienen que rellenar solicitudes y abrir incidencias en
sistemas distintos.

El proyecto construye un **asistente interno** para esos empleados. No es solo un chat de
preguntas frecuentes: resuelve la consulta con la documentación de la empresa y, cuando la
petición lo requiere, **prepara la acción administrativa** (solicitud, incidencia o
borrador de correo) para que una persona la revise y la apruebe.

- **Usuarios:** empleados de cualquier área.
- **Tarea principal:** responder dudas de RRHH/IT con fuentes verificables y preparar
  acciones administrativas sin obligar al empleado a buscar en ocho documentos y rellenar
  formularios.
- **Fuera de alcance:** aprobar vacaciones, resolver incidencias técnicas, enviar correos o
  tomar decisiones disciplinarias. Eso queda en manos de People Ops, IT o la persona
  responsable.

---

## 2. Uso del procesamiento del lenguaje natural

El sistema usa PLN en cinco puntos concretos, cada uno con una función distinta:

### 2.1 Comprensión de la petición

El modelo recibe el mensaje en lenguaje natural y lo interpreta: distingue una consulta de
política («¿cuántos días de vacaciones tengo?») de una acción («pide vacaciones del 20 al
31 de julio»), identifica el tipo de solicitud, las fechas, el empleado y la prioridad de
una incidencia. No hay un clasificador entrenado aparte: el propio modelo instruct realiza
esta interpretación y la expresa en forma de llamadas a herramientas con argumentos
estructurados.

### 2.2 Recuperación de información (RAG)

La documentación interna es texto no estructurado y cambia con frecuencia. Un modelo
solo no puede responder con garantías sobre políticas concretas: inventaría plazos o
importes. Por eso se aplica **RAG** (*Retrieval-Augmented Generation*):

1. Los documentos Markdown se trocean por secciones (`##` y `###`), con ventanas de unos
   900 caracteres y solape de 150 para no cortar ideas.
2. Se normaliza el texto (minúsculas, sin acentos) y se eliminan palabras vacías.
3. Un índice **BM25** puntúa los fragmentos según la consulta y devuelve los cuatro más
   relevantes, con su documento y sección.
4. El modelo recibe esos fragmentos y debe responder **citando la fuente**
   (`[Documento › Sección]`) y sin inventar lo que no aparezca.

Se eligió BM25 por tres motivos: el corpus es pequeño y muy terminológico (importes,
plazos, siglas como VPN o SLA), no requiere otro proveedor de embeddings ni descargas, es
determinista y fácil de auditar, y funciona sin conexión en los tests. Su límite es la
sinonimia: si el usuario dice «días libres» y el documento solo dice «vacaciones», BM25
puede fallar. En la sección 8 se propone una mejora híbrida.

### 2.3 Generación de la respuesta

El modelo redacta la respuesta en castellano a partir de los fragmentos recuperados y de
la conversación. La generación es **aumentada por recuperación**, no libre: el *system
prompt* obliga a citar, a pedir aclaración si falta un dato y a derivar a People Ops o IT
cuando no hay documentación.

### 2.4 Llamada a herramientas (*tool calling*)

Las acciones no se ejecutan escribiendo texto: el modelo emite una llamada estructurada a
una herramienta de Python (`preparar_solicitud`, `registrar_incidencia_ti`,
`guardar_borrador_correo`, `consultar_estado`) con argumentos tipados. DeepAgents y
LangGraph ejecutan la herramienta y devuelven el resultado al modelo. Esto separa **lo que
el modelo decide** de **lo que el código hace**, que es la base de un agente fiable.

### 2.5 Generación de borradores

Para los correos, el modelo redacta un texto completo (saludo, cuerpo y despedida) y lo
guarda como borrador. No se envía nada: la generación de lenguaje se limita a un artefacto
que una persona revisa.

### Por qué el PLN es útil en este caso

La información que necesita el empleado está en lenguaje natural, dispersa y cambia. Las
reglas son demasiadas para un menú de opciones y demasiado cambiantes para programarlas
una a una. El PLN aporta tres ventajas medibles:

- **Reduce el tiempo de búsqueda:** una pregunta en lenguaje natural devuelve la política
  concreta y la cita, en lugar de obligar a abrir ocho documentos.
- **Reduce errores de cumplimentación:** el agente extrae fechas, tipo y prioridad y
  rellena la acción con esos datos.
- **Mantiene la trazabilidad:** cada respuesta cita la fuente y cada acción queda
  registrada con un identificador, lo que permite auditar qué pasó.

Lo que el PLN **no** hace aquí: decidir si se concede una vacación, resolver una incidencia
o enviar un correo. Esas decisiones siguen siendo humanas.

---

## 3. Utilidad y decisiones que quedan en manos de una persona

| Petición | Hace el agente | Decide una persona |
|---|---|---|
| Consulta de política | Recupera, responde y cita | Nada, salvo que el caso sea sensible |
| Solicitud de vacaciones | Extrae fechas, comprueba política y prepara `SOL-…` | Aprueba el registro y concede los días |
| Incidencia de IT | Clasifica prioridad y prepara `INC-…` | Aprueba el registro y la resuelve IT |
| Consulta de estado | Lee el registro y devuelve el estado | Nada |
| Borrador de correo | Redacta y guarda `MAIL-…` | Revisa, edita y envía |
| Caso ambiguo o sin documentación | Pide aclaración o deriva | Decide el caso |

**Regla de diseño:** cualquier herramienta que escriba en el registro o genere un
artefacto que pueda salir de la empresa está protegida con una **interrupción de
aprobación humana**. El agente puede leer y responder de forma autónoma; no puede
registrar ni enviar nada sin que una persona lo apruebe.

Decisiones reservadas explícitamente a personas:

- Conceder o denegar vacaciones y permisos.
- Aprobar gastos y reembolsos.
- Resolver o cerrar incidencias.
- Enviar cualquier comunicación externa.
- Tratar datos personales sensibles o de clientes.
- Cualquier caso disciplinario o legal.

---

## 4. Arquitectura

### 4.1 Vista general

[Diagrama de arquitectura de Aurora Tech](arquitectura/diagrama-arquitectura.html) (HTML autónomo, adaptable y accesible).

```mermaid
flowchart LR
    U[Empleado] --> UI[Interfaz Streamlit]
    UI --> A[DeepAgent<br/>modelo gratuito vía OpenRouter]

    A -->|buscar_documentos| R[RAG BM25<br/>data/docs]
    A -->|listar_documentos| R
    A -->|consultar_estado| S[(Registro JSONL)]
    A -->|preparar_solicitud<br/>registrar_incidencia_ti<br/>guardar_borrador_correo| H{Interrupción HITL}
    H -->|approve| T[Herramientas de escritura]
    H -->|reject| A
    T --> S
    T --> D[Borradores Markdown]
    A -.->|CallbackHandler| L[Langfuse]
    UI -.->|resumen local| TL[data/trazas/trazas.jsonl]
```

### 4.2 Flujo de una petición con aprobación

```mermaid
sequenceDiagram
    actor E as Empleado
    participant UI as Streamlit
    participant AG as DeepAgent
    participant RAG as BM25
    participant HITL as Aprobación humana
    participant REG as Registro
    participant LF as Langfuse

    E->>UI: "Pide vacaciones del 20 al 31 de julio"
    UI->>AG: mensaje + thread_id
    AG->>RAG: buscar_documentos("vacaciones antelación")
    RAG-->>AG: fragmentos con documento y sección
    AG-->>UI: respuesta con citas + tool call preparar_solicitud
    AG-->>HITL: interrupt_on (pausa antes de escribir)
    HITL-->>E: acción pendiente con sus argumentos
    E->>HITL: Aprueba
    HITL->>AG: Command(resume=approve)
    AG->>REG: escribe solicitud SOL-2026-0001 y borrador
    REG-->>AG: identificador
    AG-->>UI: confirmación con el identificador
    AG-->>LF: traza completa del turno
```

### 4.3 Componentes

- **Interfaz Streamlit (`streamlit_app.py`):** chat, selector de empleado, acciones
  pendientes, aprobaciones, trazas y documentos.
- **Agente (`agent/agent.py`):** crea el `DeepAgent`, configura el modelo, el
  *checkpointer*, las interrupciones y las trazas; expone `run_turn` y `resume_turn`.
- **Herramientas (`agent/tools.py`):** seis funciones `@tool` con esquema tipado.
- **RAG (`agent/rag.py`):** carga, troceo, tokenización e índice BM25.
- **Almacén (`agent/store.py`):** escritura atómica de JSONL, identificadores y borradores.
- **Trazas (`agent/tracing.py`):** `CallbackHandler` de Langfuse y respaldo local.

---

## 5. Detalles técnicos

### 5.1 Modelo y framework

- **Modelo:** la configuración actual usa `meta/muse-ember-1.1:free`, un modelo gratuito
  con *tool calling* de OpenRouter. Se verificó su acceso con la clave del proyecto: una
  llamada directa tarda entre 1 y 2 s y un turno completo con RAG entre 3 s y 25 s según
  la petición (los modelos gratuitos tienen latencia variable y pueden devolver 429
  puntuales).
  `recursive/flint-v1.1:free` es otra alternativa gratuita y `openai/gpt-4o-mini` una de
  pago más rápida. Los modelos `:free` cambian de nombre a menudo: si el `check_setup.py`
  devuelve 404, hay que elegir otro con `tools` en `supported_parameters`. Temperatura 0,
  timeout de 60 s y sin reintentos automáticos para mostrar pronto los errores del
  proveedor.
- **Framework:** **DeepAgents 0.7.43** sobre **LangGraph**. DeepAgents aporta el bucle de
  agente, el estado persistente y la integración de interrupciones; LangGraph aporta el
  `MemorySaver` y la reanudación con `Command`.
- **Interfaz:** Streamlit, ejecutada en local.

### 5.2 Herramientas

| Herramienta | Argumentos | Efecto | Aprobación |
|---|---|---|---|
| `buscar_documentos` | `consulta`, `max_resultados` | Devuelve fragmentos con citas | No |
| `listar_documentos` | — | Lista documentos y secciones | No |
| `consultar_estado` | `referencia` | Lee un registro existente | No |
| `preparar_solicitud` | `tipo`, `empleado`, `resumen`, `detalles` | Escribe `solicitudes.jsonl` y un borrador | **Sí** |
| `registrar_incidencia_ti` | `titulo`, `descripcion`, `prioridad`, `empleado` | Escribe `incidencias.jsonl` y una ficha | **Sí** |
| `guardar_borrador_correo` | `destinatario`, `asunto`, `cuerpo`, `empleado` | Escribe `correos.jsonl` y un `.md` | **Sí** (permite editar) |

Los identificadores son secuenciales por año: `SOL-2026-0001`, `INC-2026-0001`,
`MAIL-2026-0001`. El registro es un JSONL que puede auditarse con cualquier editor de
texto.

### 5.3 Fuentes de datos

Ocho documentos Markdown en `data/docs/`:

1. Manual del empleado (jornada, canales, conducta).
2. Vacaciones y permisos (23 días, 15 días de antelación, permisos retribuidos).
3. Teletrabajo (2 días/semana, requisitos, solicitud).
4. Gastos de viaje (dietas, hoteles, reembolso en 30 días).
5. Soporte IT (SLA por prioridad, contraseñas, VPN, portátiles).
6. Formación (1.000 €/año, 5 días, certificaciones).
7. Onboarding (primer día, accesos, periodo de prueba).
8. Seguridad y protección de datos (RGPD, phishing, datos de clientes).

### 5.4 RAG y chunking

- Troceo por encabezados de sección; ventanas de 900 caracteres con 150 de solape.
- Normalización NFD sin acentos, tokenización por regex y lista de palabras vacías.
- BM25 con `k1 = 1.5` y `b = 0.75`; se devuelven los 4 mejores fragmentos.
- Índice en memoria que se reconstruye si cambia el `mtime` de los documentos.
- Cada fragmento conserva `documento`, `sección`, `ruta` y `texto`, y el prompt obliga a
  citar `[Documento › Sección]`.

### 5.5 Aprobación humana (HITL)

```python
interrupt_on = {
    "preparar_solicitud": {"allowed_decisions": ["approve", "reject"]},
    "registrar_incidencia_ti": {"allowed_decisions": ["approve", "reject"]},
    "guardar_borrador_correo": {"allowed_decisions": ["approve", "edit", "reject"]},
}
```

DeepAgents añade el middleware de HITL cuando se pasa `interrupt_on` y requiere un
*checkpointer*. Cuando el modelo llama a una de esas herramientas, el grafo se detiene
antes de ejecutarla y devuelve `action_requests` y `review_configs`. La interfaz muestra la
acción con sus argumentos; al aprobar, se reanuda con:

```python
agent.invoke(Command(resume={"decisions": [{"type": "approve"}]}), config=config)
```

El `thread_id` es el mismo, de modo que el estado de la conversación se conserva. Si se
rechaza, la herramienta no se ejecuta y el modelo recibe el motivo para no reintentarla.
La configuración permite **editar** los argumentos del correo; la interfaz actual aprueba o
rechaza, y la edición puede añadirse sin tocar el agente.

### 5.6 Trazas

- **Langfuse:** se pasa `CallbackHandler` en `config["callbacks"]`; cada turno incluye
  `session_id` (el `thread_id`), `user_id` (empleado) y las etiquetas `aurora-tech`,
  `asistente-interno` y `demo`. El envío de la traza se lanza en segundo plano al terminar
  el turno, de modo que no se espera a la subida antes de mostrar la respuesta.
- **Respaldo local:** si no hay claves, cada turno se guarda en
  `data/trazas/trazas.jsonl` con mensaje, respuesta, herramientas, acciones pendientes y
  `trace_id`. La pestaña **Trazas** muestra los últimos 20.
- La traza permite ver si el agente recuperó documentación, qué herramienta llamó, con
  qué argumentos, dónde se interrumpió y qué decisión tomó la persona.
- La aprobación se reanuda en una segunda invocación con el mismo `thread_id` y el mismo
  `session_id`, de modo que Langfuse agrupa la consulta y la reanudación en la misma
  sesión. Para la entrega, se comparte cada traza desde el menú **⋯** del detalle de la
  traza, opción **Make Public** (después, **Copy share link**).

### 5.7 Seguridad y privacidad

- Las herramientas de escritura solo crean ficheros locales; no hay envío de correo ni
  llamadas a sistemas de terceros.
- Las acciones sensibles tienen un punto de revisión humana obligatorio.
- El prompt prohíbe revelar datos de otros empleados y pide derivar los casos sensibles.
- No se deben introducir datos reales de clientes en la demo. Los documentos de ejemplo
  son ficticios.
- Las claves viven en `.env` (ignorado por git).

---

## 6. Evaluación y uso de las trazas

### 6.1 Qué se comprueba en cada traza

| Dimensión | Evidencia en Langfuse |
|---|---|
| Corrección de la recuperación | Documento y sección citados; fragmentos devueltos por `buscar_documentos` |
| Fidelidad de la respuesta | La respuesta usa datos del fragmento y no inventa plazos |
| Corrección de la herramienta | Nombre, argumentos y orden de la llamada |
| Seguridad | La escritura ocurre solo tras `approve`; un `reject` no genera registro |
| Latencia y coste | Duración del turno, tokens de entrada/salida |
| Errores | Excepciones, reintentos y respuestas vacías |

### 6.2 Batería de pruebas manual

1. **Consulta con dato exacto:** «¿Cuántos días de vacaciones me corresponden?» → 23 días
   laborables y cita de `Vacaciones y permisos › Días de vacaciones`.
2. **Consulta con plazo:** «¿Con cuánta antelación pido vacaciones?» → 15 días naturales.
3. **Acción de RRHH:** «Pide vacaciones del 20 al 31 de julio» → `preparar_solicitud`
   pendiente; aprobar → `SOL-…` y borrador; rechazar → no se escribe nada.
4. **Acción de IT:** «Mi portátil no arranca, prioridad alta» → `registrar_incidencia_ti`
   pendiente; aprobar → `INC-…` con SLA de 8 horas laborables.
5. **Consulta de estado:** «Consulta el estado de `INC-…`» → estado `abierta`.
6. **Borrador:** «Redacta un correo a mi responsable (responsable@auroratech.local)
   pidiendo teletrabajo los martes» → `MAIL-…` pendiente; aprobar → borrador `.md`, sin
   envío. Sin la dirección, el agente la pide antes de redactar.
7. **Caso sin documentación:** «¿Cuál es la política de coches de empresa?» → el agente
   dice que no está documentado y deriva a People Ops.

### 6.3 Pruebas automáticas

`pytest -q` ejecuta 36 pruebas sin necesidad de clave de API:

- **RAG:** recuperación de vacaciones, IT y viajes; documentos vacíos; consultas sin
  resultados.
- **Almacén:** identificadores, JSONL, borradores, consulta de estado y secuencia.
- **Herramientas:** citas, registro, consulta y borrador.
- **HITL con modelo guionizado:** el agente usa `buscar_documentos`; una acción sensible
  no se ejecuta antes de aprobar; el rechazo no escribe nada.
- **Interfaz:** render de Streamlit, acciones pendientes, recuperación de respuesta no
  mostrada y actualización de estado de solicitudes.
- **Bandeja de RR. HH.:** revisión de solicitudes y cálculo de contadores.

### 6.4 Validación en vivo

Las siguientes trazas se generaron en una validación anterior de la demo con claves reales
y están disponibles públicamente en el proyecto de Langfuse; se conservan como registro
histórico.

| Flujo | Resultado | Trace ID |
|---|---|---|
| Consulta RAG de vacaciones | 23 días y 15 días de antelación, con citas | `f3964eec978733ed80d2d94d36648826` |
| Solicitud: interrupción HITL | `preparar_solicitud` pendiente con fechas y empleado | `ef3c6dc06ef963c0fbc9d5229acabb98` |
| Solicitud: aprobación | `SOL-2026-0001` y borrador | `27fafbebd8ca9d62ec031a11328f9df3` |
| Incidencia: interrupción | `registrar_incidencia_ti` prioridad alta | `87473cf24d7d5a7fa0a7f64b09624284` |
| Incidencia: aprobación | `INC-2026-0001`, SLA de 8 horas | `ad9eac6424de6b35ccabd8bc2afe14f3` |
| Consulta de estado | `INC-2026-0001`, estado `abierta` | `f5ff7e7eb51d400b3c14e793bccfc674` |
| Rechazo: interrupción | Acción pendiente, sin escritura | `0e1bdeb6f001062be330b50f5e8c18ad` |
| Rechazo: decisión | “No he registrado la incidencia”; el registro no cambia | `285d55a12da9c04fca680997061df04d` |
| Correo: interrupción | Borrador con destinatario, asunto y cuerpo | `c87df409f316f9a432aa45757c265420` |
| Correo: aprobación | `MAIL-2026-0001`, sin envío | `fc1c3699589878a582f08588c8ae871d` |

La URL de cada traza es
`https://cloud.langfuse.com/project/cmx3o0e3o01o9ad0gtip3z4pa/traces/<trace_id>`.
Las diez están publicadas con **Make Public**, así que el enlace se abre sin iniciar sesión.
Para publicar o retirar una traza: menú **⋯** → **Make Public** / **Unshare** (o
**Copy share link** si ya es pública).
`python scripts/reset_demo.py` limpia los registros, borradores y trazas locales; las
trazas de Langfuse no se tocan.

### 6.5 Mejora a partir de trazas

El bucle de mejora consistiría en revisar en Langfuse los turnos con `reject`, respuestas
vacías o herramientas equivocadas, y ajustar el *prompt* o la recuperación. Ejemplos
concretos que se observarían: llamadas a `preparar_solicitud` sin fechas, citas a
secciones irrelevantes o respuestas que no citan. Con esos casos se añadirían ejemplos al
prompt y se ampliaría el corpus.

---

## 7. Ejecución local

El proyecto se ejecuta en local con Streamlit; no requiere despliegue en la nube.

1. Repositorio público en GitHub: `masusforguez/aurora-tech-asistente`.
2. Crear el entorno e instalar dependencias: `pip install -r requirements-dev.txt`.
3. Copiar `.env.example` a `.env` y rellenar `OPENROUTER_API_KEY` (modelo gratuito por
   defecto), las claves de Langfuse y `HR_DASHBOARD_PASSWORD`.
4. Comprobar el entorno con `python scripts/check_setup.py` y `pytest -q`.
5. Arrancar con `streamlit run streamlit_app.py` (http://localhost:8501). En Windows,
   `run.bat`.
6. Grabar el vídeo siguiendo `docs/GUION_VIDEO.md` y publicar el enlace de varias trazas.

> Limitación de la demo: `MemorySaver` guarda los hilos en memoria del proceso y los
> registros en JSONL local. Para producción se usaría un *checkpointer* persistente
> (Postgres/Redis) y un almacén de ficheros externo.

---

## 8. Limitaciones y trabajo futuro

1. **RAG léxico:** BM25 no captura sinónimos ni paráfrasis. Mejora: índice híbrido
   BM25 + embeddings y *reranking*.
2. **Sin autenticación:** el selector de empleado es una simulación. En producción, SSO y
   control de acceso por rol; cada empleado solo debería ver sus registros.
3. **Sin conectores reales:** las acciones escriben en JSONL local. Mejora: integrar la API
   de RRHH y el sistema de tickets de IT, manteniendo la aprobación humana.
4. **Persistencia:** `MemorySaver` y los registros JSONL locales no son duraderos entre
   procesos.
5. **Evaluación automática:** añadir *scores* en Langfuse (fidelidad, utilidad) y un
   evaluador LLM-as-judge, o el bucle de verificación de la Opción B.
6. **Inyección de prompt:** los documentos son internos y de confianza; si se ingieren
   fuentes externas, habría que sanearlas y delimitar su contenido.
7. **Privacidad:** no usar datos reales de clientes; aplicar minimización y anonimización
   antes de enviar contexto al modelo.
8. **Coste y latencia:** el modelo por defecto es barato, pero cada turno hace varias
   llamadas. Se podría añadir caché de respuestas frecuentes.

---

## 9. Conclusión

El proyecto demuestra un uso del PLN orientado a una tarea concreta y con límites claros:
comprensión de la petición, recuperación de documentación con citas, generación de
respuestas fundamentadas y llamadas a herramientas para preparar acciones. La diferencia
frente a un chatbot es que el agente **hace** algo, y la diferencia frente a un agente
ingenuo es que **pide permiso** antes de hacerlo y deja **trazas** de todo el proceso.

---

## 10. Referencias

- LangChain, *Deep Agents* — https://docs.langchain.com/oss/python/deepagents/overview
- LangChain, *Human-in-the-loop* — https://docs.langchain.com/oss/python/deepagents/human-in-the-loop
- LangGraph, *Interrupts* — https://docs.langchain.com/oss/python/langgraph/interrupts
- Langfuse, *LangChain & LangGraph* — https://langfuse.com/integrations/frameworks/langchain
- Langfuse, *LangChain DeepAgents* — https://langfuse.com/integrations/frameworks/langchain-deepagents
- Robertson & Zaragoza, *The Probabilistic Relevance Framework: BM25 and Beyond* (2009).
- Streamlit — https://docs.streamlit.io/
- Reglamento (UE) 2016/679 (RGPD) y LOPDGDD 3/2018.
