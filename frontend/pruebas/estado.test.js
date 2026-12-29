// npm test   Comprueba la lógica de la interfaz con un servidor simulado.
import assert from 'node:assert/strict'
import { beforeEach, test } from 'node:test'

const respuestas = new Map()
let pedidas = []
globalThis.fetch = async (url, { method }) => {
  const clave = `${method} ${url.split('?')[0]}`
  pedidas.push(`${method} ${url}`)
  const r = respuestas.get(clave)
  if (r instanceof Error) throw r
  const { estado = 200, datos = {}, espera } = r ?? {}
  await espera
  return new Response(estado === 204 ? null : JSON.stringify(datos), { status: estado })
}
globalThis.addEventListener ??= () => {}

const { sesion, entrar, salir } = await import('../src/estado/sesion.js')
const { portal, refrescar, debeEntregar, estadoDelMes, estadoConjunto, atrasados, aniosGuardados, mesesDe } = await import('../src/estado/portal.js')
const { seleccion, irA, elegirDias, elegirMes, elegirInstitucion, alternarFiltro } = await import('../src/estado/seleccion.js')
const { subida, subir, usarSelector, recibirArchivo, confirmar, cancelar, siguiente, soltar } = await import('../src/estado/subida.js')
const { asociarme, miTelegram } = await import('../src/estado/telegram.js')
const { describir } = await import('../src/utiles/descripcion.js')
const { agruparUsuarios, asociarTelegram } = await import('../src/estado/usuarios.js')
const { credenciales, entregar } = await import('../src/estado/credenciales.js')
const { interfaz } = await import('../src/estado/interfaz.js')
const { actividad, delPortal } = await import('../src/estado/avisos.js')
const { advertencias, rangos } = await import('../src/utiles/revision.js')
const { comparado, flecha } = await import('../src/utiles/formato.js')
await import('../src/estado/arranque.js')

const enviados = []
globalThis.XMLHttpRequest = class {
  upload = {}
  open(_, ruta) { enviados.push(ruta) }
  setRequestHeader() {}
  send() {
    Object.assign(this, { status: 202, responseText: '{"id":"s1"}' })
    this.onload()
  }
}
globalThis.removeEventListener ??= () => {}
const SIN_AVISOS = { fuera: 0, con_datos: [1], sin_datos: [], equipos: [], habituales: [] }
const leida = (mas) => ({ datos: { id: 's1', institucion: 1, tipo: 'suricata', mes: '2026-08', eventos: 9, detalle: '', actuales: null, revision: SIN_AVISOS, estado: 'por_confirmar', ...mas } })

const inst = (id, nombre, meses = []) => ({ id, nombre, entregas: { suricata: meses }, debe_desde: { suricata: '2026-09' }, corresponde: { suricata: '2026-10' } })
const estado = (...instituciones) => ({ datos: { hoy: '2026-12-10', plazo: 5, meses: [], tipos: [{ id: 'suricata', nombre: 'Suricata' }], instituciones, en_curso: [], avisos: [] } })

async function entrarComo(institucion, datos) {
  respuestas.set('POST /api/sesion', { datos: { usuario: 'u', admin: institucion === null, institucion, cambiar_clave: false } })
  respuestas.set('GET /api/estado', datos)
  await entrar('u', 'c')
}

beforeEach(async () => {
  respuestas.set('DELETE /api/sesion', { estado: 204 })
  if (sesion.perfil) await salir()
  pedidas = []
})

test('el administrador empieza por el mes exigido y el cliente por su último mes', async () => {
  await entrarComo(null, estado(inst(1, 'Sur')))
  assert.deepEqual([seleccion.institucion, seleccion.mes, seleccion.hasta], [null, '2026-11', 30])
  await salir()
  await entrarComo(1, estado(inst(1, 'Sur', ['2026-10', '2026-09'])))
  assert.deepEqual([seleccion.institucion, seleccion.mes], [1, '2026-10'])
})

test('si el servidor no cierra la sesión, no se aparenta', async () => {
  await entrarComo(null, estado(inst(1, 'Sur')))
  respuestas.set('DELETE /api/sesion', new TypeError('sin red'))
  await salir()
  assert.ok(sesion.perfil && portal.datos)
  await Promise.resolve()
  assert.match(interfaz.mensaje, /No se pudo cerrar la sesión/)
})

