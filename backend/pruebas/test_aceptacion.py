"""Un bloque por criterio del plan aprobado."""
import gzip

import pytest

from conftest import Navegador, suricata

MES_ENTERO = suricata(*range(1, 31))


def valores(tablero):
    return [p["valor"] for p in tablero["paneles"] if p["tipo"] == "total"]


# --- Administrador ---

def test_a1_sube_logs_de_una_institucion(admin, sur):
    s = admin.subir(suricata(3, (4, "1.1.1.1")), institucion=sur[0])
    assert (s["estado"], s["eventos"]) == ("listo", 2)
    assert valores(admin.tablero(institucion=sur[0])) == [2, 1]


def test_a2_crea_instituciones_con_su_usuario(app, admin):
    r = admin.post("/api/instituciones", json={"nombre": "Empresa Este", "usuario": "este"}).json()
    cliente = Navegador(app)
    assert cliente.entrar("este", r["clave"]).json() == {
        "usuario": "este", "admin": False, "institucion": r["id"], "cambiar_clave": True}


@pytest.mark.parametrize("datos, mensaje", [
    ({"nombre": "empresa sur", "usuario": "otro"}, "Esa institución ya existe."),
    ({"nombre": "Otra", "usuario": "SUR"}, "Ese usuario ya existe.")])
def test_a2_no_admite_repetidos_ni_deja_altas_a_medias(admin, sur, datos, mensaje):
    r = admin.post("/api/instituciones", json=datos)
    assert (r.status_code, r.json()["detail"]) == (409, mensaje)
    assert len(admin.get("/api/estado").json()["instituciones"]) == 1


def test_a3_un_dashboard_por_tipo_de_log(admin, sur):
    assert [t["id"] for t in admin.get("/api/estado").json()["tipos"]] == ["suricata"]
    assert admin.get("/api/dashboard/otro", params={"mes": "2026-11"}).status_code == 404
    admin.subir(suricata(1, (2, "1.1.1.1"), (2, "1.1.1.1"), (3, "2.2.2.2")), institucion=sur[0])
    total, alertas, por_dia, _, ips, firmas, todas, clases = admin.tablero(institucion=sur[0])["paneles"]
    assert (total["valor"], alertas["valor"]) == (4, 3)
    assert por_dia["filas"][:4] == [[1, 1], [2, 2], [3, 1], [4, 0]] and len(por_dia["filas"]) == 30
    assert ips["filas"] == [["1.1.1.1", 2], ["2.2.2.2", 1]] and firmas["filas"] == [["ET SCAN", 3]]


def test_a4_filtra_por_institucion_y_por_dias(admin, sur, norte):
    admin.subir(suricata(3), institucion=sur[0])
    admin.subir(suricata(3, 20), institucion=norte[0])
    assert valores(admin.tablero(institucion=sur[0])) == [1, 0]
    assert valores(admin.tablero()) == [3, 0] and admin.tablero()["con_datos"] == 2
    assert valores(admin.tablero(desde=10, hasta=25)) == [1, 0]


def test_a4_compara_con_el_mes_anterior(admin, sur):
    admin.subir(suricata(3, mes="2026-10"), institucion=sur[0])
    admin.subir(suricata(3, 4), institucion=sur[0])
    assert admin.tablero(institucion=sur[0])["paneles"][0]["anterior"] == 1
    assert admin.tablero(institucion=sur[0], hasta=10)["paneles"][0]["anterior"] == 1  # los mismos días
    assert admin.tablero(institucion=sur[0], desde=10)["paneles"][0]["anterior"] == 0
    assert admin.tablero()["paneles"][0]["anterior"] == 1


