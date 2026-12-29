# Tipos de log

Lo que hay en `tipos/` está **activo**: aparece en el portal y todas las instituciones deben entregarlo cada mes. Lo de
`tipos-preparados/` está listo y probado, pero no se instala. **Para activarlo**, mueve su carpeta a `tipos/` y sigue
desde el paso 6 de «Agregar un tipo».

Cada carpeta es un tipo de log y su nombre es el identificador (minúsculas y números, por ejemplo `firewall`).
El mismo dashboard genera la pantalla y el informe PDF.

| Tipo | Estado | Archivo que se sube |
| --- | --- | --- |
| `suricata` | Activo | `eve.json` |
| `squid` | Preparado | `access.log` con el formato original de Squid |
| `linux` | Preparado | `/var/log/auth.log` (Debian, Ubuntu) o `/var/log/secure` (Red Hat) |
| `pfsense` | Preparado | `/var/log/filter.log` en formato BSD (*Status > System Logs > Settings*), con el registro activado en las reglas que interesen |

**El mes sale de las fechas del log, no se elige.** Si el archivo trae varios, se guarda el que tiene más eventos y se avisa de
cuántos quedan fuera. Se admite comprimido en `.gz`. Si el equipo reparte el mes en varios archivos, se suben uno a uno con
«Agregar a lo que hay» o se unen antes: `zcat -f access.log* > noviembre.log`.

## Agregar un tipo

Un agente puede hacerlo con la skill `agregar-tipo-de-log`: «Agrega los logs de X, la muestra está en RUTA; el cliente quiere ver…».
A mano, los pasos son estos:

1. Copia `tipos-preparados/linux/` con el nombre nuevo, dentro de `tipos-preparados/`; al terminar, muévela a `tipos/` si va a estar activa. Si el log es JSON, usa `extraer` en lugar de `patrones`.
2. **`lector.yaml`:** cómo se lee cada línea.
3. **`dashboard.yaml`:** pon el `nombre` y los paneles. El `nombre` es lo que leen los usuarios en el portal, las
   notificaciones y los informes (hasta 40 letras): mejor «Conexiones bloqueadas» que «Firewall».
4. Agrega un ejemplo real a `backend/pruebas/test_lectores.py`: una prueba falla si falta.
5. Pruébalo con un archivo real: `python3 .claude/skills/agregar-tipo-de-log/scripts/probar_tipo.py CARPETA muestra.log`
6. Sube el número de `VERSION`, ejecuta `./portal.sh preparar` e instala el paquete. El tipo aparece solo en la barra.

**Guarda desde el principio todos los campos que puedan servir.** El archivo original se borra al procesarlo: un panel nuevo
puede usar cualquier campo ya guardado, pero uno que se agregue después solo tendrá datos en las entregas siguientes.

## `lector.yaml`

| Clave | Para qué |
| --- | --- |
| `fecha` | Campo con la fecha. Admite ISO con zona horaria, segundos desde 1970 y syslog sin año (`Nov  3 10:00:00`): se toma el más reciente que no sea un mes futuro |
| `requeridos` | Campos que debe tener toda línea válida. Con más de un 1 % de líneas no válidas se rechaza el archivo |
| `patrones` | **Log de texto:** expresiones regulares con `(?P<campo>...)`. Vale la primera que coincide con la línea completa |
| `extraer` | **Log JSON:** `campo: ruta.en.el.json`; un número elige un elemento de una lista (`hosts.0.name`). Con varias rutas entre corchetes vale la primera con dato |
| `reglas` | `si` (campo: expresión) y `poner` (campo: valor). Se aplican todas en orden: la última gana |
| `numeros` | Campos que se guardan como número entero; el resto, como texto de hasta 1024 letras |
| `identidad` | Opcional: campo con el nombre del equipo. Avisa si un archivo viene de uno distinto al de las entregas anteriores |

Los campos que empiezan por `_` solo sirven a las reglas y no se guardan. No captures contraseñas ni órdenes completas.

### Expresiones regulares

Las comprueba Python al cargar el tipo y las aplica el lector, en Rust (`fancy-regex`): tienen que valer en los dos. Lo habitual
funciona igual, incluidos `(?!...)`, `(?<=...)` y `(?P=campo)`. Si algo no vale, `probar_tipo.py` y la construcción lo dicen. Cuidado con esto:

- Dentro de unos corchetes, escribe `\[`, `\&`, `\~` y `\-` con la barra. `[a[]` da error, y `&&` o `~~` significan otra cosa **sin avisar**.
- No uses `[[:alpha:]]`, `\N{...}` ni `(?a:...)`: no significan lo mismo o no existen en uno de los dos.
- Evita las repeticiones anidadas, como `(a+)+`: el lector se rinde y cuenta la línea como no reconocida.

## Paneles

| `tipo` | Muestra | Campos propios |
| --- | --- | --- |
| `total` | Una cifra | |
| `por_dia` | Barras por día | |
| `top` | Los valores más frecuentes | `campo`, `limite` (1 a 20) |

Todos llevan `titulo` y admiten `filtro` (`campo: valor`) y `color` (`marca` o `alerta`; `alerta`, solo para seguridad).
`ayuda` es una frase corta que explica el panel a quien no conoce los logs. `nombres` (`valor: texto`) da un nombre legible a los valores de un `top`.
En pantalla, cada `total` se pulsa para ver los `por_dia` y los `top` que tienen su mismo `filtro`; los que no tienen pareja se ven siempre. Pulsar un valor
de un `top` filtra todo el dashboard por su `campo`.
Otro tipo de panel exige programarlo en `dominio/tablero.py`, `infraestructura/eventos.py`, `Tablero.vue` e `informes/base.html`.
