"""Varios trabajadores de una institución, cada uno con su usuario. Los gestiona el administrador."""
import re

import pytest

from app import cli
from app.dominio.errores import Conflicto, DatosNoValidos, NoEncontrado
from app.dominio.periodo import Mes
from app.dominio.programados import Programado
from conftest import Navegador, suricata


def alta(app, admin, institucion, nombre):
    r = admin.post(f"/api/instituciones/{institucion}/usuarios", json={"usuario": nombre, "telegram": "@" + nombre.replace("-", "_") + "_tg"})
    assert r.status_code == 201, r.text
    return Navegador(app).estrenar(nombre, r.json()["clave"])


def lista(admin, institucion):
    return {u["usuario"]: u for u in admin.get("/api/usuarios").json() if u["institucion"] == institucion}


def test_todos_actuan_como_su_institucion(app, admin, sur, norte):
    diez = [alta(app, admin, sur[0], f"sur-{n}") for n in range(9)] + [sur[1]]
    assert len(lista(admin, sur[0])) == 10 and list(lista(admin, norte[0])) == ["norte"]
    diez[0].subir(suricata(3, 4))
    for u in diez:
        assert u.tablero()["paneles"][0]["valor"] == 2
        assert [i["id"] for i in u.get("/api/estado").json()["instituciones"]] == [sur[0]]
        assert u.get("/api/dashboard/suricata", params={"mes": "2026-11", "institucion": norte[0]}).status_code == 403
    assert diez[1].subir(suricata(5), accion="agregar")["eventos"] == 3  # sobre lo que entregó otra persona
    assert norte[1].tablero()["con_datos"] == 0


def test_solo_los_gestiona_el_administrador(admin, sur):
    id = lista(admin, sur[0])["sur"]["id"]
    for metodo, ruta in (("GET", "usuarios"), ("POST", f"instituciones/{sur[0]}/usuarios"),
                         ("POST", f"usuarios/{id}/clave"), ("PUT", f"usuarios/{id}/telegram"), ("DELETE", f"usuarios/{id}")):
        assert sur[1].request(metodo, f"/api/{ruta}", json={"usuario": "intruso", "telegram": ""}).status_code == 403
    assert list(lista(admin, sur[0])) == ["sur"]


def test_altas_que_no_se_aceptan(admin, sur):
    ruta = f"/api/instituciones/{sur[0]}/usuarios"
    assert admin.post(ruta, json={"usuario": "SUR"}).status_code == 409
    assert admin.post(ruta, json={"usuario": "con espacio"}).status_code == 422
    assert admin.post("/api/instituciones/1/usuarios", json={"usuario": "alguien"}).status_code == 404


def test_restablecer_da_una_clave_temporal_y_cierra_sesiones(app, admin, sur):
    u = lista(admin, sur[0])["sur"]
    assert u["estrenado"] and "clave" not in u
    nueva = admin.post(f"/api/usuarios/{u['id']}/clave").json()
    assert nueva["usuario"] == "sur" and sur[1].get("/api/estado").status_code == 401
    assert not lista(admin, sur[0])["sur"]["estrenado"]
    assert Navegador(app).entrar("sur", nueva["clave"]).json()["cambiar_clave"]


def test_quitar_a_alguien_conserva_lo_que_entrego(app, admin, sur, config):
    ana = alta(app, admin, sur[0], "ana")
    ana.subir(suricata(3))
    pendiente = ana.subir(suricata(4), accion=None)
    id = lista(admin, sur[0])["ana"]["id"]
    assert admin.delete(f"/api/usuarios/{id}").status_code == 204
    assert ana.get("/api/estado").status_code == 401 and Navegador(app).entrar("ana").status_code == 401
    assert sur[1].tablero()["paneles"][0]["valor"] == 1 and len(list(config.datos.rglob("*.parquet"))) == 1
    assert admin.confirmar(pendiente["id"], "agregar").status_code == 409
    assert admin.delete(f"/api/usuarios/{id}").status_code == 404
    alta(app, admin, sur[0], "ana")  # el nombre queda libre