def test_la_comparacion_incluye_los_dias_y_las_listas(admin, sur, norte):
    a, b, c = "10.0.0.1", "10.0.0.2", "10.0.0.3"
    admin.subir(suricata((2, a), (2, a), (31, b), *[(9, f"10.1.0.{n}") for n in range(1, 7) for _ in range(3)], mes="2026-10"),
                institucion=sur[0])
    admin.subir(suricata((2, a), (5, c), (5, c)), institucion=sur[0])
    paneles = {p["titulo"]: p for p in sur[1].tablero()["paneles"]}
    dias = paneles["Alertas por día"]
    assert dias["mes_anterior"] == "octubre" and len(dias["filas"]) == len(dias["filas_anteriores"]) == 30
    assert (dias["filas_anteriores"][1], dias["filas_anteriores"][8], dias["filas_anteriores"][4]) == (2, 18, 0)
    # Octubre tiene un día que septiembre no
    admin.subir(suricata((1, a), mes="2026-09"), institucion=sur[0])
    octubre = {p["titulo"]: p for p in sur[1].tablero(mes="2026-10")["paneles"]}["Alertas por día"]
    assert (octubre["filas"][30], octubre["filas_anteriores"][29:]) == ([31, 1], [0, None])
    # «a» no estaba entre las cinco primeras de octubre, y aun así se sabe cuántas tuvo
    lista = paneles["Direcciones con más alertas"]
    assert (lista["filas"], lista["filas_anteriores"]) == ([[c, 2], [a, 1]], [0, 2])
    # Con otra institución que solo entregó este mes, comparar «Todas» engañaría
    admin.subir(suricata(3), institucion=norte[0])
    assert all(p["mes_anterior"] is p["anterior"] is p["filas_anteriores"] is None for p in admin.tablero()["paneles"])


def test_filtra_todo_por_lo_elegido_en_una_lista(admin, sur):
    a, b = "10.0.0.1", "2001:db8::1"
    admin.subir(suricata((2, a), (3, b), mes="2026-10"), institucion=sur[0])
    admin.subir(suricata((2, a), (2, a), (4, b), 5), institucion=sur[0])
    eventos, alertas, _, por_dia, ips, firmas, *_ = sur[1].tablero(filtro=f"ip_origen:{b}")["paneles"]
    assert (eventos["valor"], alertas["valor"], alertas["anterior"]) == (1, 1, 1)
    assert (por_dia["filas"][3], por_dia["filas_anteriores"][2]) == ([4, 1], 1)
    assert ips["filas"] == [[a, 2], [b, 1]] and firmas["filas"] == [["ET SCAN", 1]]  # su propia lista sigue entera
    assert (ips["campo"], por_dia["total"], ips["total"], eventos["total"]) == ("ip_origen", 1, 1, 0)
    assert valores(sur[1].tablero(filtro=[f"ip_origen:{a}", "firma:otra"])) == [0, 0]
    assert sur[1].get("/api/dashboard/suricata", params={"mes": "2026-11", "filtro": "sensor:x"}).status_code == 400


def test_los_eventos_tienen_sus_propias_listas(admin, sur):
    a = "10.0.0.1"
    admin.subir(suricata((2, a), (2, a), 5), institucion=sur[0])
    eventos, alertas, *_, origenes, clases = sur[1].tablero()["paneles"]
    assert (origenes["total"], clases["total"], clases["campo"]) == (0, 0, "clase")
    assert sum(n for _, n in clases["filas"]) == eventos["valor"] == 3
    assert ["alert", 2] in clases["filas"] and clases["nombres"]["dns"].startswith("Consultas")
    eventos, alertas, *_ = sur[1].tablero(filtro="clase:alert")["paneles"]
    assert (eventos["valor"], alertas["valor"]) == (2, 2)
    # Lo elegido contradice el filtro de las alertas: no hay ninguna, en lugar de contarlas todas
    eventos, alertas, _, alertas_dia, ips, *_ = sur[1].tablero(filtro="clase:flow")["paneles"]
    assert (alertas["valor"], sum(n for _, n in alertas_dia["filas"]), ips["filas"]) == (0, 0, [])


def test_a5_avisa_solo_cuando_pasa_el_plazo(admin, sur, norte, portal, reloj):
    admin.subir(suricata(3), institucion=norte[0])
    reloj.ir_a(2026, 12, 5)
    admin.entrar("admin")  # la sesión anterior caducó
    portal.plazos.revisar()
    assert admin.avisos("vencido") == []  # el día 5 todavía está en plazo
    reloj.ir_a(2026, 12, 6)
    admin.entrar("admin")
    portal.plazos.revisar()
    portal.plazos.revisar()  # no se repite
    assert [(a["nombre"], a["mes"]) for a in admin.avisos("vencido")] == [("Empresa Sur", "2026-11")]
    admin.subir(suricata(3), institucion=sur[0])
    assert admin.avisos("vencido") == []


