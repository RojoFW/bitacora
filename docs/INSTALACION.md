# Instalar y mantener el portal

Hay dos formas de instalar, con el mismo resultado: **con el paquete**, que lo lleva todo, también Docker, y no necesita internet; o **desde el código**,
que descarga y construye en el propio servidor. Cómo se usa el portal está en `GUIA.md`.

## Antes de empezar

- **Servidor:** Linux x86-64 con systemd. Como mínimo, 2 núcleos, 4 GB de memoria y 60 GB de disco; mejor, 4 núcleos, 8 GB y un SSD.
- **Disco:** unos 20 GB más 2,4 veces los logs que se reciben en un mes entre todas las instituciones. Es una estimación hecha con datos generados.
- **Nombre y certificado:** un nombre que apunte al servidor y su certificado en formato PEM. Para probar no hacen falta.
- **Entrada:** puertos TCP 80 y 443, conservando la IP de origen de cada visitante. El portal limita los intentos de contraseña por dirección: si
  todas llegan con la misma, los fallos de una persona bloquean a las demás.
- **Salida:** solo para Telegram (TCP 443) o para el servidor de correo, si se usan.

## Instalar con el paquete

Hace falta un Linux x86-64 con systemd, como Debian o Ubuntu, y `sudo`.

```sh
tar xf bitacora-*.tar && cd bitacora-*/
cp /ruta/portal.crt /ruta/portal.key certs/   # el certificado de la empresa, si ya lo tienes
sudo ./portal.sh instalar
```

Pregunta el nombre del portal y los datos del bot, y al terminar muestra la dirección y la contraseña temporal del usuario `admin`. Si el servidor no
tiene Docker, lo instala; si ya lo tiene, usa el suyo y no lo cambia.

Las respuestas quedan en `.env`, donde está explicada cada opción. Tras cambiar algo ahí, repite `sudo ./portal.sh instalar`: los datos se conservan.

### Desde el código, con internet

Hacen falta Docker con Compose, `git`, 4 GB de memoria y unos 5 GB libres. El certificado y las preguntas son los mismos:

```sh
git clone https://github.com/RojoFW/bitacora.git bitacora && cd bitacora
sudo ./portal.sh instalar
```

Si se corta la descarga, repite la orden: continúa donde quedó. El servidor necesita salir a internet durante la instalación; con el paquete, no.

### Comprobar la primera vez

- [ ] Entra desde fuera de la empresa, por ejemplo con el móvil sin wifi. El navegador no debe mostrar ningún aviso.
- [ ] En el servidor, comprueba que se ve la IP pública del móvil:
      `sudo docker compose logs portal | grep -o '"remote_ip":"[^"]*"' | sort | uniq -c`. Si todas las visitas tienen la misma IP interna, pide a los
      administradores de red que conserven la de origen.
- [ ] Sube un `eve.json` real de Suricata y contrasta las cifras. Hasta ahora se ha probado con datos generados y con una muestra pública de alertas.
- [ ] Pasa las copias a otro disco: «Dónde se guardan», más abajo.

## Actualizar

Haz antes una copia: `sudo ./portal.sh copiar`.

**Desde el código:** `git pull` y `sudo ./portal.sh instalar`, en la misma carpeta.

**Con el paquete:**

1. Descomprime la versión nueva y copia en ella el `.env` y la carpeta `certs/` de la anterior.
2. En la nueva, `sudo ./portal.sh instalar`. Las copias siguen en su carpeta: **no borres la versión anterior si están dentro**.

## Certificado

En `certs/` van `portal.crt`, con la cadena completa, y `portal.key`, sin contraseña. El instalador comprueba que sirvan para el nombre del portal y dice
hasta cuándo valen. Si instalaste sin él, cópialo y repite la instalación.

**Antes de que caduque**, sustituye los dos archivos y repite la instalación. Si caduca, los navegadores no dejan entrar a nadie.

