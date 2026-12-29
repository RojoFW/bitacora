"""Cada lector, activo o preparado, con líneas de su formato real."""
import datetime as dt
import json
import os
import re

import pytest

from app.dominio.errores import ArchivoRechazado, SinEspacio
from app.dominio.lectura import Lector, microsegundos
from app.dominio.modelos import Entrega, Estado, Subida
from app.dominio.periodo import Mes
from app.infraestructura.catalogo import leer_catalogo
from app.infraestructura.eventos import EventosDuckDB
from app.infraestructura.lector import comprobar_lector, leer_log
from conftest import RAIZ, ZONA, leer_lineas

TIPOS = leer_catalogo(RAIZ / "tipos") | leer_catalogo(RAIZ / "tipos-preparados")
NOVIEMBRE = Mes(2026, 11)
EPOCH = int(dt.datetime(2026, 11, 3, 10, tzinfo=ZONA).timestamp())


def leer(tipo, linea):
    """La fecha y el evento de una línea que se acepta."""
    lector = TIPOS[tipo].lector
    recuento, eventos = leer_lineas(lector, linea)
    assert recuento.buenas == 1, recuento.fallos
    fecha = dt.datetime.fromtimestamp(eventos[0].pop("fecha") / 1e6, ZONA)
    assert set(eventos[0]) <= set(lector.campos)
    return fecha, eventos[0]


@pytest.mark.parametrize("valor, mes, esperada", [
    ("Nov  3 10:00:00", NOVIEMBRE, "2026-11-03T10:00:00"), ("Dec 31 23:59:59", Mes(2027, 1), "2026-12-31T23:59:59"),
    ("Dec  1 00:00:00", NOVIEMBRE, "2025-12-01T00:00:00"), (EPOCH, NOVIEMBRE, "2026-11-03T10:00:00"),
    (f"{EPOCH}.250", NOVIEMBRE, "2026-11-03T10:00:00.250000")])
def test_fechas(valor, mes, esperada):
    _, (evento,) = leer_lineas(Lector("f", extraer={"x": ("x",)}), json.dumps({"f": valor, "x": 1}), mes=mes)
    assert evento["fecha"] == microsegundos(dt.datetime.fromisoformat(esperada).replace(tzinfo=ZONA))


@pytest.mark.parametrize("valor, aceptada", [
    ("2026-11-03 10:00:00 -0500", True), ("20261103T100000Z", True), ("2026-11-03T10:00:00", False), ("2026-11-03T10:00:00x-0500", False), ("2026-02-30T10:00:00Z", False)])
def test_que_fechas_se_aceptan(valor, aceptada):
    recuento, _ = leer_lineas(Lector("f", extraer={"x": ("x",)}), json.dumps({"f": valor, "x": 1}))
    assert (recuento.buenas == 1) is aceptada


# --- Suricata ---

def eve(**mas):
    return json.dumps({"timestamp": "2026-11-03T10:00:00.000000+0000", "event_type": "alert", "src_ip": "10.0.0.5", "src_port": 50, "dest_ip": "1.2.3.4",
                       "dest_port": 443, "proto": "TCP"} | mas)


@pytest.mark.parametrize("mas, esperado", [
    ({"alert": {"action": "blocked", "signature_id": 7, "signature": "ET X", "category": "Malware", "severity": 1,
                "metadata": {"mitre_technique_id": ["T1071", "T1090"], "cve": ["CVE_2026_1"]}}},
     {"accion": "blocked", "firma_id": 7, "gravedad": 1, "mitre_tecnica": "T1071, T1090", "cve": "CVE_2026_1", "puerto_destino": 443}),
    ({"dns": {"type": "query", "rrname": "malo.cu", "rrtype": "A"}}, {"dns_consulta": "malo.cu", "dns_tipo": "A"}),
    ({"dns": {"version": 3, "queries": [{"rrname": "malo.cu", "rrtype": "A"}]}}, {"dns_consulta": "malo.cu", "dns_tipo": "A"}),
    ({"tls": {"sni": "sitio.cu", "ja3": {"hash": "abc"}, "version": "TLS 1.3"}}, {"sitio": "sitio.cu", "ja3": "abc", "tls_version": "TLS 1.3"}),
    ({"http": {"hostname": "sitio.cu", "url": "/a", "http_user_agent": "curl", "status": 200}}, {"sitio": "sitio.cu", "url": "/a", "agente": "curl", "codigo": 200}),
    ({"flow": {"bytes_toserver": 9, "bytes_toclient": 0, "age": 3}}, {"bytes_enviados": 9, "bytes_recibidos": 0, "duracion": 3}),
    ({"fileinfo": {"filename": "/x.exe", "sha256": "ff", "size": 10}}, {"archivo": "/x.exe", "archivo_sha256": "ff", "archivo_bytes": 10}),
    ({"src_ip": {"raro": 1}, "alert": "texto", "dns": [1]}, {"clase": "alert"})])