def test_a5_cambiar_el_plazo_actualiza_los_avisos(admin, sur, reloj):
    assert admin.put("/api/plazo", json={"dia": 2}).status_code == 204
    assert len(admin.avisos("vencido")) == 1
    admin.put("/api/plazo", json={"dia": 10})
    assert admin.avisos("vencido") == []
    assert admin.put("/api/plazo", json={"dia": 29}).status_code == 400


def test_a5_una_institucion_nueva_no_debe_meses_anteriores(admin, portal, reloj):
    admin.post("/api/instituciones", json={"nombre": "Recién llegada", "usuario": "nueva"})
    admin.put("/api/plazo", json={"dia": 1})
    assert admin.avisos("vencido") == []


def test_a6_exporta_todos_los_dashboards(admin, sur, norte, generador):
    admin.subir(suricata(3), institucion=sur[0])
    r = admin.get("/api/informe", params={"mes": "2026-11", "institucion": sur[0], "desde": 2, "hasta": 9})
    assert r.content.startswith(b"%PDF") and "informe-empresa-sur-2026-11-dias-2-9.pdf" in r.headers["content-disposition"]
    assert admin.get("/api/informe", params={"mes": "2026-11"}).status_code == 200
    titulo, _, tableros, entregas = generador.recibido
    assert titulo == "Todas las instituciones" and len(tableros) == 1
    assert entregas == [("Empresa Norte", [(tableros[0].nombre, False)]), ("Empresa Sur", [(tableros[0].nombre, True)])]
    assert admin.get("/api/informe", params={"mes": "2026-10"}).status_code == 404


# --- Cliente ---

def test_c1_sube_solo_a_su_institucion(sur, norte):
    _, cliente = sur
    assert cliente.subir(suricata(3))["institucion"] == sur[0]
    assert cliente.subir(suricata(3), institucion=norte[0]).status_code == 403


def test_c2_no_administra(sur):
    _, cliente = sur
    assert cliente.post("/api/instituciones", json={"nombre": "Otra", "usuario": "otra"}).status_code == 403
    assert cliente.put("/api/plazo", json={"dia": 9}).status_code == 403


def test_c3_ve_solo_sus_datos(admin, sur, norte):
    s = admin.subir(suricata(3, 4), institucion=norte[0])
    id, cliente = sur
    cliente.subir(suricata(3))
    assert valores(cliente.tablero()) == [1, 0]
    assert cliente.get("/api/dashboard/suricata", params={"mes": "2026-11", "institucion": norte[0]}).status_code == 403
    assert cliente.get(f"/api/subidas/{s['id']}").status_code == 404
    assert "Norte" not in cliente.get("/api/estado").text


def test_c4_recordatorio_y_atraso_propios(admin, sur, norte, portal, reloj):
    _, cliente = sur
    portal.plazos.revisar()
    assert [a["institucion"] for a in cliente.avisos("recordatorio")] == [sur[0]]
    assert admin.avisos("recordatorio") == []
    admin.put("/api/plazo", json={"dia": 2})
    assert [a["institucion"] for a in cliente.avisos("vencido")] == [sur[0]]
    assert cliente.avisos("recordatorio") == []


def test_c5_exporta_solo_lo_suyo(admin, sur, norte, generador):
    admin.subir(suricata(3, 4), institucion=norte[0])
    _, cliente = sur
    cliente.subir(suricata(3))
    assert cliente.get("/api/informe", params={"mes": "2026-11"}).status_code == 200
    titulo, _, tableros, entregas = generador.recibido
    assert titulo == "Empresa Sur" and tableros[0].paneles[0].valor == 1 and entregas is None
    assert cliente.get("/api/informe", params={"mes": "2026-11", "institucion": norte[0]}).status_code == 403


# --- Avisos ---