test('una respuesta atrasada no se muestra al siguiente usuario', async () => {
  await entrarComo(null, estado(inst(1, 'Sur'), inst(2, 'Norte')))
  let soltar
  respuestas.set('GET /api/estado', { ...estado(inst(1, 'Sur'), inst(2, 'Norte')), espera: new Promise((ok) => (soltar = ok)) })
  const atrasada = refrescar()
  await salir()
  await entrarComo(1, estado(inst(1, 'Sur')))
  soltar()
  await atrasada
  assert.deepEqual(portal.datos.instituciones.map((i) => i.nombre), ['Sur'])
})

test('subir pide la institución, no el mes, y espera la decisión', async () => {
  await entrarComo(null, estado(inst(1, 'Sur', ['2026-11'])))
  let abierto = 0
  usarSelector(() => abierto++)
  subir()
  assert.ok(subida.eligiendo && !abierto)
  seleccion.institucion = 1
  subir()
  assert.ok(!subida.eligiendo && abierto === 1)
  respuestas.set('GET /api/subidas/s1', leida({ actuales: 5 }))
  await recibirArchivo({ name: 'eve.json' })
  assert.equal(enviados.at(-1), '/api/subidas?institucion=1&tipo=suricata')
  assert.deepEqual([subida.porConfirmar.mes, subida.porConfirmar.actuales, subida.fase], ['2026-08', 5, null])
  // Entretanto cambió algo y el servidor no lo acepta: se vuelve a preguntar
  respuestas.set('POST /api/subidas/s1/confirmar', { estado: 409, datos: { detail: 'Ese mes ya tiene datos.' } })
  await confirmar('guardar')
  assert.ok(subida.porConfirmar && subida.fase === null)
  respuestas.set('POST /api/subidas/s1/confirmar', { estado: 202 })
  respuestas.set('GET /api/subidas/s1', leida({ estado: 'listo' }))
  await confirmar('agregar')
  assert.deepEqual([subida.fase, subida.porConfirmar, seleccion.mes], ['listo', null, '2026-08'])
})

test('una subida por confirmar reaparece al entrar y se puede cancelar', async () => {
  respuestas.set('GET /api/subidas/s1', leida())
  const datos = estado(inst(1, 'Sur'))
  datos.datos.en_curso = ['s1']
  await entrarComo(1, datos)
  await new Promise((ok) => setTimeout(ok))
  assert.ok(subida.porConfirmar)
  respuestas.set('DELETE /api/subidas/s1', new TypeError('sin red'))
  await cancelar()
  assert.ok(subida.porConfirmar)
  respuestas.set('DELETE /api/subidas/s1', { estado: 204 })
  await cancelar()
  assert.equal(subida.porConfirmar, null)
})

test('se pide el mes que corresponde a la institución elegida', async () => {
  await entrarComo(1, estado(inst(1, 'Sur')))
  assert.equal(siguiente.value, '2026-10')
  await salir()
  await entrarComo(null, estado(inst(1, 'Sur')))
  assert.equal(siguiente.value, null)
})

test('las advertencias se explican con palabras', () => {
  assert.deepEqual([[3], [1, 2], [1, 2, 3, 8, 16, 17, 18]].map(rangos), ['3', '1 y 2', '1 al 3, 8 y 16 al 18'])
  const de = (mas) => advertencias({ mes: '2026-11', revision: { ...SIN_AVISOS, ...mas } })
  assert.deepEqual(de({}), [])
  assert.deepEqual(de({ con_datos: [1, 2, 3], sin_datos: [4, 5] }), ['Solo tiene datos del 1 al 3 de noviembre.'])
  assert.deepEqual(de({ con_datos: [1, 3], sin_datos: [2] }), ['Falta el día 2.'])
  assert.match(de({ fuera: 1200, equipos: ['a'], habituales: ['b', 'c'] }).join(), /1\u202f200 eventos son de otros meses.*viene de a .* de b, c\./)
})

test('los días se mantienen ordenados y se conservan si el destino no cambia', () => {
  elegirMes('2026-02')
  assert.equal(seleccion.hasta, 28)
  elegirDias(10, 4)
  assert.deepEqual([seleccion.desde, seleccion.hasta], [4, 10])
  irA({ ...seleccion })
  assert.equal(seleccion.desde, 4)
})

