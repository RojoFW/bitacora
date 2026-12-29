# Guía de uso del portal

El portal reúne los registros de seguridad de la red de cada institución y los muestra en un dashboard.
Esta guía es para quienes lo usan a diario. La instalación está en `INSTALACION.md`.

- [Para todos](#para-todos)
- [Si trabajas en una institución](#si-trabajas-en-una-institución)
- [Si eres administrador](#si-eres-administrador)
- [Mensajes y qué hacer](#mensajes-y-qué-hacer)

## Para todos

### Entrar

1. Abre en el navegador la dirección que te dio el administrador. Empieza por `https://`.
2. Escribe tu usuario y la contraseña temporal.
3. La primera vez, el portal te pide una contraseña nueva de al menos 10 caracteres.

La sesión dura 12 horas. Tras 8 intentos fallidos hay que esperar diez minutos.

Si el navegador avisa de que la conexión no es privada, pregunta al administrador antes de continuar.

### La barra superior

| Dónde | Para qué |
| --- | --- |
| Institución | Elegir de quién son los datos. En una institución, siempre es la tuya |
| Flecha hacia arriba | Subir un archivo de logs. También puedes arrastrarlo sobre la página |
| Flecha hacia abajo | Exportar: descargar en PDF el mes o los días elegidos |
| Campana | Entregas, atrasos y archivos rechazados. Lo que marcas como leído desaparece, solo para ti |
| Personas | Los usuarios de cada institución. Solo la ve el administrador |
| Candado | Cambiar tu contraseña. El administrador la tiene en el engranaje |
| Engranaje | El plazo, los informes automáticos, tu Telegram y tu contraseña. Solo lo ve el administrador |
| Puerta | Cerrar sesión |
| Meses | Elegir el mes, entre los doce que se guardan |

Cada mes indica cómo va su entrega: **verde** si está entregada, **rojo** si está atrasada y **hueco** si no hay nada. Un aro blanco
sin relleno es una entrega que todavía está en plazo.

Se ve un año, de enero a diciembre. Las flechas de los extremos pasan al otro año del que se guardan datos; un punto rojo en una flecha
avisa de que allí hay un atraso.
Al ver «Todas», basta con que falte una institución para que salga en rojo.

### Leer el dashboard

| Panel | Qué muestra |
| --- | --- |
| Eventos | Todo lo que registró el sistema de seguridad en el período |
| Alertas | Los eventos que se consideraron sospechosos |
| Gráfico por día | Cómo se reparten en el mes. Pasa el cursor sobre un día para ver la cifra |

Pulsa «Alertas» o «Eventos» para elegir qué se ve. Cada una tiene su gráfico y sus dos listas:

| Lista | Qué muestra |
| --- | --- |
| Direcciones con más alertas | Desde dónde salió lo sospechoso: por aquí conviene empezar a investigar |
| Alertas más repetidas | Qué se detectó. Debajo del nombre, en español, de qué clase es; si el portal no la conoce, no dice nada |
| Direcciones con más eventos | Los equipos con más actividad. Tener mucha no es malo por sí solo |
| Eventos más comunes | Qué clase de actividad hubo: conexiones, consultas de nombres, correo... |

Bajo cada dirección se indica si es un equipo de la red interna o una dirección externa.

El naranja se usa solo para las alertas.

### Ver solo una parte

- **Unos días:** arrastra sobre el gráfico, o pulsa un día. Los demás desaparecen.
- **Una dirección, una alerta o una clase de evento:** púlsala en su lista. Todo el dashboard pasa a mostrar solo lo suyo, y se pueden combinar.
- **Volver:** pulsa la × de cada filtro, encima del gráfico.

El PDF respeta los días elegidos, pero no lo elegido en las listas: siempre incluye todo.

### Comparar con el mes anterior

- **Junto a las cifras** aparece la diferencia: «20 % más que en octubre» y, debajo, la cifra de octubre.
- **En el gráfico por día**, la columna gris de detrás es lo que hubo el mismo día del mes anterior.
- **En las listas**, la barra gris de detrás es el mes anterior. En «Cambio», ▲ indica cuánto subió, ▼ cuánto bajó y «=» que no cambió.

Un aumento de alertas no siempre es un ataque: puede deberse a un equipo nuevo, a un cambio en la red o a que faltaran días.

La comparación aparece si hay datos de los dos meses. Si eliges unos días, se compara con esos mismos días. Al ver «Todas», solo si las mismas instituciones
entregaron ambos.

### Telegram

Si está activado, puedes recibir los avisos en un chat y, si tu empresa lo permite, descargar el informe de cada mes. Los logs se entregan siempre desde el portal.

**Empezar:** el administrador apunta tu usuario de Telegram al crear el tuyo del portal, o más tarde en «Usuarios». Después, abre el bot en Telegram y pulsa «Iniciar»:
hasta entonces no puede escribirte. **El bot nunca te pedirá la contraseña**: si alguien lo hace, no es él.

| Escribe | Para qué |
| --- | --- |
| `/informe` | Descargar el informe PDF de un mes: lo eliges con botones. El administrador elige también la institución, o todas |
| `/estado` | Ver qué falta por entregar |
| `/ayuda` | Recordar todo esto |

- **Avisos:** tres días antes del plazo, el último día si faltan los logs, cuando la entrega se atrasa y cuando alguien entrega o se rechaza un archivo.
  Llegan en cuanto ocurren, a cualquier hora. Si te molestan de noche, silencia el chat en Telegram.
- Los informes incluyen IP y firmas de alertas: pasan por los servidores de Telegram y quedan en el chat. No los reenvíes a quien no deba verlos.
- Si el bot responde que solo da avisos, descarga los informes desde el portal.
- **Si el bot no te contesta**, tu cuenta no está asociada a ningún usuario. Pide al administrador que la revise.
- Si solo cambias tu nombre de usuario en Telegram, todo sigue igual. Si cambias de cuenta, avisa al administrador.

## Si trabajas en una institución

Cada persona tiene su propio usuario. Todos los de una institución ven los mismos datos y pueden entregar por ella:
basta con que lo haga uno.

### Entregar los logs del mes

Cada mes se entregan los logs **del mes anterior**. El plazo aparece en la campana.

1. Pulsa la flecha hacia arriba, «Subir logs», y elige el archivo de Suricata, normalmente `eve.json`. También sirve comprimido en `.gz`.
2. No cierres la página mientras diga «Enviando». Después puedes seguir usando el portal.
3. Si no hay nada que revisar, dirá «Listo» y verás el dashboard. Si hay algo que decidir, se abrirá un resumen.

El mes no se escribe: el portal lo lee en las fechas del archivo.

### El resumen antes de guardar

| Dice | Significa |
| --- | --- |
| Solo tiene datos del 1 al 15 | El archivo no cubre todo el mes. Si tienes el resto, puedes subirlo después y agregarlo |
| Eventos de otros meses | No se guardarán |
| Puede ser de otra institución | El equipo que generó el archivo no es el habitual. Comprueba que sea el correcto |
| Ya había eventos | El mes ya tenía datos: elige entre agregar o reemplazar |

- **Agregar a lo que hay:** para completar el mes con otro archivo. Lo repetido se cuenta una sola vez.
- **Reemplazar lo que hay:** para corregir una entrega equivocada. Lo anterior se borra.
- **Cancelar:** no se guarda nada.

Hasta que elijas, ese archivo no cuenta. Si sales, el resumen vuelve a aparecer cuando entres.

### Meses atrasados

Los meses se entregan **en orden**. Si debes varios, el portal pide primero el más antiguo y no admite el siguiente hasta tenerlo.
No se deben los meses anteriores al alta de la institución.

Para corregir un mes ya entregado que no sea el último, envía el archivo al administrador.

## Si eres administrador

### Crear una institución

1. Abre el selector de instituciones y pulsa «+ Nueva institución».
2. Escribe su nombre y su primer usuario. Si esa persona va a usar Telegram, márcalo y escribe su cuenta.
3. Copia la contraseña temporal y entrégala. **No se vuelve a mostrar.**

### Usuarios de las instituciones

Pulsa el icono de las personas, «Usuarios». Están todos, por institución; arriba puedes buscar uno por su nombre o ver solo los de una. Pulsa un usuario para cambiar sus datos.

- **Agregar usuario**, al pie: crea uno para cada persona, en lugar de compartir el mismo. Si va a usar Telegram, marca «Usará Telegram» y escribe su cuenta:
  el portal comprueba que exista y muestra su nombre, para que veas que es quien crees.
- **Telegram:** cambia la cuenta de esa persona o, si lo dejas vacío, la desasocia. La anterior deja de tener respuesta del bot.
- **Crear contraseña temporal:** para quien la olvidó. Da una temporal y cierra sus sesiones. Su Telegram sigue asociado.
- **Quitar usuario:** la persona deja de poder entrar en ese momento, también desde Telegram. Lo que entregó se conserva.

**Tu propio Telegram** se escribe en el engranaje, «Telegram»: recibirás los atrasos y las entregas de todas las instituciones.

Otros administradores se crean y se quitan solo desde el servidor, y todos tienen los mismos permisos. La contraseña del administrador también se restablece allí (ver `INSTALACION.md`).

### Subir logs por una institución

Puedes subir cualquier mes de los últimos doce, y también el actual, siempre que no quede ninguno sin entregar por medio.
Para añadir meses anteriores al alta, empieza por el más reciente y ve hacia atrás.

1. Elige la institución y pulsa la flecha hacia arriba, «Subir logs». Si estás viendo «Todas», el portal te la preguntará.
2. Revisa el resumen: **comprueba el mes detectado y la institución** antes de guardar.

### Seguir las entregas

La campana muestra cuántas instituciones han entregado, cuáles faltan y qué archivos se rechazaron.
El día límite se cambia en el engranaje, «Plazo de entrega», y se aplica a todas.

### Presentar resultados

- **Una institución:** elígela junto con el mes y pulsa la flecha hacia abajo, «Exportar».
- **Todas juntas:** elige «Todas» y exporta. El informe incluye quién ha entregado y quién no.

Los datos se guardan 12 meses y después se borran solos. Si necesitas conservar un mes, exporta su informe.

### Enviar informes automáticamente

Están en el engranaje, en «Informes automáticos». Aparece si el servidor tiene configurado Telegram o un servidor de correo.

1. Pulsa «Programar envío».
2. Elige el **día del mes**, del 1 al 28. Conviene uno posterior al plazo de entrega.
3. Elige **para quién**: una persona con Telegram asociado o una dirección de correo.
4. Elige el **informe**: una institución o todas juntas. Un usuario de una institución solo puede recibir el de la suya.
5. Pulsa el envío en la lista y después **«Enviar ahora»**, para comprobar que llega.

Para cambiar el día de uno ya programado, o quitarlo, púlsalo en la lista. Si el de este mes ya salió, el nuevo día cuenta desde el mes que viene.

Desde las 8 de la mañana de ese día se envía el informe del mes anterior, una sola vez. Si la institución todavía no ha entregado, sale en cuanto lo haga; el de
«Todas las instituciones» sale ese día con lo que haya y dice quién falta. Si algo impide el envío, el motivo aparece debajo y se reintenta solo.

Los informes contienen IP y alertas: antes de programar uno, asegúrate de que el destino es correcto.

### Copias de seguridad

El portal se copia solo cada madrugada. Si no puede, en la campana aparece, hasta que se resuelva, «Falló la copia de seguridad» con el motivo:
avisa a quien lleva el servidor. Desaparece solo cuando vuelve a hacerse; las instituciones no lo ven.

Volver a una copia se hace en el servidor (ver `INSTALACION.md`). El portal queda como estaba ese día, también las contraseñas.

## Mensajes y qué hacer

| Mensaje | Qué hacer |
| --- | --- |
| Usuario o contraseña incorrectos | Revisa mayúsculas y espacios. Si la olvidaste, pide una nueva al administrador |
| Demasiados intentos | Espera diez minutos |
| Los datos son de otro mes | Sube el mes que te corresponde. Para otro, envía el archivo al administrador |
| El archivo .gz está dañado o incompleto | Vuelve a comprimirlo o a copiarlo |
| El archivo supera el máximo | Comprímelo en `.gz` o pide al administrador que aumente el límite |
| El bot de Telegram no contesta | Pide al administrador que revise tu cuenta en «Usuarios» |
| Telegram sin activar | Esa persona tiene que escribir al bot. El informe pendiente le llegará después |
| El destino no admitió el informe | Revisa la dirección: quita el envío y prográmalo de nuevo |
| No se pudo hablar con el servidor de correo | Se reintenta solo. Si sigue igual, avisa a quien lleva el servidor |
| Ya hay una subida en curso | Alguien de la institución está subiendo otro archivo. Espera a que termine |
| No hay conexión con el servidor | Comprueba tu red y vuelve a intentarlo |