def test_lo_leido_desaparece_solo_para_quien_lo_lee(admin, sur, norte, portal):
    _, cliente = sur
    portal.acceso.crear_admin("jefa")
    cliente.subir(suricata(3))
    assert cliente.avisos("entregado") == []  # no se le anuncia lo que hizo
    aviso = admin.avisos("entregado")[0]
    assert aviso["leido"] is False
    norte[1].post("/api/avisos/leidos", json={"aviso": aviso["id"]})  # ajeno: no hace nada
    assert admin.post("/api/avisos/leidos", json={}).status_code == 204
    assert admin.avisos("entregado") == []
    with portal.acceso._transaccion() as t:
        assert [str(a.clase) for a in t.avisos.visibles(t.usuarios.buscar("jefa"))] == ["entregado"]


def test_quien_llega_no_ve_los_avisos_anteriores_a_su_alta_salvo_los_atrasos(admin, sur, norte, portal, reloj):
    def ve(nombre):
        with portal.acceso._transaccion() as t:
            return sorted((str(a.clase), a.nombre) for a in t.avisos.visibles(t.usuarios.buscar(nombre)))

    sur[1].subir(suricata(3))
    norte[1].subir(b"no es un log\n" * 30)
    reloj.ir_a(2026, 12, 6)
    portal.plazos.revisar()
    admin.entrar("admin")
    assert admin.post(f"/api/instituciones/{sur[0]}/usuarios", json={"usuario": "sur.nueva"}).status_code == 201
    assert admin.post(f"/api/instituciones/{norte[0]}/usuarios", json={"usuario": "norte.nueva"}).status_code == 201
    portal.acceso.crear_admin("jefa")
    atraso = ("vencido", "Empresa Norte")
    assert (ve("sur.nueva"), ve("norte.nueva"), ve("jefa")) == ([], [atraso], [atraso])
    admin.subir(suricata(3), institucion=norte[0])
    assert ve("norte.nueva") == ve("jefa") == [("entregado", "Empresa Norte")]  # lo que pasa después sí le llega


def test_un_atraso_leido_sigue_hasta_que_se_entrega(admin, sur, portal, reloj):
    reloj.ir_a(2026, 12, 6)
    portal.plazos.revisar()
    admin.entrar("admin")  # la sesión caducó al avanzar el reloj
    admin.post("/api/avisos/leidos", json={})
    assert [a["leido"] for a in admin.avisos("vencido")] == [True]


# --- Subidas ---

def guardados(config):
    return [f for f in (config.datos / "eventos").rglob("*") if f.is_file()]


def test_con_datos_en_el_mes_hay_que_elegir_y_reemplazar_sustituye(sur, config):
    _, cliente = sur
    cliente.subir(MES_ENTERO)
    s = cliente.subir(suricata(3), accion=None)
    assert (s["estado"], s["actuales"]) == ("por_confirmar", 30)
    assert cliente.confirmar(s["id"], "guardar").status_code == 409  # nunca se sustituye sin decirlo
    assert valores(cliente.tablero()) == [30, 0]  # lo que está por confirmar no cuenta
    assert cliente.confirmar(s["id"], "reemplazar")["estado"] == "listo"
    assert valores(cliente.tablero()) == [1, 0]
    assert len(guardados(config)) == 1
    assert cliente.confirmar(s["id"], "reemplazar").status_code == 409


def test_agregar_suma_sin_contar_dos_veces_lo_repetido(sur, config):
    _, cliente = sur
    cliente.subir(suricata(3, 3, 4))
    s = cliente.subir(suricata(3, 4, 4, 5, (5, "1.1.1.1")), accion="agregar")
    assert (s["estado"], s["eventos"]) == ("listo", 6)
    tablero = cliente.tablero()
    assert valores(tablero) == [6, 1] and tablero["paneles"][2]["filas"][2:5] == [[3, 2], [4, 2], [5, 2]]
    assert len(guardados(config)) == 1
    assert cliente.subir(suricata(3, 4, 4, 5, (5, "1.1.1.1")), accion="agregar")["eventos"] == 6  # el mismo archivo otra vez


def test_si_falla_agregar_siguen_los_datos_anteriores(sur, portal, config, monkeypatch):
    _, cliente = sur
    cliente.subir(suricata(3, 4))
    monkeypatch.setattr(portal.subidas._eventos, "agregar", lambda *_: 1 / 0)
    s = cliente.subir(suricata(5), accion="agregar")
    assert s["estado"] == "error" and "Vuelve a intentarlo" in s["detalle"]
    assert valores(cliente.tablero()) == [2, 0] and len(guardados(config)) == 1


