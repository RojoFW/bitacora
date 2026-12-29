# Contexto — Portal de análisis de logs

Las reglas de **identidad visual** están en `docs/IDENTIDAD.md` y son obligatorias; aquí solo se
documenta la arquitectura.

## Qué hace

Cada institución (sucursal) sube sus logs una vez al mes y los consulta en un dashboard filtrado a lo suyo.
El administrador ve todas las instituciones, las crea (cada una con su primer usuario), fija el plazo de
entrega y recibe avisos de atrasos. Tanto el administrador como el cliente exportan un informe PDF.
El único tipo de log activo es Suricata. Squid, Linux y pfSense esperan en `tipos-preparados/`; se activan moviéndolos a `tipos/`.

## Decisiones en vigor (plan aprobado)

- Se exige el **mes anterior**, con plazo hasta el **día 5** (lo ajusta el administrador, 1–28).
- **El mes sale de las fechas del log**, nunca de quien lo sube.
- **Los meses se entregan en orden, sin huecos**, también para el administrador (`Calendario` en `dominio/plazos.py`). El cliente entrega
  el más antiguo que debe; el administrador, cualquiera de los que se guardan, siempre que no deje un hueco. No se deben los meses
  anteriores al alta; hacia atrás se añaden de uno en uno. Un tipo de log nuevo se exige desde que se activa.
- Antes de guardar se muestra qué trae el archivo si hay algo que decidir: días sin datos, eventos de otros meses, un equipo distinto
  al habitual o un mes que ya tiene datos (reemplazar o agregar sin repetir). El administrador lo ve siempre.
- Los datos se guardan **12 meses**; lo más antiguo se borra solo. La barra enseña un año, de enero a diciembre, y dos flechas
  pasan al otro año guardado (`aniosGuardados`) sin cambiar el mes que se está viendo.
- **Varios usuarios por institución**, todos con los mismos permisos: actúan en su nombre. Los crea, restablece y quita solo el
  administrador (`aplicacion/usuarios.py`). Los administradores se crean (`./portal.sh admin USUARIO`), se quitan (`quitar-admin`, nunca el último) y se restablecen
  (`python -m app.cli restablecer USUARIO`) solo en el servidor.
- **Se compara solo con el mes anterior**, en todos los paneles y en el PDF: el mes completo o los mismos días, y las mismas instituciones en ambos.
  Sin tendencias de varios meses.
- Cada cifra (Alertas, Eventos) tiene su gráfico y sus dos listas, con una frase que las explica. Pulsar una fila, o arrastrar sobre los días, filtra todo el dashboard. El PDF aplica los días, no los filtros de las listas.
- **Un aviso leído desaparece**, solo para quien lo leyó. Los atrasos y el fallo de la copia siguen hasta que se resuelven.
  Un usuario nuevo no ve las entregas ni los rechazos anteriores a su alta.
- **Al estrenar la contraseña temporal no se pide la actual**: solo la nueva y su repetición. Después, siempre.
- **Configuración es una lista de filas iguales** (`Configuracion.vue`): nombre y valor actual, por grupos (entregas, informes automáticos, tu cuenta). Cada fila abre
  una ventana (`Modal.vue`) con solo sus campos. Un ajuste nuevo es una fila más con su ventana, no otro panel ni un campo suelto. El cliente, que solo puede
  cambiar su contraseña, abre esa ventana desde la barra.
- **Barra:** primero lo que se hace con los datos que se ven (subir, exportar) y, tras un hueco, lo de todo el portal, con salir al final. Todo iconos, sin texto.
- **Textos de la interfaz:** solo valores, requisitos y consecuencias. Nada que repita lo que ya dice el título, el campo o el botón.
- Sin análisis escrito por IA. Recordatorio al cliente 3 días antes del plazo.
- **Copia diaria** a las 3 en una carpeta del servidor (`COPIAS_RUTA`), siete días. Restaurar es solo desde el servidor y con el portal parado.
- **Telegram, opcional: avisos e informes, nunca logs.** Subirlos por el chat se descartó por delicado. El bot es un contenedor
  más del portal (`telegram/`); con `BOT_TOKEN` vacío no arranca y la función queda oculta. Llegan en cuanto aparecen, a cualquier hora:
  recordatorio, último día (el del plazo, si faltan los logs), atraso, entrega y rechazo. Solo llevan institución, mes y estado.
  El informe es el mismo PDF del portal y sí lleva IP y firmas: con `TELEGRAM_INFORMES=no` el bot solo da avisos. Lo impone el backend (`ParaInformes`).