def test_suricata(mas, esperado):
    assert leer("suricata", eve(**mas))[1].items() >= esperado.items()


def test_los_textos_extranos_no_impiden_guardar(tmp_path):
    raros = ['"nulo\\u0000dentro"', '"\\ud800 suelto"', '"' + "x" * 5000 + '"', '"comilla \\" y salto \\n"', "[[1]]", "12345678901234567890123", "1e999"]
    lineas = [eve().replace('"10.0.0.5"', r).encode() for r in raros]
    origen = tmp_path / "e"
    c, _ = leer_lineas(TIPOS["suricata"].lector, *lineas, destino=origen)
    s = Subida("a", Entrega("suricata", 1, NOVIEMBRE), Estado.PROCESANDO, None)
    assert EventosDuckDB(tmp_path / "ev", ZONA).guardar(s, TIPOS["suricata"].lector, origen) == c.del_mes == len(raros)


# --- Squid ---

def acceso(resultado="TCP_MISS/200", metodo="GET", url="http://www.ejemplo.cu/a?b=c", usuario="-"):
    return f"{EPOCH}.450    921 192.168.0.68 {resultado} 507 {metodo} {url} {usuario} HIER_DIRECT/10.0.0.1 text/html"


@pytest.mark.parametrize("linea, accion, sitio", [
    (acceso(), "Permitido", "www.ejemplo.cu"), (acceso("TCP_TUNNEL/200", "CONNECT", "correo.ejemplo.cu:443", "ana"), "Permitido", "correo.ejemplo.cu"),
    (acceso("TCP_DENIED/403"), "Bloqueado", "www.ejemplo.cu"), (acceso("TCP_DENIED_REPLY/403"), "Bloqueado", "www.ejemplo.cu"),
    (acceso("TCP_DENIED/407"), "Pide contraseña", "www.ejemplo.cu"), (acceso("TAG_NONE/400", "NONE", "error:invalid-request"), "Permitido", None),
    (acceso(url="http://[2001:db8::1]:8080/x"), "Permitido", "[2001:db8::1]"), (acceso(url="http://ana:clave@sitio.cu/"), "Permitido", "sitio.cu"),
    (acceso(url="http://sitio.cu/correo@otro.cu"), "Permitido", "sitio.cu")])
def test_squid(linea, accion, sitio):
    _, e = leer("squid", linea)
    assert (e["accion"], e.get("sitio"), e["equipo"]) == (accion, sitio, "192.168.0.68")
    assert e["bytes"] == "507" and e["ip_destino"] == "10.0.0.1"
    assert "clave" not in str(e) and "b=c" not in str(e)  # no se guarda la dirección completa
    assert e.get("usuario") == ("ana" if "CONNECT" in linea else None)


# --- Linux ---

