// Eventos inventados. Siempre salen los mismos para una institución y un mes, y todos los paneles se cuentan sobre ellos.
import { dias } from '../utiles/formato'

const CLASES = [['flow', 1], ['dns', 0.62], ['tls', 0.41], ['http', 0.16], ['ssh', 0.02]]
const FUERA = ['203.0.113.45', '198.51.100.23', '192.0.2.77', '203.0.113.9']
const DE_FUERA = [['ET SCAN Potential SSH Scan', 1], ['ET SCAN Suspicious inbound to MSSQL port 1433', 0.7], ['ET WEB_SERVER SQL Injection Attempt', 0.25], ['ET DROP Known Bad Address', 0.4]]
const DE_DENTRO = [['ET POLICY Dropbox Client Broadcasting', 0.5], ['ET MALWARE Suspicious User-Agent', 0.18], ['ET INFO Observed DNS Query to .top Domain', 0.35]]

function azar(semilla) {
  let a = 2166136261
  for (const c of semilla) a = Math.imul(a ^ c.charCodeAt(0), 16777619)
  return () => {
    a = (a + 0x6d2b79f5) | 0
    let t = Math.imul(a ^ (a >>> 15), 1 | a)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

function inventar({ id, tamano }, mes) {
  const r = azar(`${id}-${mes}`)
  const [anio, numero] = mes.split('-').map(Number)
  const equipos = [5, 12, 21, 34, 48, 60].map((n) => `10.${id % 200}.0.${n}`)
  const ataques = [3 + Math.floor(r() * 10), 16 + Math.floor(r() * 10)] // dos días que destacan
  const lista = []
  const anotar = (dia, clase, ip_origen, firma, cuantos) => cuantos >= 1 && lista.push({ dia, clase, ip_origen, firma, n: Math.floor(cuantos) })
  for (let dia = 1; dia <= dias(mes); dia++) {
    const descanso = [0, 6].includes(new Date(anio, numero - 1, dia).getDay()) ? 0.35 : 1
    equipos.forEach((ip, i) => {
      for (const [clase, peso] of CLASES) anotar(dia, clase, ip, null, (tamano * descanso * peso * (0.7 + r() * 0.6)) / (i + 1))
      for (const [firma, peso] of DE_DENTRO) anotar(dia, 'alert', ip, firma, (descanso * peso * r() * 9) / (i + 1))
    })
    FUERA.forEach((ip, i) => {
      const fuerza = ataques[i % 2] === dia ? 9 : 1
      for (const [firma, peso] of DE_FUERA) anotar(dia, 'alert', ip, firma, (fuerza * peso * r() * 14) / (i + 1))
    })
  }
  return lista
}

const hechos = new Map()
export function eventosDe(institucion, mes) {
  const clave = `${institucion.id}-${mes}`
  if (!hechos.has(clave)) hechos.set(clave, inventar(institucion, mes))
  return hechos.get(clave)
}
export const contar = (eventos) => eventos.reduce((suma, e) => suma + e.n, 0)

const ALERTAS = { clase: 'alert' }
// Los mismos paneles que tipos/suricata/dashboard.yaml. total: posición de la cifra que mide lo mismo
export const PANELES = [
  { tipo: 'total', titulo: 'Eventos', total: 0 },
  { tipo: 'total', titulo: 'Alertas', total: 1, filtro: ALERTAS },
  { tipo: 'por_dia', titulo: 'Eventos por día', total: 0, ayuda: 'Todo lo que registró la red, sea normal o sospechoso.' },
  { tipo: 'por_dia', titulo: 'Alertas por día', total: 1, filtro: ALERTAS, ayuda: 'Actividad sospechosa. Fíjate en los días que destacan.' },
  { tipo: 'top', titulo: 'Direcciones con más alertas', total: 1, filtro: ALERTAS, campo: 'ip_origen', ayuda: 'Empieza a revisar por la primera.' },
  { tipo: 'top', titulo: 'Alertas más repetidas', total: 1, filtro: ALERTAS, campo: 'firma', ayuda: 'Qué se detectó y cuántas veces.' },
  { tipo: 'top', titulo: 'Direcciones con más eventos', total: 0, campo: 'ip_origen', ayuda: 'Mucha actividad no es mala por sí sola.' },
  { tipo: 'top', titulo: 'Eventos más comunes', total: 0, campo: 'clase', ayuda: 'Qué clase de actividad registró la red.',
    nombres: { alert: 'Alertas de seguridad', dns: 'Consultas de nombres (DNS)', flow: 'Conexiones', http: 'Páginas web sin cifrar (HTTP)', ssh: 'Accesos remotos (SSH)', tls: 'Conexiones cifradas (TLS)' } },
]

const sumar = (eventos, campo) => {
  const suma = new Map()
  for (const e of eventos) if (e[campo] !== null) suma.set(e[campo], (suma.get(e[campo]) ?? 0) + e.n)
  return suma
}

/** anteriores: los del mes previo, o null si no se puede comparar. Las reglas son las de aplicacion/tableros.py. */
export function calcularPaneles({ eventos, anteriores, filtros, desde, hasta, mesAnterior, diasAnteriores }) {
  return PANELES.map(({ filtro = {}, campo = null, ...p }) => {
    // Una lista no se filtra por su propio campo; el resto de los filtros se suma a lo que exige el panel
    const exige = [...Object.entries(filtros).filter(([c]) => c !== campo), ...Object.entries(filtro)]
    const suyos = (lista) => lista.filter((e) => exige.every(([c, v]) => e[c] === v))
    const ahora = suyos(eventos)
    const antes = anteriores && suyos(anteriores)
    const panel = { color: p.total ? 'alerta' : 'marca', ayuda: '', nombres: {}, campo, valor: null, filas: null, anterior: null, filas_anteriores: null, ...p, mes_anterior: antes ? mesAnterior : null }
    if (p.tipo === 'total') return { ...panel, valor: contar(ahora), anterior: antes && contar(antes) }
    const clave = campo ?? 'dia'
    const suma = sumar(ahora, clave)
    const previa = antes && sumar(antes, clave)
    const filas = campo
      ? [...suma].sort(([a, x], [b, y]) => y - x || (a < b ? -1 : 1)).slice(0, 5)
      : Array.from({ length: hasta - desde + 1 }, (_, i) => [desde + i, suma.get(desde + i) ?? 0])
    return { ...panel, filas, filas_anteriores: previa && filas.map(([v]) => (campo || v <= diasAnteriores ? previa.get(v) ?? 0 : null)) }
  })
}
