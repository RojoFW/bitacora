import pytest

from conftest import CLAVE, Navegador

RUTAS = [("GET", "/api/estado"), ("GET", "/api/dashboard/suricata?mes=2026-11"), ("GET", "/api/informe?mes=2026-11"),
         ("GET", "/api/subidas/x"), ("DELETE", "/api/subidas/x"), ("POST", "/api/subidas/x/confirmar"),
         ("POST", "/api/subidas?tipo=suricata"), ("POST", "/api/instituciones"),
         ("GET", "/api/usuarios"), ("POST", "/api/instituciones/x/usuarios"),
         ("POST", "/api/usuarios/x/clave"), ("DELETE", "/api/usuarios/x"),
         ("POST", "/api/avisos/leidos"), ("PUT", "/api/plazo"),
         ("GET", "/api/telegram"), ("PUT", "/api/telegram"), ("PUT", "/api/usuarios/x/telegram"),
         ("GET", "/api/programados"), ("POST", "/api/programados"), ("PUT", "/api/programados/x"), ("DELETE", "/api/programados/x"), ("POST", "/api/programados/x/enviar")]
# Las usa el bot de Telegram con su secreto, nunca un navegador
DEL_BOT = [("GET", "/api/bot/estado"), ("GET", "/api/bot/informe?mes=2026-11")]
CUERPOS = {"/api/subidas/x/confirmar": {"accion": "guardar"}, "/api/instituciones": {"nombre": "Otra", "usuario": "otra"}, "/api/instituciones/x/usuarios": {"usuario": "otra"},
           "/api/avisos/leidos": {}, "/api/plazo": {"dia": 3}, "/api/programados": {"dia": 6}, "/api/programados/x": {"dia": 6},
           "/api/telegram": {"telegram": ""}, "/api/usuarios/x/telegram": {"telegram": ""}}


@pytest.mark.parametrize("metodo, ruta", RUTAS)
def test_ninguna_ruta_funciona_sin_sesion_ni_con_clave_temporal(app, portal, metodo, ruta):
    n = Navegador(app)
    assert n.request(metodo, ruta, json=CUERPOS.get(ruta)).status_code == 401
    n.entrar("admin", portal.acceso.crear_admin("admin"))
    assert n.request(metodo, ruta, json=CUERPOS.get(ruta)).status_code == 403


def test_todas_las_rutas_estan_en_la_prueba_anterior(app):
    libres = {"/api/sesion", "/api/clave", "/salud"}
    probadas = {r.split("?")[0].replace("/suricata", "/{tipo}").replace("/x", "/{id}") for _, r in RUTAS + DEL_BOT}
    assert {r.path for r in app.routes} - libres == probadas


def test_salir_y_cambiar_la_clave_cierran_sesiones(app, admin):
    otra = Navegador(app)
    otra.entrar("admin")
    assert admin.put("/api/clave", json={"actual": CLAVE, "nueva": "otra-clave-larga"}).status_code == 204
    assert otra.get("/api/estado").status_code == 401 and admin.get("/api/estado").status_code == 200
    galleta = dict(admin.cookies)
    admin.delete("/api/sesion")
    assert Navegador(app).get("/api/estado", cookies=galleta).status_code == 401


def test_restablecer_desde_el_servidor(app, admin, portal):
    temporal = portal.acceso.restablecer("admin")
    assert admin.get("/api/estado").status_code == 401
    assert Navegador(app).entrar("admin").status_code == 401
    assert Navegador(app).entrar("admin", temporal).json()["cambiar_clave"] is True


@pytest.mark.parametrize("actual, nueva", [("mala", "otra-clave-larga"), (CLAVE, "corta"), (CLAVE, CLAVE)])
def test_claves_nuevas_no_validas(admin, actual, nueva):
    assert admin.put("/api/clave", json={"actual": actual, "nueva": nueva}).status_code == 400


def test_se_limitan_los_intentos(app, admin):
    n = Navegador(app)
    codigos = [n.entrar("admin", "mala").status_code for _ in range(9)]
    assert codigos == [401] * 8 + [429] and n.entrar("admin").status_code == 429


def test_sin_la_cabecera_propia_no_se_modifica_nada(app):
    n = Navegador(app)
    del n.headers["X-Portal"]
    assert n.entrar("admin").status_code == 403


# --- Casos de la auditoría de seguridad ---

