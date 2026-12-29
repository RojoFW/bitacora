# Qué campos guardar

Usa **el mismo nombre para el mismo dato** en todos los tipos: así un panel sirve de un tipo a otro. Solo minúsculas, números y
`_`, sin acentos. Si el dato no está en la lista, elige un nombre claro en español y agrégalo aquí.

| Asunto | Campos |
| --- | --- |
| Conexión | `ip_origen`, `puerto_origen`, `ip_destino`, `puerto_destino`, `protocolo`, `aplicacion`, `interfaz`, `vlan` |
| Decisión | `accion` (en lenguaje natural: Permitido, Bloqueado, Acceso fallido), `resultado` (valor original), `codigo` |
| Quién | `usuario`, `equipo` (el que genera o al que afecta el evento), `mac`, `grupo` |
| Alerta | `firma`, `firma_id`, `categoria`, `gravedad`, `mitre_tactica`, `mitre_tecnica`, `cve`, `malware` |
| Cortafuegos | `regla` (el identificador que no cambia), `regla_numero` (su posición), `sentido` (Entrada, Salida), `motivo`, `ip_version`, `paquete_bytes` (tamaño de un paquete), `tcp_indicadores`, `icmp_tipo` |
| Tráfico | `bytes_enviados`, `bytes_recibidos`, `paquetes_enviados`, `paquetes_recibidos`, `duracion` (segundos) |
| Navegación | `sitio`, `url`, `metodo`, `agente`, `referencia`, `tipo_contenido`, `dns_consulta`, `dns_tipo`, `dns_respuesta` |
| Archivos | `archivo`, `archivo_tipo`, `archivo_bytes`, `archivo_md5`, `archivo_sha256` |
| Programas | `proceso`, `programa` |
| Correo | `correo_remitente`, `correo_destinatario`, `correo_asunto` |

Excepciones ya en uso, que no se renombran: `origen` y `puerto` en `linux`; `equipo`, `bytes` y `duracion_ms` en `squid`.

- `numeros`: solo lo que se sumará o comparará (bytes, paquetes, duraciones). Puertos, códigos e identificadores van como texto.
- `identidad`: el campo con el nombre del equipo que genera el log (`sensor`, `equipo`), si lo trae. Con él, el portal avisa
  cuando un archivo parece de otra institución. No uses uno que cambie en cada evento, como una IP de origen.
- **No guardes** contraseñas, cookies, tokens, cabeceras de autorización, órdenes con argumentos ni el cuerpo de los mensajes. En
  texto, no los captures. De una URL, guarda la ruta sin parámetros salvo que el tipo sirva para detectar ataques web.
- Deja fuera lo que no aporta: contadores internos, textos repetidos o la línea completa.
- Si una versión del equipo cambia de sitio un dato, pon las dos rutas: `campo: [nueva.ruta, vieja.ruta]`.