@pytest.mark.parametrize("resto, esperado", [
    ("sshd[12]: Failed password for root from 203.0.113.9 port 52 ssh2", ("Acceso fallido", "root", "203.0.113.9")),
    ("sshd-session[12]: Failed password for invalid user admin from 203.0.113.9 port 52 ssh2", ("Acceso fallido", "admin", "203.0.113.9")),
    ("sshd[12]: message repeated 5 times: [ Failed password for root from 203.0.113.9 port 52 ssh2]", ("Acceso fallido", "root", "203.0.113.9")),
    ("sshd[12]: Accepted publickey for ana from 10.0.0.5 port 52 ssh2: RSA SHA256:abc", ("Acceso correcto", "ana", "10.0.0.5")),
    # Quien ataca elige el nombre de usuario: no debe poder culpar a otra dirección
    ("sshd[12]: Failed password for invalid user x from 10.0.0.1 port 1 from 203.0.113.9 port 52 ssh2",
     ("Acceso fallido", "x from 10.0.0.1 port 1", "203.0.113.9")),
    ("sudo:      ana : TTY=pts/0 ; PWD=/home/ana ; USER=root ; COMMAND=/usr/bin/mysql -psecreta", ("Uso de administrador", "ana", None)),
    ("sudo:      ana : 3 incorrect password attempts ; TTY=pts/0 ; PWD=/ ; USER=root ; COMMAND=/bin/ls", ("Administrador denegado", "ana", None)),
    ("sudo:      eva : user NOT in sudoers ; TTY=pts/0 ; PWD=/ ; USER=root ; COMMAND=/bin/ls", ("Administrador denegado", "eva", None)),
    ("useradd[9]: new user: name=intruso, UID=1001, GID=1001, home=/home/intruso", ("Cuenta creada", "intruso", None)),
    ("login[7]: FAILED LOGIN (1) on '/dev/tty1' FOR 'root', Authentication failure", ("Acceso fallido", None, None)),
    ("userdel[9]: delete user 'ana'", ("Cuenta borrada", "ana", None)), ("usermod[9]: add 'ana' to group 'sudo'", ("Cambio de grupo", "ana", None)),
    ("passwd[9]: pam_unix(passwd:chauthtok): password changed for ana", ("Cambio de contraseña", "ana", None)),
    ("CRON[8]: pam_unix(cron:session): session opened for user root(uid=0) by (uid=0)", (None, None, None))])
@pytest.mark.parametrize("fecha", ["Nov  3 10:00:00", "2026-11-03T10:00:00.123456-05:00"])
def test_linux(fecha, resto, esperado):
    cuando, e = leer("linux", f"{fecha} srv01 {resto}")
    assert (cuando.day, e["equipo"]) == (3, "srv01")
    assert (e.get("accion"), e.get("usuario"), e.get("origen")) == esperado
    assert "secreta" not in str(e)
    if "COMMAND" in resto:
        assert e["como"] == "root" and e["programa"] in ("/usr/bin/mysql", "/bin/ls")


# --- pfSense ---

def filtro(resto, accion="block", sentido="in"):
    return f"Nov  3 10:00:00 fw01 filterlog[4321]: 100,,,1000000103,igb0,match,{accion},{sentido},{resto}"


TCP4 = "4,0x0,,64,1,0,DF,6,tcp,60,203.0.113.9,192.0.2.26,54847,22,0,S,2179419893,,64240,,mss"


@pytest.mark.parametrize("resto, protocolo, origen, puerto, extra", [
    (TCP4, "TCP", "203.0.113.9", "22", {"tcp_indicadores": "S", "puerto_origen": "54847", "ip_destino": "192.0.2.26", "paquete_bytes": "60"}),
    ("4,0x0,,64,6,0,none,17,udp,78,203.0.113.9,192.0.2.6,58377,53,58", "UDP", "203.0.113.9", "53", {"ip_version": "4"}),
    ("4,0x0,,64,8,0,none,1,icmp,84,203.0.113.9,192.0.2.49,request,1,2", "ICMP", "203.0.113.9", None, {"icmp_tipo": "request"}),
    ("4,0xc0,,1,0,0,none,2,igmp,32,203.0.113.9,224.0.0.1,datalength=8", "igmp", "203.0.113.9", None, {}),
    ("6,0x00,0x00000,64,TCP,6,60,2001:db8::9,2001:db8:1::1,23314,443,0,S,1,,64240,,mss", "TCP", "2001:db8::9", "443", {"tcp_indicadores": "S"}),
    ("6,0x00,0x00000,64,UDP,17,60,2001:db8::9,2001:db8:1::1,23314,53,52", "UDP", "2001:db8::9", "53", {"ip_version": "6"}),
    ("6,0x00,0x00000,255,ICMPv6,58,32,fe80::1,ff02::1,", "ICMPv6", "fe80::1", None, {})])
def test_pfsense(resto, protocolo, origen, puerto, extra):
    _, e = leer("pfsense", filtro(resto))
    assert (e["accion"], e["protocolo"], e["ip_origen"], e.get("puerto_destino")) == ("Bloqueado", protocolo, origen, puerto)
    assert e.items() >= {"equipo": "fw01", "interfaz": "igb0", "regla": "1000000103", "regla_numero": "100", "sentido": "Entrada", **extra}.items()