test('una institución no debe los meses anteriores a su alta', () => {
  assert.ok(debeEntregar(inst(1, 'Sur'), 'suricata', '2026-09') && !debeEntregar(inst(1, 'Sur'), 'suricata', '2026-08'))
})

test('cada mes dice cómo va su entrega', async () => {
  const datos = estado(inst(1, 'Sur', ['2026-09']), inst(2, 'Norte', ['2026-09', '2026-10', '2026-11']))
  datos.datos.meses = ['2026-12', '2026-11', '2026-10', '2026-09', '2026-08']
  await entrarComo(null, datos)
  const [sur, norte] = portal.datos.instituciones
  const estados = (f) => ['2026-08', '2026-09', '2026-10', '2026-11', '2026-12'].map(f)
  assert.deepEqual(estados((m) => estadoDelMes(sur, 'suricata', m)), ['fuera', 'entregado', 'atrasado', 'atrasado', 'futuro'])
  assert.deepEqual(estados((m) => estadoConjunto([norte, sur], 'suricata', m)), ['fuera', 'entregado', 'atrasado', 'atrasado', 'futuro'])
  assert.deepEqual([atrasados(sur, 'suricata'), atrasados(norte, 'suricata')], [['2026-10', '2026-11'], []])
  portal.datos.hoy = '2026-12-05' // el último día del plazo todavía no es un atraso
  assert.equal(estadoDelMes(sur, 'suricata', '2026-11'), 'pendiente')
})

test('se puede ver cada año del que se guardan meses', async () => {
  await entrarComo(null, estado(inst(1, 'Sur')))
  const [sur] = portal.datos.instituciones
  const anios = (hoy) => {
    portal.datos.hoy = hoy
    return aniosGuardados([sur], 'suricata')
  }
  assert.deepEqual([mesesDe('2026').length, mesesDe('2026')[0], mesesDe('2026').at(-1)], [12, '2026-01', '2026-12'])
  assert.deepEqual(anios('2026-12-10'), ['2025', '2026']) // queda diciembre de 2025
  assert.deepEqual(anios('2027-01-02'), ['2026']) // en enero se exige diciembre
  assert.deepEqual(anios('2027-02-28'), ['2026', '2027'])
  sur.entregas.suricata = ['2027-01'] // el administrador adelantó el mes en curso
  assert.deepEqual(anios('2027-01-20'), ['2026', '2027'])
})

test('la contraseña nueva aparece tras cerrarse el panel, y no se queda para el siguiente usuario', async (t) => {
  t.mock.timers.enable({ apis: ['setTimeout'] })
  await entrarComo(null, estado(inst(1, 'Sur')))
  interfaz.panel = 'usuarios'
  entregar({ usuario: 'ana', clave: 'x' })
  assert.deepEqual([interfaz.panel, credenciales.value], [null, null])
  t.mock.timers.tick(2000)
  assert.equal(credenciales.value.usuario, 'ana')
  await salir()
  assert.equal(credenciales.value, null)
  await entrarComo(null, estado(inst(1, 'Sur')))
  entregar({ usuario: 'ana', clave: 'x' })
  await salir()
  t.mock.timers.tick(2000)
  assert.equal(credenciales.value, null)
})

test('los filtros se piden al servidor y se quitan al cambiar de mes o de institución', async () => {
  await entrarComo(null, estado(inst(1, 'Sur', ['2026-11']), inst(2, 'Norte', ['2026-11'])))
  alternarFiltro('ip', '2001:db8::1')
  alternarFiltro('firma', 'ET SCAN')
  await new Promise((ok) => setTimeout(ok))
  assert.match(decodeURIComponent(pedidas.at(-1)), /filtro=ip:2001:db8::1&filtro=firma:ET\+SCAN$/)
  alternarFiltro('ip', '2001:db8::1')
  assert.deepEqual(seleccion.filtros, { firma: 'ET SCAN' })
  elegirInstitucion(2)
  assert.deepEqual([seleccion.filtros, seleccion.mes], [{}, '2026-11'])
  alternarFiltro('ip', 'a')
  elegirMes('2026-10')
  assert.deepEqual(seleccion.filtros, {})
})

test('el fallo de las copias no se mezcla con las entregas', async () => {
  const datos = estado(inst(1, 'Sur'))
  datos.datos.avisos = ['copia_fallida', 'entregado', 'vencido'].map((clase, id) => ({ id, clase }))
  await entrarComo(null, datos)
  assert.deepEqual([delPortal.value, actividad.value].map((l) => l.map((a) => a.clase)), [['copia_fallida'], ['entregado']])
})

