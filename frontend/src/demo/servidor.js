// Hace de servidor dentro del navegador: responde a lo mismo que backend/app/api con datos inventados.
// Los cambios viven en memoria y se pierden al recargar. Nada sale del equipo.
import { dias, mes as nombreDeMes, mesAnio, mover, vence } from '../utiles/formato'
import { calcularPaneles, contar, eventosDe } from './eventos'

const TIPO = 'suricata'
const NOMBRE = 'Eventos de seguridad de la red'
const CLAVE = 'demo-bitacora'
export const CUENTAS = [
  { titulo: 'Administrador', usuario: 'admin', clave: CLAVE },
  { titulo: 'Institución', usuario: 'norte', clave: CLAVE },
]

export class Rechazo extends Error {
  constructor(estado, detalle) {
    super(detalle)
    this.estado = estado
  }
}
const exigir = (vale, estado, detalle) => {
  if (!vale) throw new Rechazo(estado, detalle)
}

const dos = (n) => String(n).padStart(2, '0')
const fecha = (d) => `${d.getFullYear()}-${dos(d.getMonth() + 1)}-${dos(d.getDate())}`

export function crearServidor(reloj = () => new Date()) {
  const hoy = () => fecha(reloj())
  const hace = (n, hora) => {
    const d = reloj()
    d.setDate(d.getDate() - n)
    return `${fecha(d)}T${hora}:00`
  }
  const exigido = () => mover(hoy().slice(0, 7), -1)
  const seguidos = (desde, hasta) => {
    const lista = []
    for (let m = desde; m <= hasta; m = mover(m, 1)) lista.push(m)
    return lista
  }

  let plazo = 5
  let ultimo = 100
  let perfil = null
  const nuevoId = () => ++ultimo
  const inicio = exigido()
  const institucion = (id, nombre, tamano, desde, hasta) => ({ id, nombre, tamano, desde: mover(inicio, desde), entregas: seguidos(mover(inicio, desde), mover(inicio, hasta)) })
  const instituciones = [
    institucion(611, 'Sucursal Centro', 520, -11, 0),
    institucion(724, 'Sucursal Este', 210, -5, 0),
    institucion(438, 'Sucursal Norte', 340, -11, 0),
    institucion(952, 'Sucursal Sur', 150, -6, -2), // debe dos meses
  ]
  const telegram = (alias, activo = true) => ({ alias, nombre: '', comprobado: true, activo })
  const usuario = (nombre, de, cuenta = null, clave = CLAVE, estrenado = true) => ({ id: nuevoId(), usuario: nombre, institucion: de, clave, estrenado, telegram: cuenta, leidos: new Set() })
  const usuarios = [
    usuario('admin', null),
    usuario('centro', 611, telegram('ejemplo_centro')), usuario('centro.redes', 611), usuario('este', 724, telegram('ejemplo_este', false)),
    usuario('norte', 438, telegram('ejemplo_norte')), usuario('norte.guardia', 438), usuario('sur', 952, null, CLAVE, false),
  ]
  const programados = [
    { id: 'p1', dia: 6, usuario: usuarios[1].id, correo: null, institucion: 611, fallo: '' },
    { id: 'p2', dia: 10, usuario: usuarios[0].id, correo: 'direccion@example.com', institucion: null, fallo: '' },
  ]
  const subidas = new Map()

  const buscar = (id) => instituciones.find((i) => i.id === id)
  const debidos = (i) => seguidos(i.desde, exigido()).filter((m) => !i.entregas.includes(m))
  const corresponde = (i) => debidos(i)[0] ?? exigido()
  const cuantos = (i, m) => contar(eventosDe(i, m))
  const aviso = (clase, i, m, detalle, creado) => ({ id: nuevoId(), clase, tipo: TIPO, institucion: i.id, nombre: i.nombre, mes: m, detalle, creado })
  const [centro, este, norte, sur] = instituciones
  const actividad = [
    aviso('entregado', norte, inicio, String(cuantos(norte, inicio)), hace(1, '16:20')),
    aviso('rechazado', sur, null, `Los datos son de ${mesAnio(inicio).toLowerCase()}. Antes hay que entregar ${mesAnio(corresponde(sur)).toLowerCase()}: los meses se entregan en orden.`, hace(1, '11:05')),
    aviso('entregado', este, inicio, String(cuantos(este, inicio)), hace(2, '09:48')),
    aviso('entregado', centro, inicio, String(cuantos(centro, inicio)), hace(2, '08:31')),
  ]

  // --- Quién pregunta y qué puede ver ---

  const conSesion = () => {
    exigir(perfil, 401, 'Inicia sesión para continuar.')
    return perfil
  }
  const activo = () => {
    exigir(conSesion().estrenado || perfil.entroConLaDemo, 403, 'Cambia la contraseña temporal para continuar.')
    return perfil
  }
  const esAdmin = () => activo().institucion === null
  const soloAdmin = () => exigir(esAdmin(), 403, 'Solo el administrador puede hacer esto.')
  const ambito = (pedida) => {
    if (esAdmin()) return pedida
    exigir(pedida === null || pedida === perfil.institucion, 403, 'No tienes acceso a esa institución.')
    return perfil.institucion
  }
  const visibles = (id) => (id === null ? instituciones : [buscar(id)])
  const verPerfil = (u) => ({ usuario: u.usuario, admin: u.institucion === null, institucion: u.institucion, cambiar_clave: !u.estrenado && !u.entroConLaDemo })

  function avisos() {
    const mias = visibles(ambito(null))
    const vencidos = mias.flatMap((i) => debidos(i).filter((m) => vence(m, plazo) < hoy())
      .map((m) => ({ id: Number(`${i.id}${m.replace('-', '')}`), clase: 'vencido', tipo: TIPO, institucion: i.id, nombre: i.nombre, mes: m, detalle: '', creado: `${vence(m, plazo)}T09:00:00` })))
    return [
      ...vencidos.map((a) => ({ ...a, leido: perfil.leidos.has(a.id) })),
      ...actividad.filter((a) => mias.some((i) => i.id === a.institucion) && !perfil.leidos.has(a.id)).map((a) => ({ ...a, leido: false })),
    ]
  }

  // --- Dashboard ---

  function periodo(q) {
    const mes = q.get('mes')
    const desde = Number(q.get('desde') ?? 1)
    const hasta = Math.min(Number(q.get('hasta') ?? 31), dias(mes))
    exigir(desde >= 1 && desde <= hasta, 400, 'El primer día debe ser anterior al último.')
    return { mes, desde, hasta }
  }
  const pedida = (q) => ambito(q.has('institucion') ? Number(q.get('institucion')) : null)

  function dashboard(q) {
    const { mes, desde, hasta } = periodo(q)
    const mias = visibles(pedida(q))
    const con = (m) => mias.filter((i) => i.entregas.includes(m))
    const ahora = con(mes)
    if (!ahora.length) return { tipo: TIPO, nombre: NOMBRE, con_datos: 0, paneles: [] }
    const previo = mover(mes, -1)
    const diasAnteriores = dias(previo)
    const completo = desde === 1 && hasta === dias(mes)
    const [a, b] = completo ? [1, diasAnteriores] : [desde, Math.min(hasta, diasAnteriores)]
    const comparable = a <= b && String(con(previo).map((i) => i.id)) === String(ahora.map((i) => i.id))
    const entre = (m, x, y) => ahora.flatMap((i) => eventosDe(i, m)).filter((e) => e.dia >= x && e.dia <= y)
    const filtros = Object.fromEntries(q.getAll('filtro').map((f) => [f.slice(0, f.indexOf(':')), f.slice(f.indexOf(':') + 1)]))
    return { tipo: TIPO, nombre: NOMBRE, con_datos: ahora.length, paneles: calcularPaneles({
      eventos: entre(mes, desde, hasta), anteriores: comparable ? entre(previo, a, b) : null, filtros, desde, hasta, mesAnterior: nombreDeMes(previo), diasAnteriores }) }
  }

  // --- Subidas: el archivo no se lee. Llega el mes que toca, con eventos inventados ---

  function subir(q) {
    const id = pedida(q)
    exigir(id !== null && buscar(id), 400, 'Elige la institución.')
    const i = buscar(id)
    const mes = corresponde(i)
    const s = { id: `s${nuevoId()}`, tipo: TIPO, institucion: id, mes, estado: 'comprobando', eventos: 0, detalle: '', actuales: i.entregas.includes(mes) ? cuantos(i, mes) : null, revision: null, consultas: 0 }
    subidas.set(s.id, s)
    return { id: s.id }
  }
  const subida = (id) => {
    const s = subidas.get(id)
    exigir(s && ambito(s.institucion) === s.institucion, 404, 'Esa subida no existe.')
    return s
  }
  function terminar(s) {
    const i = buscar(s.institucion)
    if (!i.entregas.includes(s.mes)) i.entregas = [...i.entregas, s.mes].sort()
    s.estado = 'listo'
    const d = reloj()
    actividad.unshift(aviso('entregado', i, s.mes, String(s.eventos), `${hoy()}T${dos(d.getHours())}:${dos(d.getMinutes())}:00`))
  }
  function verSubida(id) {
    const s = subida(id)
    if (s.estado === 'comprobando' && ++s.consultas > 1) s.estado = 'procesando'
    else if (s.estado === 'procesando') {
      s.eventos = cuantos(buscar(s.institucion), s.mes)
      if (!s.confirmada && (esAdmin() || s.actuales !== null)) {
        const con_datos = Array.from({ length: dias(s.mes) }, (_, n) => n + 1)
        Object.assign(s, { estado: 'por_confirmar', revision: { fuera: 0, con_datos, sin_datos: [], equipos: [], habituales: [] } })
      } else terminar(s)
    }
    const { consultas, confirmada, ...visible } = s
    return visible
  }

  // --- Usuarios e informes programados ---

  const temporal = () => Array.from({ length: 3 }, () => Array.from({ length: 4 }, () => 'abcdefghjkmnpqrstuvwxyz23456789'[Math.floor(Math.random() * 31)]).join('')).join('-')
  function leerAlias(texto) {
    if (!texto?.trim()) return null
    const alias = /^(?:(?:https:\/\/)?t\.me\/|@)?([A-Za-z][A-Za-z0-9_]{3,31})$/.exec(texto.trim())?.[1]
    exigir(alias, 400, 'Escribe el usuario de Telegram, como @nombre: letras sin acento, números y guion bajo.')
    return telegram(alias, false)
  }
  function crearUsuario(de, datos) {
    const nombre = datos.usuario.trim()
    exigir(/^[A-Za-z0-9][A-Za-z0-9._-]{2,63}$/.test(nombre), 422)
    exigir(!usuarios.some((u) => u.usuario.toLowerCase() === nombre.toLowerCase()), 409, 'Ese usuario ya existe.')
    const cuenta = leerAlias(datos.telegram)
    return () => {
      const clave = temporal()
      usuarios.push(usuario(nombre, de, cuenta, clave, false))
      return { usuario: nombre, clave }
    }
  }
  const verUsuario = ({ id, usuario: nombre, institucion: de, estrenado, telegram: cuenta }) => ({ id, usuario: nombre, institucion: de, estrenado, telegram: cuenta })
  const cliente = (id) => {
    const u = usuarios.find((x) => x.id === Number(id) && x.institucion !== null)
    exigir(u, 404, 'Ese usuario no existe.')
    return u
  }
  const programado = (id) => {
    const p = programados.find((x) => x.id === id)
    exigir(p, 404, 'Ese envío ya no existe.')
    return p
  }
  const validarDia = (dia, texto) => exigir(Number.isInteger(dia) && dia >= 1 && dia <= 28, 400, texto)
  const proximo = (dia) => `${Number(hoy().slice(8)) <= dia ? hoy().slice(0, 7) : mover(hoy().slice(0, 7), 1)}-${dos(dia)}`

  const RUTAS = [
    ['GET', /^\/sesion$/, () => verPerfil(conSesion())],
    ['POST', /^\/sesion$/, (_, { usuario: nombre, clave }) => {
      const u = usuarios.find((x) => x.usuario.toLowerCase() === nombre.toLowerCase() && x.clave === clave)
      exigir(u, 401, 'Usuario o contraseña incorrectos.')
      perfil = Object.assign(u, { entroConLaDemo: clave === CLAVE })
      return verPerfil(u)
    }],
    ['DELETE', /^\/sesion$/, () => { perfil = null }],
    ['PUT', /^\/clave$/, (_, { actual, nueva }) => {
      const u = conSesion()
      if (!verPerfil(u).cambiar_clave) exigir(actual === u.clave, 400, 'La contraseña actual no es correcta.')
      exigir(nueva.length >= 10, 400, 'La contraseña debe tener al menos 10 caracteres.')
      Object.assign(u, { clave: nueva, estrenado: true })
    }],
    ['GET', /^\/estado$/, () => ({
      hoy: hoy(), plazo, meses: seguidos(mover(exigido(), -11), exigido()).reverse(), en_curso: [], tipos: [{ id: TIPO, nombre: NOMBRE }],
      instituciones: visibles(ambito(null)).map((i) => ({ id: i.id, nombre: i.nombre, entregas: { [TIPO]: [...i.entregas] }, debe_desde: { [TIPO]: i.desde }, corresponde: { [TIPO]: corresponde(i) } })),
      avisos: avisos(), telegram: { bot: null }, envio_de_informes: { telegram: true, correo: true },
    })],
    ['GET', /^\/dashboard\/suricata$/, (_, __, q) => dashboard(q)],
    ['GET', /^\/informe$/, (_, __, q) => {
      const { mes } = periodo(q)
      exigir(visibles(pedida(q)).some((i) => i.entregas.includes(mes)), 404, `No hay datos de ${nombreDeMes(mes)} para exportar.`)
      return { archivo: '/demo/informe-de-ejemplo.pdf' }
    }],
    ['POST', /^\/subidas$/, (_, __, q) => subir(q)],
    ['GET', /^\/subidas\/(\w+)$/, ([id]) => verSubida(id)],
    ['POST', /^\/subidas\/(\w+)\/confirmar$/, ([id]) => { Object.assign(subida(id), { estado: 'procesando', confirmada: true }); return { id } }],
    ['DELETE', /^\/subidas\/(\w+)$/, ([id]) => { subida(id).estado = 'cancelada' }],
    ['POST', /^\/avisos\/leidos$/, (_, { aviso: id }) => { activo(); (id === null ? avisos().map((a) => a.id) : [id]).forEach((x) => perfil.leidos.add(x)) }],
    ['PUT', /^\/plazo$/, (_, { dia }) => { soloAdmin(); validarDia(dia, 'El plazo debe ser un día entre 1 y 28.'); plazo = dia }],
    ['POST', /^\/instituciones$/, (_, datos) => {
      soloAdmin()
      const nombre = datos.nombre.trim()
      exigir(!instituciones.some((i) => i.nombre.toLowerCase() === nombre.toLowerCase()), 409, 'Esa institución ya existe.')
      const id = 1000 + nuevoId()
      const alta = crearUsuario(id, datos)()
      instituciones.push({ id, nombre, tamano: 260, desde: hoy().slice(0, 7), entregas: [] })
      instituciones.sort((a, b) => a.nombre.localeCompare(b.nombre))
      return { id, ...alta }
    }],
    ['GET', /^\/usuarios$/, () => { soloAdmin(); return usuarios.filter((u) => u.institucion !== null).map(verUsuario) }],
    ['POST', /^\/instituciones\/(\d+)\/usuarios$/, ([id], datos) => { soloAdmin(); return crearUsuario(Number(id), datos)() }],
    ['POST', /^\/usuarios\/(\d+)\/clave$/, ([id]) => { soloAdmin(); const u = Object.assign(cliente(id), { clave: temporal(), estrenado: false }); return { usuario: u.usuario, clave: u.clave } }],
    ['PUT', /^\/usuarios\/(\d+)\/telegram$/, ([id], datos) => { soloAdmin(); cliente(id).telegram = leerAlias(datos.telegram) }],
    ['DELETE', /^\/usuarios\/(\d+)$/, ([id]) => { soloAdmin(); usuarios.splice(usuarios.indexOf(cliente(id)), 1) }],
    ['GET', /^\/telegram$/, () => { soloAdmin(); return perfil.telegram }],
    ['PUT', /^\/telegram$/, (_, datos) => { soloAdmin(); perfil.telegram = leerAlias(datos.telegram) }],
    ['GET', /^\/programados$/, () => {
      soloAdmin()
      return { programados: programados.map((p) => ({ ...p, proximo: proximo(p.dia) })), personas: usuarios.filter((u) => u.telegram).map(({ id, usuario: nombre, institucion: de, telegram: cuenta }) => ({ id, usuario: nombre, institucion: de, telegram: cuenta })) }
    }],
    ['POST', /^\/programados$/, (_, { dia, institucion: de = null, usuario: a = null, correo = '' }) => {
      soloAdmin()
      validarDia(dia, 'Elige un día entre 1 y 28.')
      const quien = usuarios.find((u) => u.id === (a ?? perfil.id))
      programados.push({ id: `p${nuevoId()}`, dia, usuario: quien.id, correo: a === null ? correo : null, institucion: quien.institucion ?? de, fallo: '' })
    }],
    ['PUT', /^\/programados\/(\w+)$/, ([id], { dia }) => { soloAdmin(); validarDia(dia, 'Elige un día entre 1 y 28.'); programado(id).dia = dia }],
    ['DELETE', /^\/programados\/(\w+)$/, ([id]) => { soloAdmin(); programados.splice(programados.indexOf(programado(id)), 1) }],
    ['POST', /^\/programados\/(\w+)\/enviar$/, () => { soloAdmin(); throw new Rechazo(409, 'En la demo no se envía nada.') }],
  ]

  /** Lo que devolvería el servidor, o undefined si no hay cuerpo. Lanza Rechazo. */
  return function responder(metodo, direccion, datos = {}) {
    const [ruta, consulta] = direccion.split('?')
    for (const [m, patron, atender] of RUTAS) {
      const partes = m === metodo && patron.exec(ruta)
      if (partes) return atender(partes.slice(1), datos, new URLSearchParams(consulta))
    }
    throw new Rechazo(404, 'No está en la demo.')
  }
}