- **Informes programados** (`aplicacion/programados.py`): el administrador elige día (1–28), informe y destino, y cada mes sale solo el del mes anterior desde las 8.
  Por Telegram, a un usuario asociado, que nunca recibe más de lo que puede ver; o por correo, si hay `CORREO_SERVIDOR`. **El correo solo lleva estos informes, nunca avisos.**
  Si faltan los logs de esa institución o el envío falla, se reintenta hasta que acabe el mes. Con `TELEGRAM_INFORMES=no` tampoco salen por Telegram.
- **Quién usa el bot lo decide el administrador:** asocia a cada usuario su cuenta de Telegram, si la usa; al crearlo es opcional
  (`aplicacion/vinculos.py`). El bot comprueba con Telethon que exista. Si no puede, el alta sigue y se reconoce por el alias la primera vez que escribe.
  **Manda el número de la cuenta, no el alias**, que puede pasar a otra persona. A quien no esté asociado el bot no le contesta nada.
- **Un solo servidor con internet**, para que las instituciones entren desde fuera. Decidido el 2026-12-25: sustituye al despliegue aislado y a la
  pasarela de Telegram en otro servidor. `./portal.sh preparar` arma el paquete e `instalar` instala y actualiza sin descargar nada, conservando los datos. El paquete lleva Docker y Compose,
  que se instalan solo si faltan (`scripts/docker.sh`); la primera vez pregunta nombre y bot. Desde un clon del repositorio, el mismo `instalar` descarga y
  construye antes: solo pide Docker, porque Node y Rust corren dentro de él si el equipo no los tiene (`scripts/herramientas.sh`).
- **HTTPS siempre:** con el certificado de la empresa en `certs/`, que lo exige. Sin él, para pruebas, lo emite Caddy con su propia autoridad.
- **Solo el bot sale a internet**, también para el correo: se inicia si hay `BOT_TOKEN` o `CORREO_SERVIDOR`. El backend, que lee archivos ajenos, sigue sin red exterior,
  sin el token y sin la contraseña del correo. `/api/bot` no se atiende desde fuera.

- **Ramas:** `main` es la base, sin marca de ninguna empresa; cada empresa tiene la suya, con su identidad y su nombre en `VERSION` (`2.0-empresa`). Todo
  cambio que no sea de marca se hace en `main` y se pasa con `git merge main`; nunca al revés. El proyecto de Compose sigue siendo `portal_logs`: de él dependen los
  datos de lo ya instalado.

## Arquitectura

```
Navegador ─ Caddy ─┬─ archivos de la interfaz (frontend/dist, Vue 3)
                   └─ /api/ ─ backend (FastAPI)
backend ─ lee el archivo ─ guarda los eventos en Parquet ─ DuckDB los consulta
```

