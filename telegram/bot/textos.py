"""Lo que se lee en el chat. Lleva formato HTML de Telegram: todo lo que viene de fuera se escapa."""
from html import escape, unescape

_MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
          "septiembre", "octubre", "noviembre", "diciembre")
_MAX_NOMBRES = 20
MAXIMO = 4096  # caracteres que admite un mensaje de Telegram, contados sin el formato

EN_EL_PORTAL = "<b>No he guardado este archivo</b>\nLos logs se entregan desde el portal."
SOLO_AVISOS = "Por aquí solo envío avisos. Descarga los informes desde el portal."
SIN_PORTAL = "<b>El portal no responde</b>\nVuelve a intentarlo en unos minutos."
NO_ENTIENDO = "No entiendo ese mensaje. Elige una opción:"
AYUDA = "<b>Qué puedo hacer</b>"
CANCELADO = "Cancelado."
CADUCADO = "Ese mensaje es muy antiguo. Vuelve a escribir /informe."
ELIGE_INSTITUCION = "<b>Informe mensual</b>\n¿De qué institución?"
TODAS = "Todas las instituciones"
SIN_DATOS = "<b>Todavía no hay informes</b>\nAparecerán cuando se entreguen los primeros logs."
PREPARANDO = "Preparando el informe. Tarda unos segundos…"
SIN_ENVIAR = "<b>No se pudo enviar el informe</b>\nVuelve a intentarlo o descárgalo desde el portal."
_SIN_INSTITUCIONES = "Todavía no hay ninguna institución en el portal."


def mes(m: str) -> str:
    return f"{_MESES[int(m[5:]) - 1]} de {m[:4]}"


def _vence(m: str, plazo: int) -> tuple[str, str]:
    """La fecha, para comparar y para leer: el día del plazo del mes siguiente."""
    anio, numero = divmod(int(m[:4]) * 12 + int(m[5:]), 12)
    return f"{anio}-{numero + 1:02d}-{plazo:02d}", f"{plazo} de {_MESES[numero]}"


def _puntos(lineas: list[str]) -> str:
    return "\n".join(f"• {x}" for x in lineas)


def _nombres(todos: list[str]) -> str:
    sobran = len(todos) - _MAX_NOMBRES
    return _puntos([escape(n) for n in todos[:_MAX_NOMBRES]] + ([f"y {sobran} más"] if sobran > 0 else []))


# --- Conversación ---

def bienvenida(nombre: str, e: dict) -> str:
    if e["admin"]:
        papel = "Administras todas las instituciones."
    else:
        papel = f"Tu cuenta está asociada a <b>{escape(e['instituciones'][0]['nombre'])}</b>."
    hago = ["Avisarte del plazo, de los atrasos y de cada entrega", *(["Enviarte el informe PDF del mes que elijas"] if e["informes"] else []),
            "Decirte qué falta por entregar"]
    return (f"<b>{f'Hola, {escape(nombre)}' if nombre else 'Hola'}. Te doy la bienvenida al portal de logs.</b>\n{papel}\n\n"
            f"Puedo:\n{_puntos(hago)}\n\n<b>Ahora mismo</b>\n{_situacion(e)}\n\nLos logs se entregan siempre desde el portal.")


def ayuda(informes: bool) -> str:
    ordenes = [*(["/informe: descargar el informe de un mes"] if informes else []), "/estado: ver qué falta por entregar", "/ayuda: ver este mensaje"]
    return f"{AYUDA}\n{_puntos(ordenes)}\n\nTambién te aviso del plazo, de los atrasos y de cada entrega. Los logs se entregan desde el portal."


def elige_mes(institucion: str) -> str:
    return f"<b>Informe de {escape(institucion)}</b>\n¿De qué mes?"


def informe(m: str, institucion: str) -> str:
    return f"<b>Informe de {mes(m)}</b>\n{escape(institucion)}"


def correo(m: str, institucion: str) -> tuple[str, str]:
    """Asunto y texto, sin formato."""
    institucion = " ".join(institucion.split())  # en un asunto no caben saltos de línea
    return (f"Informe de {mes(m)}: {institucion}",
            f"Adjunto va el informe de {mes(m)} de {institucion}.\n\nContiene direcciones IP y alertas de seguridad: no lo reenvíes a quien no deba verlo.\n"
            "Lo envía el portal de logs. Para dejar de recibirlo, avisa al administrador.\n")


def estado(e: dict) -> str:
    titulo = "Estado de las entregas" if e["admin"] else escape(e["instituciones"][0]["nombre"])
    return f"<b>{titulo}</b>\n{_situacion(e)}"


def _situacion(e: dict) -> str:
    varios = len(e["tipos"]) > 1

    def debe(i: dict) -> list[tuple[str, str]]:
        """(mes, tipo de log), del más antiguo al más reciente."""
        return sorted((m, t["nombre"]) for t in e["tipos"] for m in i["debe"][t["id"]])

    def cuando(m: str) -> str:
        fecha, texto = _vence(m, e["plazo"])
        return "vence hoy" if fecha == e["hoy"] else f"{'venció' if fecha < e['hoy'] else 'vence'} el {texto}"
    deben = [i for i in e["instituciones"] if debe(i)]
    if not e["instituciones"]:
        return _SIN_INSTITUCIONES
    if not deben:
        return "Todas las instituciones están al día." if e["admin"] else "Al día: no falta ninguna entrega."
    if not e["admin"]:
        return "Falta entregar:\n" + _puntos([f"{mes(m).capitalize()}{f' ({escape(tipo)})' if varios else ''}: {cuando(m)}" for m, tipo in debe(deben[0])])
    lineas = [f"{escape(i['nombre'])}: {', '.join(dict.fromkeys(mes(m) for m, _ in debe(i)))}" for i in deben[:_MAX_NOMBRES]]
    if len(deben) > _MAX_NOMBRES:
        lineas.append(f"y {len(deben) - _MAX_NOMBRES} más: consúltalas en el portal")
    return f"Falta la entrega de {len(deben)} de {len(e['instituciones'])} instituciones:\n{_puntos(lineas)}"


# --- Avisos ---

def aviso(a: dict, plazo: int) -> str:
    """Institución, mes y estado; nada más."""
    quien, cual = _nombres(a["instituciones"]), mes(a["mes"])
    vence = _vence(a["mes"], plazo)[1]
    match a["clase"]:
        case "recordatorio":
            titulo, texto = "Se acerca el plazo", f"Faltan los logs de {cual}. Hay que entregarlos antes de que termine el {vence}."
        case "ultimo_dia":
            titulo, texto = "Hoy termina el plazo", f"Faltan los logs de {cual}. Entrégalos hoy desde el portal."
        case "vencido":
            titulo, texto = "Entrega atrasada", f"Faltan los logs de {cual}. El plazo terminó el {vence}."
        case "entregado":
            titulo, texto = "Logs entregados", f"Ya están en el portal los de {cual}."
        case "rechazado":  # si no se pudo leer, su mes no se conoce
            titulo, texto = "Archivo rechazado", "No se guardó. Entra en el portal para ver el motivo."
        case _:
            raise ValueError(f"clase desconocida: {a['clase']}")
    return f"<b>{titulo}</b>\n{texto}\n{quien}"


def avisos(varios: list[dict], plazo: int) -> str:
    """Los que quepan enteros: cortar por la mitad rompería el formato."""
    texto = ""
    for a in varios:
        siguiente = f"{texto}\n\n{aviso(a, plazo)}".strip()
        if len(unescape(siguiente)) > MAXIMO:
            break
        texto = siguiente
    return texto