def test_el_cliente_solo_entrega_el_mes_que_le_corresponde(sur, config):
    _, cliente = sur
    assert cliente.subir(MES_ENTERO, accion=None)["estado"] == "listo"  # nada que advertir: no se pregunta
    for mes, nombre in (("2026-10", "octubre"), ("2026-12", "diciembre"), ("2025-11", "noviembre de 2025")):
        s = cliente.subir(suricata(1, mes=mes))
        assert s["estado"] == "error" and nombre in s["detalle"] and "Te corresponde entregar noviembre de 2026" in s["detalle"]
    assert valores(cliente.tablero()) == [30, 0] and len(guardados(config)) == 1


def test_el_administrador_sube_cualquier_mes_y_lo_ve_antes(admin, sur):
    s = admin.subir(suricata(*range(1, 32), mes="2026-08"), institucion=sur[0], accion=None)
    assert (s["estado"], s["mes"], s["eventos"], s["actuales"]) == ("por_confirmar", "2026-08", 31, None)
    assert admin.get("/api/estado").json()["instituciones"][0]["entregas"] == {"suricata": []}
    assert admin.confirmar(s["id"], "guardar")["estado"] == "listo"
    assert valores(admin.tablero(mes="2026-08")) == [31, 0]
    for mes in ("2025-11", "2027-01"):
        s = admin.subir(suricata(1, mes=mes), institucion=sur[0])
        assert s["estado"] == "error" and "fuera del período" in s["detalle"]


def test_los_meses_se_entregan_en_orden(admin, nueva):
    id, cliente = nueva("Empresa Oeste", "oeste", alta=9)

    def suya():
        return cliente.get("/api/estado").json()["instituciones"][0]
    assert (suya()["debe_desde"], suya()["corresponde"]) == ({"suricata": "2026-09"}, {"suricata": "2026-09"})
    for quien, destino in ((cliente, None), (admin, id)):  # tampoco el administrador puede dejar un hueco
        s = quien.subir(suricata(3), institucion=destino)
        assert s["estado"] == "error" and "septiembre de 2026" in s["detalle"] and "en orden" in s["detalle"]
    for mes, despues in (("2026-09", "2026-10"), ("2026-10", "2026-11"), ("2026-11", "2026-11")):
        assert suya()["corresponde"]["suricata"] == mes
        assert cliente.subir(suricata(3, mes=mes))["estado"] == "listo"
        assert suya()["corresponde"]["suricata"] == despues
    assert suya()["entregas"]["suricata"] == ["2026-09", "2026-10", "2026-11"]


def test_un_tipo_activado_despues_se_exige_desde_entonces(admin, nueva, portal):
    nueva("Empresa Oeste", "oeste", alta=9)
    portal.plazos._catalogo = dict(portal.plazos._catalogo) | {"squid": None}
    portal.plazos.registrar_tipos()
    portal.plazos.registrar_tipos()  # en cada arranque: no cambia nada
    with portal.base.transaccion() as t:
        activados = {tipo: str(mes) for tipo, mes in t.ajustes.tipos_activados().items()}
    assert activados == {"suricata": "2000-01", "squid": "2026-11"}


def test_de_un_archivo_con_varios_meses_se_guarda_el_principal(admin, sur):
    varios = b"\n".join([suricata(30, 31, mes="2026-10"), suricata(*range(1, 31)), suricata(1, mes="2026-12")])
    s = admin.subir(varios, institucion=sur[0], accion=None)
    assert (s["mes"], s["eventos"], s["revision"]["fuera"]) == ("2026-11", 30, 3)
    admin.confirmar(s["id"], "guardar")
    assert valores(admin.tablero()) == [30, 0] and valores(admin.tablero(mes="2026-10")) == []


def test_avisa_de_los_dias_sin_datos(admin, sur):
    s = sur[1].subir(suricata(*range(1, 16)), accion=None)
    assert s["estado"] == "por_confirmar" and s["revision"]["sin_datos"] == list(range(16, 31))
    sur[1].confirmar(s["id"], "guardar")
    s = admin.subir(suricata(1, mes="2026-12"), institucion=sur[0], accion=None)  # hoy es 3 de diciembre
    assert s["revision"]["sin_datos"] == [2]


