# Bot de Telegram
FROM python:3.14.10-slim-trixie
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv
RUN --mount=type=bind,source=telegram,target=/tmp/p \
    pip install --no-cache-dir --no-index --find-links=/tmp/p/wheels -r /tmp/p/requirements.txt
COPY --chmod=0755 telegram/bot ./bot
RUN mkdir /data && chown 10001 /data
USER 10001
CMD ["python", "-m", "bot"]
