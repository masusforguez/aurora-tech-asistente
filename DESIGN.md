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
| Fondo principal | `#111315` |
| Superficie | `#1c1e21` |
| Navegación | `#0b0d10` |
| Azul marino | `#111c2a` |
| Texto principal | `#e6e2d9` |
| Acento y selección | `#aa925c` |
| Tipografía | Sans serif del sistema |

El grafito y el negro son la base para reducir el brillo. El azul marino se reserva para el
encabezado de marca y algunos controles; el oro apagado señala el logo, los bordes y los
estados de selección sin dominar la pantalla.

## Composición e interacción

- Contenido alineado a la izquierda, con un ancho de lectura limitado.
- Las sugerencias se agrupan por área de trabajo, en superficies grafito con un borde dorado
  discreto que se acentúa al pasar el puntero.
- Las aprobaciones aparecen junto a la conversación y muestran sus argumentos antes de
  permitir la decisión.
- La barra lateral oscura agrupa el selector de empleado, los documentos y las trazas; los
  detalles del modelo se mantienen plegados.
- Los botones tienen un área táctil mínima de 44 px y conservan el foco visible.
- Los botones tienen una transición breve al pasar el puntero. No se carga Motion: la app
  es Streamlit, y CSS cubre ese gesto simple con soporte para `prefers-reduced-motion`.
- No se añaden datos de marca ni afirmaciones de producto no proporcionados.