**Sin certificado**, para pruebas o una red interna, lo emite el propio portal y el navegador avisa de que «la conexión no es privada». Para quitar el aviso,
extrae la autoridad del portal e impórtala en cada equipo como «autoridad de certificación raíz». Dura 10 años y se conserva al actualizar.

```sh
sudo docker compose cp portal:/data/caddy/pki/authorities/local/root.crt portal-raiz.crt
```

## Red

No abras ningún puerto además del 80 y el 443. El cortafuegos del servidor (`ufw`) no filtra los puertos que publica Docker: limita el acceso en el router o en
el cortafuegos de la red.

## Copias de seguridad

El portal hace una copia cada madrugada, a las 3, o al arrancar si a esa hora estaba apagado. Conserva los siete últimos días
con copia. Si falla, el administrador lo ve en la campana y se reintenta cada hora.

```sh
sudo ./portal.sh copiar      # una copia ahora, por ejemplo antes de actualizar; no detiene el portal
sudo ./portal.sh restaurar   # muestra las que hay, pide confirmación y vuelve a la elegida
```

**Incluyen** los usuarios, las instituciones, las entregas, los avisos, los eventos y el `.env`. **No incluyen** las claves de HTTPS
ni los archivos que estaban subiéndose o por confirmar: hay que volver a subirlos.

**Dónde se guardan:** en `copias/`, junto a la instalación. Eso protege de un borrado o de una actualización fallida, pero no de una
avería del disco. Para usar otro disco o una carpeta de red:

1. Conéctala en el servidor y pon en `.env` la ruta de una carpeta solo para las copias, como `COPIAS_RUTA=/mnt/respaldo/portal`.
2. Si quieres conservar las que hay, llévalas allí: `sudo cp -a copias /mnt/respaldo/portal`.
3. Ejecuta `sudo ./portal.sh instalar`. Repítelo también si el disco se desconectó y lo has vuelto a conectar.

**No están cifradas** y contienen IP internas y alertas. En el servidor solo pueden leerlas root y el usuario del portal.

**Al restaurar** se comprueba la copia, se detiene el portal, se guarda el estado actual como una copia más y se cambian los datos.
Si algo falla, se vuelve al estado anterior. Las contraseñas pasan a ser las de aquel día y todos tienen que volver a entrar. También vuelven
los usuarios y las cuentas de Telegram asociadas de entonces: si quitaste alguno después, vuelve a quitarlo.
Hace falta espacio libre para los datos restaurados y 1 GB más.

**En otro servidor:** descomprime el paquete, deja en él la carpeta `copias/` completa (o pon su ruta en `COPIAS_RUTA`) y ejecuta
`sudo ./portal.sh instalar` y `sudo ./portal.sh restaurar`. El `.env` guardado no se aplica solo, porque la IP puede ser otra: está en
`dias/<fecha>/configuracion.env`. Los navegadores mostrarán de nuevo el aviso del certificado si lo emitía el portal.

## Bot de Telegram (opcional)

Avisa del plazo, de los atrasos y de las entregas, y envía el informe de cada mes. Los logs nunca se entregan por Telegram.

1. En Telegram, abre **@BotFather** (el de la marca azul), envía `/newbot` y copia el **token**. Después `/setjoingroups`, elige el bot y «Disable».
2. En https://my.telegram.org, «API development tools», crea una aplicación y copia su `api_id` y su `api_hash`. Sirven para comprobar que existe el
   usuario de Telegram que escribe el administrador; la consulta la hace el bot. Son opcionales: sin ellos se reconoce a cada persona cuando escribe.
3. Escríbelos cuando los pida el instalador. Si el portal ya está instalado, ponlos en `.env`, en `BOT_TOKEN`, `API_ID` y `API_HASH`, y repite
   `sudo ./portal.sh instalar`. Quien tenga el token controla el bot: no lo envíes a nadie.
