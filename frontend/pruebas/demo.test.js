import assert from 'node:assert/strict'
import { test } from 'node:test'
import { crearServidor } from '../src/demo/servidor.js'

const CLAVE = 'demo-bitacora'
const abrir = (usuario, reloj = () => new Date(2026, 11, 10, 12)) => {
  const r = crearServidor(reloj)
  r('POST', '/sesion', { usuario, clave: CLAVE })
  return r
}
const paneles = (r, q) => r('GET', `/dashboard/suricata?mes=2026-11&${q}`).paneles
const suma = (filas) => filas.reduce((s, [, n]) => s + n, 0)
const falla = (estado, f) => assert.throws(f, (e) => e.estado === estado)

test('las cifras cuadran entre sí, con y sin filtros', () => {
  const r = abrir('admin')
  const [eventos, alertas, porDia, alertasPorDia, , firmas, , clases] = paneles(r, 'desde=1&hasta=30')
  assert.equal(suma(porDia.filas), eventos.valor)
  assert.equal(suma(alertasPorDia.filas), alertas.valor)
  assert.ok(eventos.anterior > 0 && porDia.filas_anteriores.length === 30)
  const [firma, veces] = firmas.filas[0]
  const con = paneles(r, `desde=1&hasta=30&filtro=${encodeURIComponent(`firma:${firma}`)}`)
  assert.deepEqual([con[0].valor, con[1].valor], [veces, veces])
  const flujos = clases.filas.find(([c]) => c === 'flow')[1]
  const de = paneles(r, 'desde=1&hasta=30&filtro=clase:flow')
  assert.deepEqual([de[0].valor, de[1].valor], [flujos, 0])
})

test('la suma de las instituciones es el total y los días recortan', () => {
  const r = abrir('admin')
  const total = paneles(r, '')[0].valor
  const partes = r('GET', '/estado').instituciones.map((i) => paneles(r, `institucion=${i.id}`)[0]?.valor ?? 0)
  assert.equal(partes.reduce((a, b) => a + b), total)
  assert.equal(paneles(r, 'desde=5&hasta=9')[2].filas.length, 5)
})

test('subir entrega el mes más antiguo que se debe', () => {
  const r = abrir('admin')
  const sur = () => r('GET', '/estado').instituciones.find((i) => i.nombre === 'Sucursal Sur')
  const vencidos = () => r('GET', '/estado').avisos.filter((a) => a.clase === 'vencido').length
  assert.deepEqual([sur().corresponde.suricata, vencidos()], ['2026-10', 2])
  const { id } = r('POST', `/subidas?institucion=${sur().id}&tipo=suricata`)
  let s
  for (let n = 0; n < 6 && s?.estado !== 'por_confirmar'; n++) s = r('GET', `/subidas/${id}`)
  assert.deepEqual([s.estado, s.mes, s.actuales], ['por_confirmar', '2026-10', null])
  r('POST', `/subidas/${id}/confirmar`, { accion: 'guardar' })
  assert.equal(r('GET', `/subidas/${id}`).estado, 'listo')
  assert.deepEqual([sur().corresponde.suricata, vencidos()], ['2026-11', 1])
})

test('una institución solo ve lo suyo', () => {
  const r = abrir('norte')
  assert.deepEqual(r('GET', '/estado').instituciones.map((i) => i.nombre), ['Sucursal Norte'])
  falla(403, () => r('GET', '/dashboard/suricata?mes=2026-11&institucion=611'))
  falla(403, () => r('GET', '/usuarios'))
  falla(401, () => crearServidor()('GET', '/estado'))
})

test('un usuario nuevo entra con su contraseña temporal y la cambia', () => {
  const r = abrir('admin')
  const { usuario, clave } = r('POST', '/instituciones/611/usuarios', { usuario: 'nuevo', telegram: '' })
  assert.equal(r('POST', '/sesion', { usuario, clave }).cambiar_clave, true)
  falla(403, () => r('GET', '/estado'))
  r('PUT', '/clave', { nueva: 'otra-clave-larga' })
  assert.equal(r('GET', '/estado').instituciones.length, 1)
})

test('sirve cualquier día del año', () => {
  for (let d = 0; d < 366; d += 5) {
    const r = abrir('admin', () => new Date(2027, 0, 1 + d, 12))
    const { meses, avisos } = r('GET', '/estado')
    assert.ok(r('GET', `/dashboard/suricata?mes=${meses[0]}`).con_datos === 3 && avisos.length)
  }
})