def test_nadie_bloquea_la_cuenta_de_otro_desde_otro_equipo(app, admin):
    atacante = Navegador(app)
    atacante.headers["X-Real-IP"] = "10.9.9.9"
    assert [atacante.entrar("admin", "mala").status_code for _ in range(9)][-1] == 429
    assert Navegador(app).entrar("admin").status_code == 200


def test_el_cambio_de_clave_tambien_se_limita(admin):
    codigos = [admin.put("/api/clave", json={"actual": "mala", "nueva": "otra-clave-larga"}).status_code for _ in range(9)]
    assert codigos == [400] * 8 + [429]


def test_restablecer_gana_a_un_cambio_en_curso(app, admin, portal, monkeypatch):
    claves, cifrar = portal.acceso._claves, portal.acceso._claves.cifrar
    temporal = []

    def restablecer_entretanto(clave):
        monkeypatch.setattr(claves, "cifrar", cifrar)
        temporal.append(portal.acceso.restablecer("admin"))
        return cifrar(clave)
    monkeypatch.setattr(claves, "cifrar", restablecer_entretanto)
    assert admin.put("/api/clave", json={"actual": CLAVE, "nueva": "clave-del-intruso"}).status_code == 401
    assert Navegador(app).entrar("admin", temporal[0]).status_code == 200


def test_la_contrasena_actual_solo_sobra_con_la_temporal(app, admin, portal):
    assert admin.put("/api/clave", json={"nueva": "otra-clave-larga"}).status_code == 400  # ya la estrenó
    temporal = portal.acceso.crear_admin("jefa")
    jefa = Navegador(app)
    jefa.entrar("jefa", temporal)
    r = jefa.put("/api/clave", json={"nueva": temporal})
    assert r.status_code == 400 and "distinta" in r.json()["detail"]
    assert jefa.put("/api/clave", json={"nueva": "corta"}).status_code == 400
    assert jefa.get("/api/estado").status_code == 403
    assert jefa.put("/api/clave", json={"nueva": "otra-clave-larga"}).status_code == 204
    assert jefa.get("/api/estado").status_code == 200
    assert jefa.put("/api/clave", json={"nueva": "tercera-clave-larga"}).status_code == 400


def test_entrar_de_nuevo_cierra_la_sesion_anterior(app, admin):
    anterior = dict(admin.cookies)
    admin.entrar("admin")
    assert Navegador(app).get("/api/sesion", cookies=anterior).status_code == 401


def test_texto_imposible_no_provoca_un_error_interno(app):
    r = Navegador(app).post("/api/sesion", content=rb'{"usuario": "\ud800", "clave": "x"}', headers={"Content-Type": "application/json"})
    assert r.status_code == 422


def test_un_informe_a_la_vez_por_usuario(admin, sur, portal):
    from app.dominio.errores import Ocupado
    usuario = portal.acceso.identificar_activo(sur[1].cookies["portal_sesion"])
    with portal.informes._turno(usuario):
        assert sur[1].get("/api/informe", params={"mes": "2026-11"}).status_code == 429
        assert admin.get("/api/informe", params={"mes": "2026-11"}).status_code == 404  # los demás no esperan
    with pytest.raises(Ocupado):
        with portal.informes._turno(usuario), portal.informes._turno(usuario):
            pass


def test_una_linea_enorme_no_se_interpreta(sur):
    enorme = b'{"timestamp": "2026-11-03T10:00:00Z", "event_type": "flow", "a": "' + b"x" * 1_040_000 + b'"}'
    assert sur[1].subir(enorme)["estado"] == "listo"
    assert sur[1].subir(enorme.replace(b'"a": "', b'"a": "' + b"x" * 9_000), accion="reemplazar")["estado"] == "error"


def test_sin_espacio_o_sin_tamano_no_se_recibe(sur, monkeypatch):
    params = {"tipo": "suricata"}
    assert sur[1].post("/api/subidas", params=params, content=iter([b"x"])).status_code == 400
    monkeypatch.setattr("shutil.disk_usage", lambda _: type("U", (), {"free": 1000}))
    assert sur[1].post("/api/subidas", params=params, content=b"x").status_code == 507


def test_los_numeros_de_institucion_no_son_correlativos(sur, norte):
    assert abs(sur[0] - norte[0]) > 1 and min(sur[0], norte[0]) >= 100_000_000