test('un archivo soltado necesita saber de qué institución es', async () => {
  await entrarComo(null, estado(inst(1, 'Sur', ['2026-11'])))
  const antes = enviados.length
  await soltar({ name: 'eve.json' })
  assert.equal(enviados.length, antes)
  seleccion.institucion = 1
  respuestas.set('GET /api/subidas/s1', leida())
  await soltar({ name: 'eve.json' })
  assert.equal(enviados.at(-1), '/api/subidas?institucion=1&tipo=suricata')
  respuestas.set('DELETE /api/subidas/s1', { estado: 204 })
  await cancelar()
})

test('la comparación con el mes anterior se lee como una frase', () => {
  assert.deepEqual([[6000, 5000], [3, 4], [1045, 1000], [5, 0], [0, 0]].map((x) => comparado(...x, 'octubre').titulo),
    ['20 % más que en octubre', '25 % menos que en octubre', '4,5 % más que en octubre', '5 más que en octubre', 'Igual que en octubre'])
  assert.deepEqual([comparado(1, 5000, 'octubre').detalle, comparado(1, 2, 'octubre', false).detalle], ['Octubre: 5\u202f000', 'Octubre, mismos días: 2'])
  assert.deepEqual([flecha(2, 2), flecha(1, 3), flecha(1500, 0)], ['=', '▼ 2', '▲ 1\u202f500'])
})

test('el administrador asocia su Telegram y el de los usuarios', async () => {
  await entrarComo(1, estado(inst(1, 'Sur')))
  pedidas = []
  respuestas.set('PUT /api/telegram', { estado: 204 })
  respuestas.set('GET /api/telegram', { datos: null })
  respuestas.set('PUT /api/usuarios/4/telegram', { estado: 204 })
  await asociarme('@jefa')
  assert.equal(await miTelegram(), null)
  await asociarTelegram(4, '@ana')
  assert.deepEqual(pedidas, ['PUT /api/telegram', 'GET /api/telegram', 'PUT /api/usuarios/4/telegram'])
})

test('los nombres técnicos se explican, y lo que no se conoce queda como está', () => {
  assert.deepEqual(describir('firma', 'ET SCAN Potential SSH Scan'), { nombre: 'Potential SSH Scan', detalle: 'Exploración de la red' })
  assert.deepEqual(describir('firma', 'SURICATA STREAM excessive retransmissions'), { nombre: 'STREAM excessive retransmissions', detalle: 'Tráfico fuera de lo normal' })
  for (const f of ['Regla propia', 'ET OTRO algo', 'ET SCAN']) assert.deepEqual(describir('firma', f), { nombre: f, detalle: '' })
  const interna = (ip) => describir('ip_origen', ip).detalle === 'Equipo de la red interna'
  assert.deepEqual(['10.1.2.3', '172.16.0.1', '192.168.1.1', 'fd00::1', 'fe80::1'].map(interna), Array(5).fill(true))
  assert.deepEqual(['8.8.8.8', '172.32.0.1', '100.10.0.1', '2001:db8::1'].map(interna), Array(4).fill(false))
  assert.deepEqual(describir('clase', 'dns', { dns: 'Consultas' }), { nombre: 'Consultas', detalle: '' })
  assert.equal(describir('clase', 'nuevo', { dns: 'Consultas' }).nombre, 'nuevo')
})

test('la lista de usuarios se filtra por nombre y por institución', () => {
  const usuarios = [{ id: 1, usuario: 'Ana', institucion: 1 }, { id: 2, usuario: 'luis', institucion: 2 }, { id: 3, usuario: 'mariana', institucion: 2 }]
  const ver = (...x) => agruparUsuarios(usuarios, [inst(1, 'Norte'), inst(2, 'Sur'), inst(3, 'Vacía')], ...x).map((g) => [g.nombre, g.usuarios.map((u) => u.id)])
  assert.deepEqual(ver(), [['Norte', [1]], ['Sur', [2, 3]]])
  assert.deepEqual([ver(' ANA '), ver('', 2), ver('ana', 2), ver('nadie')], [[['Norte', [1]], ['Sur', [3]]], [['Sur', [2, 3]]], [['Sur', [3]]], []])
})