4. El administrador escribe la cuenta de quien vaya a usarlo al crear su usuario, o en «Usuarios» si ya existía. La suya, en el engranaje, «Telegram».
5. **Cada persona abre el bot y pulsa «Iniciar».** Hasta entonces Telegram no deja que el bot le escriba. A quien no esté asociado no le contesta.

**Lo que envía el bot pasa por los servidores de Telegram.** Los avisos solo dicen institución, mes y estado; los informes incluyen IP y firmas de alertas.
Con `TELEGRAM_INFORMES=no` el bot solo da avisos. **Apagarlo:** deja vacío `BOT_TOKEN` y ejecuta `sudo ./portal.sh instalar`; las cuentas se conservan.
**Si el token se filtra**, pide otro a @BotFather con `/revoke`, cámbialo y ejecuta `sudo ./portal.sh instalar`.

| En `docker compose logs bot` | Qué revisar |
| --- | --- |
| `BOT_TOKEN no es válido` | El token, o si se pidió otro |
| `otro programa está usando este bot` | Hay dos portales con el mismo token: detén uno |
| `sin mensajes de Telegram: 0 …` | La salida a internet. Se reintenta solo |
| `no se pudo comprobar un usuario` | `API_ID` y `API_HASH`. Con `FloodWaitError`, demasiadas consultas: espera |
| `no se contesta a una cuenta sin asociar` | Alguien ajeno escribió al bot, o falta su cuenta en «Usuarios» |

## Correo (opcional)

Sirve para enviar por correo los informes que programa el administrador. Los avisos no se envían por correo. Hace falta un servidor de correo ya existente, como el
de la empresa; el portal no incluye ninguno.

1. Pide a quien lo lleva el nombre del servidor, el puerto, una cuenta para el portal y la dirección del remitente.
2. Escríbelos en `.env` y ejecuta `sudo ./portal.sh instalar`, que comprueba la conexión y la cuenta sin enviar nada:

```sh
CORREO_SERVIDOR=correo.example.com
CORREO_PUERTO=587
CORREO_SEGURIDAD=starttls          # o ssl, normalmente con el puerto 465
CORREO_USUARIO=portal@example.com
CORREO_CLAVE='la contraseña'
CORREO_REMITENTE=portal@example.com
```

3. En el portal, engranaje, «Informes automáticos»: programa uno y pulsa «Enviar ahora».

**Sin cifrado:** `CORREO_SEGURIDAD=no`, normalmente con el puerto 25, solo si el servidor está en la red de la empresa y no pide contraseña. El informe viaja legible.
**Apagarlo:** deja vacío `CORREO_SERVIDOR` y repite la instalación. Los envíos programados se conservan, pero no salen.

Lo envía el contenedor del bot, que se inicia aunque no uses Telegram. Si falla, el motivo está en `sudo docker compose logs bot`:

| Mensaje | Qué revisar |
| --- | --- |
| `usuario o contraseña no admitidos` | `CORREO_USUARIO` y `CORREO_CLAVE`. Algunos servicios piden una contraseña de aplicación |
| `certificado no válido` | El servidor usa un certificado propio o vencido: tiene que ser de una autoridad reconocida |
| `TimeoutError`, `ConnectionRefusedError` | El nombre, el puerto o el cortafuegos |
| `destino no admitido` | La dirección, o que esa cuenta no puede enviar fuera de la empresa |

## Tareas del servidor

| Tarea | Comando |
| --- | --- |
| Crear otro administrador | `sudo ./portal.sh admin USUARIO`. Muestra una contraseña temporal, que cambiará al entrar |
| Quitar un administrador | `sudo ./portal.sh quitar-admin USUARIO`. Deja de entrar en ese momento, también desde Telegram. El último no se puede quitar |
| Restablecer la contraseña de un administrador | `sudo docker compose exec backend python -m app.cli restablecer USUARIO` |
| Ver registros | `sudo docker compose logs -f backend` |
| Detener | `sudo docker compose down` (los datos se conservan; **no** uses `-v`) |
