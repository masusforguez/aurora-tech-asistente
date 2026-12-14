# Guion del vídeo — Aurora Tech Assistant (3 minutos)

## Antes de grabar

1. Rellena `.env` con `OPENROUTER_API_KEY` y las claves de Langfuse.
2. Comprueba el entorno:
   ```bash
   python scripts/check_setup.py
   pytest -q
   ```
3. Arranca la interfaz y deja una pestaña con Langfuse abierta:
   ```bash
   streamlit run streamlit_app.py
   ```
4. Ejecuta `python scripts/reset_demo.py` para empezar con identificadores `0001`.
5. Ten a mano la pestaña **Trazas** de la interfaz y el proyecto de Langfuse.

> La demo usa `meta/muse-ember-1.1:free`, un modelo gratuito con *tool calling* probado con
> RAG y con el flujo de aprobación humana. Los modelos `:free` pueden tener latencia
> variable y devolver 429 puntuales; si ocurre, reintenta el turno. Si el nombre deja de
> existir, elige otro modelo `:free` con herramientas en el catálogo de OpenRouter.

> Si prefieres grabar sin navegador, usa `python scripts/demo_cli.py`. La interfaz es más
> visual para la demo de aprobación.

---

## Escena 1 — Presentación (0:00–0:20)

**Pantalla:** portada del README o la interfaz.

**Narración sugerida:**

> «Soy [nombre] y este es el asistente interno de Aurora Tech, una consultoría ficticia de
> 120 personas. Resuelve dudas de RRHH e IT con la documentación de la empresa y prepara
> solicitudes, incidencias y correos, pero ninguna acción se ejecuta sin aprobación humana.»

**Qué se ve:** cabecera, accesos directos a consultas y barra lateral con el selector de
empleado y los paneles de documentación y trazas.

---

## Escena 2 — Consulta con RAG (0:20–0:45)

**Prompt:**

```text
¿Cuántos días de vacaciones me corresponden y con cuánta antelación debo pedirlas?
```

**Qué debe pasar:**

- El agente llama a `buscar_documentos`.
- Responde **23 días laborables** y **15 días naturales de antelación**.
- Cita `[Vacaciones y permisos — Aurora Tech › Días de vacaciones]`.

**Narración:** «La respuesta no sale del modelo: sale de la política interna, y lo vemos
porque cita el documento y la sección.»

**Si falla:** comprueba que `data/docs/vacaciones-permisos.md` está presente y que
`check_setup.py` encuentra el documento.

---

## Escena 3 — Acción de RRHH con aprobación (0:45–1:20)

**Prompt:**

```text
Quiero pedir vacaciones del 20 al 31 de julio.
```

**Qué debe pasar:**

1. El agente busca la política y prepara una llamada a `preparar_solicitud`.
2. La traza se **pausa**: aparece una acción pendiente con tipo, empleado, resumen y
   detalles.
3. La acción pendiente aparece en la conversación y se pulsa **Aprobar todo**.
4. El agente responde con un identificador `SOL-2026-0001` y la ruta del borrador.

**Qué enseñar:** el bloque **Acciones pendientes** en la conversación antes y después de
aprobar; el fichero `data/salidas/borradores/SOL-2026-0001.md`; la línea nueva en
`data/registro/solicitudes.jsonl`.

**Narración:** «El agente no ha escrito nada todavía. La aprobación es una interrupción de
LangGraph; solo al aprobar se ejecuta la herramienta.»

**Opcional:** repetir con **Rechazar todo** para enseñar que no se crea ningún registro.

---

## Escena 4 — Acción de IT (1:20–1:50)

**Prompt:**

```text
Mi portátil no arranca. Registra una incidencia de prioridad alta.
```

**Qué debe pasar:**

1. El agente prepara `registrar_incidencia_ti`.
2. Se aprueba.
3. Devuelve `INC-2026-0001` y cita el SLA de 8 horas laborables.

**Narración:** «La prioridad la propone el modelo a partir del texto, pero el registro lo
crea una herramienta determinista y solo después de que una persona lo apruebe.»

---

## Escena 5 — Consulta de estado (1:50–2:05)

**Prompt:** usa el identificador real que haya devuelto la escena anterior.

```text
Consulta el estado de INC-2026-0001.
```

**Qué debe pasar:** el agente llama a `consultar_estado`, lee el JSONL y devuelve
`abierta`, prioridad `alta`, empleado y fecha.

**Narración:** «El agente también puede leer el registro; aquí no hace falta aprobación
porque no hay escritura.»

---

## Escena 6 — Borrador de correo (2:05–2:30)

**Prompt:**

```text
Redacta un correo a mi responsable (responsable@auroratech.local) pidiendo teletrabajo los martes.
```

**Qué debe pasar:**

1. El agente redacta el correo y llama a `guardar_borrador_correo`.
2. Se aprueba.
3. Se abre `data/salidas/borradores/MAIL-2026-0001.md`.

**Narración:** «El agente no envía nada: genera un borrador para que la persona lo revise y
lo envíe desde su correo. Esta es la frontera entre asistir y actuar.»

---

## Escena 7 — Trazas en Langfuse (2:30–2:50)

**Pantalla:** expander **Trazas recientes** de la barra lateral y luego Langfuse.

**Qué enseñar:**

- El `trace_id` de uno de los turnos.
- En Langfuse: la traza con la llamada al modelo, `buscar_documentos`, la interrupción
  (HITL) y la reanudación tras la aprobación.
- Los metadatos: `session_id`, `user_id` (empleado) y tags `aurora-tech`.
- En el menú **⋯** de la traza, pulsa **Make Public** para obtener el enlace público que se
  entrega (después aparece **Copy share link**).

**Narración:** «Cada turno queda trazado. Así podemos ver qué documento se recuperó, qué
herramienta se propuso, dónde intervino la persona y cuánto costó.»

**Si no hay claves:** enseña la tabla local `data/trazas/trazas.jsonl` y explica que
Langfuse se activa añadiendo las claves al `.env`.

---

## Escena 8 — Cierre (2:50–3:00)

**Pantalla:** README o diagrama de arquitectura de `docs/MEMORIA.md`.

**Narración:** «El repositorio incluye la memoria con el uso del PLN, la arquitectura
Mermaid, los límites y las trazas. La aplicación se ejecuta en local con Streamlit y las
trazas se pueden consultar en Langfuse. Gracias.»

---

## Checklist de entrega

- [ ] Repositorio con `README.md`, `docs/MEMORIA.md` y código.
- [ ] Instrucciones para ejecutar la app en local verificadas (`streamlit run streamlit_app.py`).
- [ ] Vídeo de 3 minutos con las escenas anteriores.
- [ ] Enlaces públicos a 3–5 trazas de Langfuse (una consulta, una aprobación, un rechazo,
      una incidencia y un borrador).
- [ ] `pytest -q` en verde.
- [ ] `python scripts/check_setup.py` sin fallos (salvo Langfuse si no se usa).

## Consejos de grabación

- Graba en 1080p y con la interfaz a pantalla completa; oculta el `.env` en todo momento.
- Haz una pasada de prueba para que el registro esté limpio y los identificadores sean
  `0001`.
- Si una respuesta tarda, recorta la espera en la edición; no aceleres la parte de la
  aprobación, que es la que se evalúa.
- No muestres claves de API ni datos personales reales.