def con_sensor(contenido, sensor):
    return contenido.replace(b'"event_type"', b'"host": "%s", "event_type"' % sensor)


def test_avisa_si_el_log_parece_de_otro_equipo(admin, sur, norte):
    def revisar(contenido):
        return admin.subir(contenido, institucion=sur[0], accion=None)["revision"]
    admin.subir(con_sensor(MES_ENTERO, b"norte-1"), institucion=norte[0])
    octubre, noviembre = suricata(*range(1, 32), mes="2026-10"), MES_ENTERO
    assert not revisar(con_sensor(octubre, b"sur-1"))["equipos"]  # la primera vez no hay con qué comparar
    admin.subir(con_sensor(octubre, b"sur-1"), institucion=sur[0])
    assert not revisar(con_sensor(noviembre, b"sur-1"))["equipos"] and not revisar(noviembre)["equipos"]
    r = revisar(con_sensor(noviembre, b"norte-1"))
    assert (r["equipos"], r["habituales"]) == (["norte-1"], ["sur-1"]) and "Norte" not in str(r)


def test_acepta_el_archivo_comprimido(sur, config):
    _, cliente = sur
    partes = gzip.compress(suricata(*range(1, 20)) + b"\n") + gzip.compress(suricata(*range(20, 31)))
    assert cliente.subir(partes, accion=None)["eventos"] == 30
    for roto in (partes[:-9], partes[:60] + b"x" * 40 + partes[100:]):
        s = cliente.subir(roto)
        assert (s["estado"], s["detalle"]) == ("error", "El archivo .gz está dañado o incompleto.")
    larga = suricata(1)[:-1] + b', "relleno": "' + b"x" * 50_000 + b'"}\n'
    bomba = gzip.compress(larga * 250)  # 12 MB que comprimidos ocupan muy poco
    assert len(bomba) < config.max_subida and "supera el máximo de 10 MB" in cliente.subir(bomba)["detalle"]
    assert valores(cliente.tablero()) == [30, 0] and not list((config.datos / "entrada").iterdir())


def test_por_confirmar_se_puede_cancelar_y_otra_subida_lo_sustituye(sur, norte, admin, config):
    id, cliente = sur
    s = cliente.subir(suricata(3), accion=None)
    assert cliente.get("/api/estado").json()["en_curso"] == [s["id"]] and admin.get("/api/estado").json()["en_curso"] == []
    otra = cliente.subir(suricata(4), accion=None)
    assert len(guardados(config)) == 1 and cliente.confirmar(s["id"], "guardar").status_code == 409
    assert norte[1].confirmar(otra["id"], "guardar").status_code == 404
    assert norte[1].delete(f"/api/subidas/{otra['id']}").status_code == 404
    assert cliente.delete(f"/api/subidas/{otra['id']}").status_code == 204
    assert not guardados(config) and cliente.get("/api/estado").json()["en_curso"] == []


def test_la_institucion_no_decide_lo_que_sube_el_administrador(admin, sur):
    s = admin.subir(suricata(3), institucion=sur[0], accion=None)
    assert sur[1].confirmar(s["id"], "guardar").status_code == 404
    assert sur[1].delete(f"/api/subidas/{s['id']}").status_code == 404
    assert sur[1].get("/api/estado").json()["en_curso"] == []
    assert sur[1].subir(MES_ENTERO, accion=None)["estado"] == "listo"  # no le estorba
    s = admin.get(f"/api/subidas/{s['id']}").json()
    assert (s["estado"], s["actuales"]) == ("por_confirmar", 30)  # el administrador ve que entretanto llegó


def test_no_se_confirma_mientras_hay_otra_en_curso(admin, sur, portal):
    s = admin.subir(suricata(3), institucion=sur[0], accion=None)
    otra = portal.subidas.preparar(portal.acceso.identificar_activo(sur[1].cookies["portal_sesion"]), "suricata", None)
    assert admin.confirmar(s["id"], "guardar").status_code == 409
    portal.subidas._cambiar(otra, "error")
    assert admin.confirmar(s["id"], "guardar")["estado"] == "listo"


def test_por_confirmar_sobrevive_a_un_reinicio(sur, portal):
    s = sur[1].subir(suricata(3), accion=None)
    portal.subidas.reanudar()
    assert sur[1].confirmar(s["id"], "guardar")["estado"] == "listo"


