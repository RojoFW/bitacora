# Portal: interfaz compilada (frontend/dist) y entrada única al sistema
FROM caddy:2.11.9
COPY --chmod=0755 caddy/Caddyfile caddy/interno.caddy caddy/propio.caddy /etc/caddy/
COPY --chmod=0755 frontend/dist /srv
# Con portal.crt y portal.key en certs/ se usan esos; si no, Caddy lo emite con su propia autoridad
CMD ["/bin/sh", "-c", "[ ! -f /certs/portal.crt ] || [ ! -f /certs/portal.key ] || export CERTIFICADO=propio; exec caddy run --config /etc/caddy/Caddyfile --adapter caddyfile"]
