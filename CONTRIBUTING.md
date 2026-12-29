# Contribuir a Bitácora

Se agradecen los errores reportados, las ideas y el código.

- **¿Encontraste un fallo o tienes una idea?** Abre un [issue](https://github.com/RojoFW/bitacora/issues). No adjuntes logs reales: llevan
  direcciones IP y otros datos de tu red.
- **¿Quieres cambiar algo?** Haz un fork, crea una rama y abre un pull request que explique qué cambia y por qué.

Antes de enviarlo, comprueba que todo pasa:

```sh
./portal.sh construir
./portal.sh probar
```

El código y los textos están en español. La arquitectura y dónde va cada cambio están en [AGENTS.md](AGENTS.md); para añadir un tipo de log,
empieza por [tipos/LEEME.md](tipos/LEEME.md).