def test_un_archivo_rechazado_conserva_los_datos_anteriores(sur, config):
    _, cliente = sur
    cliente.subir(suricata(3, 4))
    s = cliente.subir(b"no es un log\n" * 30)
    assert s["estado"] == "error" and s["detalle"].startswith("No tiene el formato de")
    assert valores(cliente.tablero()) == [2, 0]
    (aviso,) = cliente.avisos("rechazado")
    assert not aviso["leido"]
    cliente.post("/api/avisos/leidos", json={"aviso": aviso["id"]})
    assert cliente.avisos("rechazado") == []
    assert len(guardados(config)) == 1 and not list((config.datos / "entrada").iterdir())


def test_el_original_se_borra_en_cuanto_se_lee(sur, portal, config, monkeypatch):
    almacen, vistos = portal.subidas._eventos, []
    guardar = almacen.guardar

    def mirar(*args):
        vistos.extend(f.suffix for f in (config.datos / "entrada").iterdir())
        return guardar(*args)
    monkeypatch.setattr(almacen, "guardar", mirar)
    assert sur[1].subir(suricata(3))["estado"] == "listo"
    assert vistos == [".eventos"] and not list((config.datos / "entrada").iterdir())


def test_si_falla_el_guardado_siguen_los_datos_anteriores(sur, portal, config, monkeypatch):
    _, cliente = sur
    cliente.subir(suricata(3, 4))
    monkeypatch.setattr(portal.subidas._eventos, "guardar", lambda *_: 0)
    s = cliente.subir(suricata(3), accion="reemplazar")
    assert s["estado"] == "error" and "Vuelve a intentarlo" in s["detalle"]
    assert valores(cliente.tablero()) == [2, 0] and len(guardados(config)) == 1


def test_sin_los_datos_se_avisa_en_vez_de_mostrar_ceros(sur, config):
    _, cliente = sur
    cliente.subir(suricata(3))
    guardados(config)[0].unlink()
    assert cliente.get("/api/dashboard/suricata", params={"mes": "2026-11"}).status_code == 503


@pytest.mark.parametrize("contenido, estado", [(b"", 400), (b"x" * (2 * 1024 * 1024 + 1), 413)], ids=["vacío", "enorme"])
def test_subidas_que_no_se_aceptan(sur, contenido, estado):
    assert sur[1].subir(contenido).status_code == estado
    assert sur[1].subir(suricata(3))["estado"] == "listo"  # el intento no bloquea el mes


def test_tras_un_reinicio_se_descarta_lo_que_quedo_a_medias(sur, norte, portal, config):
    from app.dominio.modelos import Entrega, Estado, Subida
    from app.dominio.periodo import Mes
    sur[1].subir(suricata(3, 4))
    a_medias = [Subida("a" * 32, Entrega("suricata", sur[0], Mes(2026, 11)), Estado.PROCESANDO, None, 1),
                Subida("b" * 32, Entrega("suricata", norte[0], Mes(2026, 11)), Estado.RECIBIENDO, None)]
    with portal.base.transaccion() as t:
        for s in a_medias:
            t.subidas.crear(s, portal.subidas._reloj())
            (config.datos / "entrada" / f"{s.id}.original").write_bytes(b"x")
    portal.subidas.reanudar()
    assert not list((config.datos / "entrada").iterdir())
    for s, (_, cliente) in zip(a_medias, (sur, norte)):
        assert cliente.get(f"/api/subidas/{s.id}").json()["estado"] == "error"
    assert valores(sur[1].tablero()) == [2, 0]
    assert norte[1].subir(suricata(3))["estado"] == "listo"


def test_se_borra_lo_que_supera_la_retencion(sur, portal, reloj, config):
    _, cliente = sur
    cliente.subir(suricata(3))
    reloj.ir_a(2027, 11, 30)
    portal.retencion.retirar_antiguos()
    assert guardados(config)  # doce meses completos
    reloj.ir_a(2027, 12, 1)
    portal.retencion.retirar_antiguos()
    cliente.entrar("sur")
    assert not guardados(config) and cliente.get("/api/estado").json()["instituciones"][0]["entregas"] == {"suricata": []}
