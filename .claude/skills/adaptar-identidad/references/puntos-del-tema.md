# Dónde vive el tema

## Colores

Interfaz: variables de `:root` en `frontend/src/estilos/base.css`. Informe: `COLORES`, al principio de
`backend/informes/base.html`. Son dos sitios y **deben coincidir**; el script lo comprueba.

| Interfaz | Informe | Uso |
| --- | --- | --- |
| `--azul` | `marca` | Color principal: cabecera, botones, enlaces, gráficos de eventos. Lleva texto blanco encima |
| `--alerta` | `alerta` | Solo alertas de seguridad |
| `--negro` | `texto` | Texto normal |
| `--tenue` | `tenue` | Texto secundario, sobre blanco y sobre `--fondo` |
| `--linea` | `linea` | Bordes y cuadrícula |
| `--circuito` | | Líneas y bordes sobre el color principal; tienen que verse sobre él |
| `--claro` | | Texto secundario sobre el color principal, casi blanco |
| `--suave` | | Versión muy clara del principal, para fondos |
| `--fondo` | | Fondo de avisos y notas; la página es blanca |
| `--hecho`, `--atraso` | | Mes entregado y atrasado, sobre el color principal y con un signo negro encima |

`eje` (`#8b9099`), `#e6e8ec` y las sombras son grises neutros y se quedan como están. Solo cambian si el manual define una
gama de grises para fondos y líneas; un gris solo para texto va en `--tenue`. `#8b9099` está escrito en varios CSS.

Actualiza también el comentario del principio de `base.css`, que dice para qué se reserva el color de alerta.

## Tipografía

- Interfaz: `--titulos` y `body` en `base.css`; `.cuenta` en `barra.css`.
- Informe: `TITULOS` y `TEXTO` en `base.html`.
- Archivo de fuente nuevo: `.woff2` en `frontend/public/fuentes/` con `@font-face` en `base.css`; y para el PDF, `.ttf` u
  `.otf` copiado a `/usr/local/share/fonts/` en `backend/Dockerfile`, seguido de `fc-cache -f`.

## Logos

| Archivo | Dónde se ve |
| --- | --- |
| `frontend/public/logo-vertical.svg` | Acceso, marca de agua e informes (el Dockerfile lo copia al backend) |
| `frontend/public/isotipo.svg` | Icono de la pestaña |

- **Conserva los nombres**, aunque el logo sea horizontal.
- El SVG debe tener `viewBox` y el texto convertido en trazos; sin `<script>`, `<image>` externo ni `<foreignObject>`.
- **Proporción:** `aspect-ratio` de `.marca-de-agua` en `tablero.css`, igual que el `viewBox`.
- **Tamaño:** `width` de `.marca-de-agua` y del logo en `Acceso.vue`; en `base.html`, `header img`. A juego con él,
  `min-height` de `header` es la altura del logo y `padding-right`, su ancho más un margen, para que no pise el título.
- **Hueco de la marca de agua:** `.listas`, en `tablero.css`, le reserva 176 px a la derecha (`padding-right`). Si el logo ocupa más, contando
  sus 24 px de margen, se encoge el logo o se amplía el hueco.
- **Ancho mínimo y área de respeto** del manual: compáralos con esos tamaños. El script no los comprueba.
- **Fondo:** en el acceso y el informe es blanco, pero la marca de agua flota sobre los gráficos. Si el
  manual exige fondo blanco, dale `background: #fff` y `padding` con `box-sizing: content-box`; con el `border-box` general,
  el `padding` deformaría el logo.
- **Transparencia:** la marca de agua usa `opacity: .8`. Si el manual la prohíbe, quita `opacity` y también `transition`,
  que la vuelve transparente al ocultarse. `.oculta` se conserva: la aparta para leer lo que tapa.

## Nombre de la empresa

`alt` del logo en `Acceso.vue`, `MarcaDeAgua.vue` y `backend/informes/base.html`; `<title>` de los dos SVG, si lo traen (no se añade: el logo se copia intacto); la frase de la
prueba del PDF en `scripts/construir.sh`.

## Dibujos propios de la marca actual

- `Acceso.vue`: `TRAZOS`, renglones junto al acceso; su color y grosor, en `.arte svg` de `acceso.css`. Sustitúyelo por un recurso gráfico
  del manual o por un fondo liso del color principal. Ese estilo lleva `opacity`, que altera los colores: quítalo si el manual los exige exactos.
  El dibujo llena el hueco y se recorta por los lados (`slice`): si hay una superficie máxima, mírala con la ventana ancha y estrecha.
- La línea de meses (`Meses.vue`) y la de `notificaciones.css`: nodos unidos por una línea. Son neutros y pueden quedarse.

## Versión

`VERSION`: el número de la base y el nombre de la empresa, `3.0-empresa`. Da nombre a sus imágenes y a su paquete.

## Documentos

`docs/IDENTIDAD.md` se reescribe. En `AGENTS.md`, actualiza la mención al manual y los colores del final.
