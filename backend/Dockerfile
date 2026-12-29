FROM python:3.14.10-slim-trixie

# Pango dibuja el texto de los informes; las fuentes sustituyen a Helvetica y a las que elija cada marca
RUN apt-get update \
 && apt-get install -y --no-install-recommends libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 \
      fonts-liberation fonts-dejavu-core tzdata \
 && rm -rf /var/lib/apt/lists/*

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv

# Montados y no copiados: los paquetes descargados no deben ocupar sitio en la imagen
RUN --mount=type=bind,source=backend,target=/tmp/b \
    pip install --no-cache-dir --no-index --find-links=/tmp/b/wheels -r /tmp/b/requirements.txt

# Lo compila ./portal.sh construir
COPY --chmod=0755 lector/target/release/lector-logs /usr/local/bin/

RUN useradd -r -u 10001 -m portal && mkdir -p /data && chown portal:portal /data

COPY --chmod=0755 backend/app ./app
COPY --chmod=0755 backend/informes /informes
# El mismo logo que la interfaz
COPY --chmod=0755 frontend/public/logo-vertical.svg /informes/
COPY --chmod=0755 tipos /tipos
# Una definición incorrecta detiene la construcción del paquete
RUN python -m app.cli tipos

USER portal
EXPOSE 8000
CMD ["uvicorn", "--factory", "app.main:crear_app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