- **tipos/**: un lector (`lector.yaml`) y un dashboard por tipo de log; el mismo `dashboard.yaml` genera pantalla e informe.
  El lector lo aplica `lector/`.
- **lector/**: programa en Rust, `lector-logs`, que recibe el archivo y las reglas y devuelve los eventos y un recuento. El veredicto es del dominio
  (`dominio/comprobacion.py`). Se llama desde `infraestructura/lector.py`.
- **Datos** (volumen `datos`): `portal.sqlite3` (usuarios, entregas, avisos), `eventos/<tipo>/i<NNNN>/<AAAA.MM>/<subida>.parquet` y
  `entrada/`, temporal. El original se borra en cuanto se lee: solo quedan los campos de `lector.yaml`.
- **Copias** (`COPIAS_RUTA`, montada en `/copias`): `dias/<fecha_hora>/` con la base, el `.env` y `manifiesto.json` (sumas), y `eventos/`, los
  Parquet comunes a todas. `scripts/comun.sh` prepara la carpeta y deja en ella el `.env`: el contenedor no lo lee de otra forma.
- **caddy/**: entrada única, con HTTPS siempre y el tamaño máximo de archivo. Compose `name: portal_logs`.
- **Subida**: `recibiendo → comprobando → procesando → (por_confirmar → procesando) → listo`. Por confirmar, los eventos ya están en su
  Parquet, pero solo se consultan los de entregas en `listo`; se conserva tras un reinicio.

- **telegram/**: el bot, en Python, con Telethon solo para comprobar usuarios. Backend y bot se hablan por la red `interna` con `BOT_SECRETO`, que crea el
  instalador: el backend le entrega los avisos y los informes programados (`http://bot:8080`) y el bot pide a `/api/bot/`, diciendo quién escribe (`X-Cuenta`, `X-Alias`).

## Organización del código

**Backend: arquitectura hexagonal.** Las dependencias apuntan siempre hacia dentro; `test_infraestructura.py` lo comprueba.

| Capa (`backend/app/`) | Contiene | Puede usar |
| --- | --- | --- |
| `dominio/` | Reglas y modelos: períodos, plazos, copias, permisos (`Usuario.ambito`), comprobación de archivos | Solo la biblioteca estándar |
| `aplicacion/` | Un servicio por caso de uso, y `puertos.py` con las interfaces que necesita | `dominio` |
| `infraestructura/` | SQLite, DuckDB, disco, copias, scrypt, PDF, lectura de `tipos/` | `dominio` |
| `api/` | Rutas, forma del JSON y traducción de errores a HTTP | `aplicacion`, `dominio` |
| `composicion.py` | Único lugar donde se eligen las tecnologías y se conectan | Todo |

**Frontend:** `servicios/` (HTTP), `estado/` (un módulo por responsabilidad; la sesión no conoce a los demás, se
suscriben con `cuandoAbra` y `cuandoCierre`), `componentes/` por zona de la pantalla, `estilos/` y `utiles/`.

Dónde va cada cambio:

- **Permisos:** en `Usuario.ambito` y `exigir_admin`, llamados desde los servicios. Nunca solo en la ruta o la interfaz.
- **Ruta nueva:** agrégala a `RUTAS` en `test_acceso.py`; una prueba falla si se olvida.
- **Error para el usuario:** una clase de `dominio/errores.py`; su código HTTP, en `api/errores.py`.
- **Tipo de panel nuevo:** `dominio/tablero.py`, `infraestructura/eventos.py`, `Tablero.vue` e `informes/base.html`.
- **Panel lateral nuevo:** `Dialogo.vue` con `Resumen.vue` arriba y la acción en `.pie`. Una lista muestra poco y cada fila se abre en su detalle (`vistas.js`).
- **Explicar un valor de los logs:** `nombres` en `dashboard.yaml`; las firmas y las direcciones, en `utiles/descripcion.js`. Lo que no se conoce se deja como está.
- **Clase de aviso nueva:** `ClaseAviso` y `notificaciones/clases.js`. Si debe llegar a Telegram, también `CLASES` en `dominio/telegram.py` y
  `aviso` en `telegram/bot/textos.py`.
- **Algo que haga el bot:** la ruta va en `api/rutas/bot.py`, con `DelChat` (o `ParaInformes`, si salen datos de los logs), y en `DEL_BOT` de `test_acceso.py`. El bot nunca decide permisos.
- **Cambiar de tecnología:** otra clase que cumpla el puerto, elegida en `composicion.py`.

Decisiones que no se ven en el código:

- DuckDB sustituyó a Elasticsearch y Filebeat: con los mismos datos, 10 veces menos procesador y dos servicios menos.
- Cada entrega es un archivo aparte: reemplazar o borrar un mes es cambiar un archivo, sin tocar los demás.
- Agregar compara la fecha y una huella de 64 bits de cada evento, no el evento entero: así cabe en memoria.
- Las copias dejan fuera lo que está por confirmar: al agregar, ese Parquet se reescribe con el mismo nombre. El de una entrega en `listo` no cambia.
- Si una entrega se reemplaza mientras se copia, falta su archivo y se vuelve a empezar con la base de ese momento.
- La marca `.portal-copias` distingue la carpeta de copias de un disco sin conectar, que se vería como una carpeta vacía.
- Al restaurar, los datos anteriores se apartan en `restauracion-anterior/`; si sigue ahí al arrancar, es que se cortó y se devuelven.
- Leer los logs es lo único en Rust: era el único gasto real de procesador. Va como programa aparte, y no como módulo de Python, para que un archivo
  malicioso no comparta proceso con el portal. No hay una segunda versión en Python: darían cifras distintas. Las expresiones de `lector.yaml` son las de
  `fancy-regex`; `python -m app.cli tipos` las comprueba al construir. Rechaza alguna línea corrupta que la versión en Python aceptaba.
- Los avisos por enviar están en SQLite y no en Redis: se guardan en la misma transacción que el aviso, entran en las copias y son unas decenas al mes.
- Los límites de cada día los calcula Python con la zona del portal: DuckDB solo compara microsegundos.
- Los avisos de Telegram no se encolan al crearse: cada usuario asociado recibe los que ve en su campana, sin leer y posteriores al último enviado.
  Así valen las mismas reglas y no se cuenta lo que dejó de ser cierto mientras el bot no respondía.
- Los informes pasan del portal a Telegram sin tocar el disco del bot.
- Los números de institución son al azar para que un cliente no deduzca cuántas hay.

## Cómo hacer una actualización

Vale para cualquier cambio: un fallo, una función nueva o una dependencia. Sigue los pasos en orden.

1. **Sitúate.** `git status` tiene que estar limpio; si hay cambios que no son tuyos, pregunta. Trabaja en `main`, salvo que el cambio sea solo de la marca de
   una empresa. Lee «Decisiones en vigor»: si lo que piden contradice una, dilo antes de tocar nada.
2. **Entiende antes de cambiar.** Reproduce el fallo o escribe la prueba que hoy no pasa. Mira en «Dónde va cada cambio» qué archivo toca.
3. **Haz el cambio más pequeño que lo resuelva**, con su prueba. En español, con el estilo del código de alrededor. Nada de dependencias nuevas si no hacen falta.
4. **Piensa en lo ya instalado**, que tiene datos y se actualiza encima:
   - Una columna o tabla nueva se añade en `esquema.sql` **y** en `BaseSQLite.preparar`, para las bases que ya existen. Con una prueba que parta de una base antigua.
   - No renombres ni quites campos de un tipo en uso, avisos ni estados: los meses guardados conservan los nombres viejos.
   - Una opción nueva de `.env` necesita valor por defecto en `docker-compose.yml`: el `.env` del servidor no la trae.
   - No cambies `name: portal_logs` ni los nombres de los volúmenes: el portal arrancaría vacío.
5. **Prueba:** `./portal.sh construir` y `./portal.sh probar`. Si no pasa todo, no has terminado.
6. **Pruébalo instalado** si cambian la base, los scripts, Compose o las imágenes. En una carpeta fuera del proyecto, con `COMPOSE_PROJECT_NAME` propio y
   otros puertos en `.env`: instala la versión anterior, crea una institución y sube un archivo inventado, actualiza encima y comprueba que siguen las cuentas y las
   mismas cifras. Al terminar, `docker compose down -v` **solo de esa copia**. Nunca pruebes sobre una instalación real.
7. **Actualiza los documentos** que dejen de ser ciertos: `docs/GUIA.md` si cambia lo que ve el usuario, `docs/INSTALACION.md` si cambia el servidor, y este
   archivo si cambia una decisión o la arquitectura.
8. **Sube `VERSION`** antes de entregar un paquete: `2.0.1` si corrige, `2.1` si añade, `3.0` si obliga a hacer algo a mano al actualizar. Dos paquetes
   distintos nunca llevan el mismo número: las imágenes se confundirían.
   La 2.0 es la versión oficial de cierre (2026-12-26). Los números 2.1 a 3.9 del historial fueron internos, de desarrollo, y son anteriores a ella: sus copias
   no se restauran en la 2.0, que las toma por más nuevas; hay que hacer una copia nueva después de actualizar.
9. **Commit solo si te lo piden**, con un mensaje que diga qué cambia para quien lo usa.
10. **Pásalo a cada empresa:** `git switch empresa && git merge main`. En los conflictos, lo de la marca se queda como estaba en la empresa y `VERSION` toma el
    número nuevo con su nombre detrás (`2.1-empresa`). Después, `comprobar_tema.py`, `./portal.sh construir` y `./portal.sh probar` en esa rama.
11. **Publicar** (`git push`, etiqueta o paquete en GitHub) **solo cuando lo pida el usuario**: `git tag v2.1 && git push origin main v2.1`, y el paquete con
    `gh release create v2.1 paquete/bitacora-2.1.tar`. Las ramas de empresa llevan su marca: comprueba quién puede ver el repositorio.
12. **Informa** de qué cambia, qué has probado y qué no, y si hay que hacer algo a mano en el servidor.

**Nunca subas al repositorio** `.env`, `certs/`, copias, paquetes ni logs, ni siquiera de ejemplo si son reales. `.gitignore` ya los deja fuera: no uses `git add -f`.

**Para actualizar una dependencia**, cambia su versión exacta donde esté (`backend/requirements.txt`, `telegram/requirements.txt`, `lector/Cargo.toml`,
`frontend/package.json`, las imágenes en `scripts/` y los `Dockerfile`), regenera el archivo de bloqueo y ejecuta `./portal.sh preparar`. De una en una, y
solo por un fallo, una vulnerabilidad o una función que haga falta.

## Si piden otro tipo de log o un cambio en un dashboard

Vale para «agrega los logs de X», «activa Squid», «el cliente quiere ver X» o «el portal rechaza este archivo».

1. **Usa la skill `agregar-tipo-de-log`** antes de tocar nada. Si tu herramienta no carga skills, lee
   `.claude/skills/agregar-tipo-de-log/SKILL.md` y síguela igual.
2. **Pide un archivo de muestra real.** No lo copies al proyecto ni lo envíes a ningún servicio.
3. **Guarda todos los campos útiles para seguridad**, no solo los que se muestran: el archivo original no se conserva.
4. **No actives un tipo sin confirmarlo:** todas las instituciones tendrían que entregarlo cada mes.
5. **No termines** sin probar la muestra con `probar_tipo.py`, contrastar las cifras y pasar todas las pruebas.

## Si piden un cambio de identidad

Vale para «adapta el portal a la empresa X», un logo nuevo, otros colores corporativos o un manual de marca.

1. **Usa la skill `adaptar-identidad`** antes de tocar nada. Si tu herramienta no carga skills, lee
   `.claude/skills/adaptar-identidad/SKILL.md` y síguela igual.
2. **Reúne lo necesario:** nombre de la empresa, manual, logotipo e icono en SVG, normalmente en `marca/`. Si falta algo,
   pídelo y espera; no dibujes ni inventes un logo.
3. **Protege la identidad actual:** si no está en un commit, haz una copia fuera del proyecto. No hagas commits por tu cuenta.
4. **Cambia solo la apariencia**, en los puntos de `references/puntos-del-tema.md` de la skill. La distribución, los
   textos, los permisos y los datos no cambian.
5. **`docs/IDENTIDAD.md` se reescribe** con las reglas del manual nuevo y pasa a ser la referencia. Las de la empresa anterior dejan de valer.
6. **No termines** sin 0 fallos en `comprobar_tema.py`, las pruebas pasadas y capturas y PDF mostrados al usuario.
   El paquete se genera cuando dé el visto bueno.

Los puntos nuevos donde aparezca la marca (un color, el logo, el nombre) se añaden a esa referencia y, si se puede, al comprobador.

## Al trabajar aquí

- Pruebas: `./portal.sh probar`, que las pasa todas dentro de las imágenes en poco más de un minuto. Las del backend se reparten entre cuatro procesos (`PARTE`):
  ninguna puede depender de otra. Comparten la aplicación, pero cada una tiene su propio portal y sus datos. `test_aceptacion.py` sigue los criterios A1–A6 y C1–C5; `test_acceso.py`, los de
  seguridad. Nunca con Telegram real: `telegram/pruebas/telegram_falso.py` lo imita, y `correo_falso.py`, al servidor de correo.
- Colores semánticos del dashboard: `#174a6b` de marca; naranja `#c2410c` **solo** para alertas de
  seguridad; verde y rojo claros, **solo** para el estado de las entregas en la barra; gris detrás, el mes anterior. Respetar `docs/IDENTIDAD.md`.