@pytest.mark.parametrize("accion, esperada", [("pass", "Permitido"), ("block", "Bloqueado"), ("reject", "Bloqueado"), ("nat", None)])
def test_pfsense_accion(accion, esperada):
    _, e = leer("pfsense", filtro(TCP4, accion, "out"))
    assert (e.get("accion"), e["resultado"], e["sentido"]) == (esperada, accion, "Salida")


@pytest.mark.parametrize("resto, esperado", [
    ("Successful login for user 'admin' from: 10.1.0.5 (Local Database)", ("Acceso correcto", "admin", "10.1.0.5")),
    ("webConfigurator authentication error for user 'root' from: 203.0.113.8", ("Acceso fallido", "root", "203.0.113.8")),
    # Quien ataca elige el nombre de usuario: no debe poder culpar a otra dirección ni simular un acceso correcto
    ("webConfigurator authentication error for user 'x' from: 10.0.0.1' from: 203.0.113.8", ("Acceso fallido", "x' from: 10.0.0.1", "203.0.113.8")),
    ("webConfigurator authentication error for user 'Successful login for user 'a' from: 10.0.0.1' from: 203.0.113.8",
     ("Acceso fallido", "Successful login for user 'a' from: 10.0.0.1", "203.0.113.8"))])
def test_pfsense_administracion(resto, esperado):
    _, e = leer("pfsense", f"Nov  3 10:00:00 fw01 php-fpm[345]: /index.php: {resto}")
    assert (e["accion"], e["usuario"], e["ip_origen"]) == esperado


@pytest.mark.parametrize("linea", [filtro(TCP4.replace(",54847,22,", ",,,")), filtro("4,0x0"), "Nov  3 10:00:00 fw01 sshguard[99]: Now monitoring attacks."])
def test_pfsense_rechaza_lo_que_no_entiende(linea):
    assert leer_lineas(TIPOS["pfsense"].lector, linea)[0].malas == 1


# --- Archivos equivocados ---

BUENAS = {"suricata": '{"timestamp": "2026-11-03T10:00:00+0000", "event_type": "flow"}', "squid": acceso(),
          "linux": "Nov  3 10:00:00 srv01 sshd[1]: Failed password for root from 1.2.3.4 port 5 ssh2",
          "pfsense": filtro(TCP4)}


@pytest.mark.parametrize("tipo", TIPOS)
def test_cada_tipo_acepta_solo_su_formato(tipo):
    assert set(BUENAS) == set(TIPOS)  # un tipo nuevo necesita su ejemplo aquí
    for otro, linea in BUENAS.items():
        c, salida = leer_lineas(TIPOS[tipo].lector, *[linea] * 30)
        if otro == tipo:
            c.exigir_formato(tipo)
            assert c.buenas == len(salida) == 30
        else:
            with pytest.raises(ArchivoRechazado, match="No tiene el formato"):
                c.exigir_formato(tipo)


def test_todo_filtro_puede_cumplirse():
    """Un valor de filtro que ninguna regla pone daría siempre cero sin avisar."""
    for t in TIPOS.values():
        puestos = {(c, v) for r in t.lector.reglas for c, v in r.poner.items()}
        for p in t.paneles if t.lector.reglas else ():
            assert {(c, v) for c, v in p.filtro.items()} <= puestos, (t.id, p.titulo)


@pytest.mark.parametrize("tipo", TIPOS)
def test_las_expresiones_valen_tambien_en_rust(tipo):
    assert comprobar_lector(TIPOS[tipo].lector) == ""


def test_un_patron_que_rust_no_entiende_se_explica():
    """Dentro de unos corchetes, Python toma «[» como una letra más y Rust exige escribir «\\[»."""
    assert "[a[]" in comprobar_lector(Lector("f", patrones=(re.compile("(?P<f>[a[])"),)))
    assert comprobar_lector(Lector("f", patrones=(re.compile(r"(?P<f>[a\[])"),))) == ""


def test_se_detiene_si_falta_espacio(tmp_path):
    """La vigilancia se hace mientras lee; aquí el programa espera para que dé tiempo."""
    os.mkfifo(tmp_path / "sin_fin")

    def sin_espacio():
        raise SinEspacio("lleno")
    with pytest.raises(SinEspacio):
        leer_log(tmp_path / "sin_fin", tmp_path / "salida", TIPOS["suricata"].lector, NOVIEMBRE, ZONA, 1, sin_espacio)