def test_no_se_quita_a_quien_esta_subiendo(admin, sur, portal):
    u = portal.acceso.identificar_activo(sur[1].cookies["portal_sesion"])
    portal.subidas.preparar(u, "suricata", None)
    assert admin.delete(f"/api/usuarios/{u.id}").status_code == 409
    assert sur[1].get("/api/estado").status_code == 200


def test_los_administradores_no_se_tocan_desde_el_portal(admin, portal):
    yo = portal.acceso.identificar_activo(admin.cookies["portal_sesion"]).id
    assert admin.delete(f"/api/usuarios/{yo}").status_code == 404
    assert admin.post(f"/api/usuarios/{yo}/clave").status_code == 404


def test_crear_otro_administrador_desde_el_servidor(app, portal, admin, sur, monkeypatch):
    monkeypatch.setattr(cli, "cargar", lambda: None)
    monkeypatch.setattr(cli, "componer", lambda _: portal)
    clave = re.search(r"temporal: (\S+)", cli.ejecutar(["admin", "jefa"]))[1]
    jefa = Navegador(app).estrenar("jefa", clave)
    assert jefa.get("/api/sesion").json()["admin"] and [u["usuario"] for u in jefa.get("/api/usuarios").json()] == ["sur"]
    for existente in ("JEFA", "sur"):  # tampoco convierte en administrador a un usuario de una institución
        assert "ya existe" in cli.ejecutar(["admin", existente])
    assert not sur[1].get("/api/sesion").json()["admin"] and jefa.get("/api/sesion").status_code == 200
    for malo in ("", "ab", "con espacio", "-x-", "jefe\n", "ñandú"):
        with pytest.raises(DatosNoValidos):
            cli.ejecutar(["admin", malo])


@pytest.fixture
def orden(portal, monkeypatch):
    monkeypatch.setattr(cli, "cargar", lambda: None)
    monkeypatch.setattr(cli, "componer", lambda _: portal)
    return lambda *args: cli.ejecutar(list(args))


def test_quitar_un_administrador(app, portal, admin, sur, orden):
    jefa = Navegador(app).estrenar("jefa", portal.acceso.crear_admin("jefa"))
    pendiente = jefa.subir(suricata(3), institucion=sur[0], accion=None)
    with portal.usuarios._transaccion() as t:
        ids = {u.usuario: u.id for u in t.usuarios.administradores()}
        t.programados.crear(Programado("p1", 6, ids["jefa"], "a@b.cu", None, Mes(2026, 11)))
        t.programados.crear(Programado("p2", 6, ids["jefa"], None, None, Mes(2026, 11)))
    assert pendiente["estado"] == "por_confirmar"
    assert "siguen activos: 1." in orden("quitar-admin", "JEFA")
    assert jefa.get("/api/sesion").status_code == 401 and admin.get("/api/sesion").status_code == 200
    with portal.usuarios._transaccion() as t:
        assert [(p.id, p.usuario) for p in t.programados.todos()] == [("p1", ids["admin"])]
        assert t.subidas.buscar(pendiente["id"]).estado == "cancelada"


def test_no_se_quita_el_ultimo_ni_a_un_cliente(admin, sur, orden):
    with pytest.raises(Conflicto, match="único"):
        orden("quitar-admin", "admin")
    for otro in ("sur", "nadie"):
        with pytest.raises(NoEncontrado):
            orden("quitar-admin", otro)
    assert admin.get("/api/sesion").status_code == 200 and sur[1].get("/api/sesion").status_code == 200


def test_al_actualizar_no_vuelve_un_admin_que_se_quito(orden, portal):
    assert "Contraseña temporal" in orden("primer-admin")
    orden("admin", "jefa")
    orden("quitar-admin", "admin")
    assert "No se ha cambiado nada" in orden("primer-admin")
    with portal.usuarios._transaccion() as t:
        assert [u.usuario for u in t.usuarios.administradores()] == ["jefa"]
