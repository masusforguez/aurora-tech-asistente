# Interfaz de Aurora Tech

## Dirección

Una herramienta interna de RRHH e IT con carácter de marca, no una página promocional.
El nombre Aurora y la petición de una corona inspiran un emblema original de tres puntas
con pequeños destellos; no existía un archivo de logo en el repositorio. La corona aparece
solo en el encabezado, como firma visual. La prioridad sigue siendo que una persona
encuentre una respuesta y revise cualquier acción antes de aprobarla.

## Tokens

| Uso | Valor |
|---|---|
| Fondo principal | `#0b111b` |
| Superficie | `#121d2b` |
| Navegación | `#080e17` |
| Texto principal | `#dce5ef` |
| Acción principal | `#4b8c89` |
| Detalle de corona | `#a88d58` |
| Tipografía | Sans serif del sistema |

El fondo azul casi negro reduce el brillo; las superficies elevadas separan el chat y las
sugerencias sin recurrir a tarjetas claras. El verde petróleo marca la acción principal y
el oro apagado queda reservado al emblema.

## Composición e interacción

- Contenido alineado a la izquierda, con un ancho de lectura limitado.
- Las sugerencias se agrupan por área de trabajo, con controles de superficie clara sobre
  un fondo azul grisáceo.
- Las aprobaciones aparecen junto a la conversación y muestran sus argumentos antes de
  permitir la decisión.
- La barra lateral oscura agrupa el selector de empleado, los documentos y las trazas; los
  detalles del modelo se mantienen plegados.
- Los botones tienen un área táctil mínima de 44 px y conservan el foco visible.
- Los botones tienen una transición breve al pasar el puntero. No se carga Motion: la app
  es Streamlit, y CSS cubre ese gesto simple con soporte para `prefers-reduced-motion`.
- No se añaden datos de marca ni afirmaciones de producto no proporcionados.
