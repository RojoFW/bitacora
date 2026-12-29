<p align="center">
  <img src="frontend/public/logo-vertical.svg" alt="Bitácora" width="150">
</p>

<p align="center">Portal para reunir, consultar y comparar los logs de seguridad de varias instituciones.</p>

## Descripción

Revisar logs a mano es lento, y más cuando llegan de muchos sitios. Con Bitácora, cada institución sube los suyos una vez al mes y los ve en un
dashboard. Quien administra los ve todos, sabe quién falta por entregar y saca los informes.

- **Dashboard** con alertas, eventos y comparación con el mes anterior. Al pulsar una fila se filtra todo.
- **Entregas mensuales** con plazo, recordatorios y avisos de atraso.
- **Informes en PDF**, a mano o programados.
- **Telegram y correo**, opcionales.
- **Copia de seguridad diaria** y restauración con una orden.
- **Instalación sin internet**, con un solo archivo.

Hoy lee los `eve.json` de **Suricata**. Squid, accesos a Linux y pfSense están preparados en `tipos-preparados/`, sin activar.

Está hecho con FastAPI, DuckDB, SQLite, Vue 3, Caddy y un lector de logs en Rust. Todo corre en Docker, en un solo servidor.

## Instalación

Necesitas un Linux x86-64 con Docker y Compose, `git`, 4 GB de memoria y unos 5 GB libres.

```sh
git clone https://github.com/RojoFW/bitacora.git
cd bitacora
sudo ./portal.sh instalar
```

El instalador te pregunta lo necesario y, al terminar, muestra la dirección y la contraseña temporal del usuario `admin`. La primera vez descarga
cientos de MB. Para actualizar: `git pull` y la misma orden; los datos se conservan.

**¿El servidor no tiene internet?** Prepara el paquete en otro equipo con `./portal.sh preparar`, llévate el archivo que deja en `paquete/` y, en el servidor:

```sh
tar xf bitacora-*.tar && cd bitacora-*/
sudo ./portal.sh instalar
```

El certificado, las copias, Telegram y el correo se explican en la [guía de instalación](docs/INSTALACION.md).

## Uso

1. Entra como `admin` y crea una institución con su primer usuario.
2. Esa persona entra y sube su archivo de logs.
3. El dashboard se llena solo y el informe queda listo para descargar.

El resto está en la [guía de uso](docs/GUIA.md).

## Contribución

Se agradecen los errores reportados, las ideas y el código. En [CONTRIBUTING.md](CONTRIBUTING.md) está cómo hacerlo.

## Licencia

[MIT](LICENSE). Puedes usarlo, cambiarlo y compartirlo si conservas el aviso de autoría.
