// Subir logs y seguir el proceso hasta el final. El mes no se elige: lo dicen las fechas del archivo.
import { computed, reactive } from 'vue'
import { consulta, enviarArchivo, ErrorApi, pedir } from '../servicios/api'
import { espera } from '../utiles/espera'
import { mesAnio } from '../utiles/formato'
import { avisar, cerrarPanel } from './interfaz'
import { buscarInstitucion, leCorresponde, portal, refrescar } from './portal'
import { institucion, irA, seleccion } from './seleccion'
import { cuandoCierre, fallo, mismaSesion } from './sesion'
import { cargarTablero } from './tablero'

const REPOSO = { fase: null, avance: 0, eligiendo: false, porConfirmar: null }
export const subida = reactive({
  ...REPOSO, // fase: enviando, comprobando, procesando, listo, error
  // eligiendo: se pulsó Subir viendo todas las instituciones
  // porConfirmar: la subida ya leída, que espera una decisión
})
cuandoCierre(() => Object.assign(subida, REPOSO))

const AVANCE = { comprobando: 70, procesando: 88, listo: 100, error: 0 } // el envío ocupa del 2 al 60
const PAUSA = 1500
const MAX_FALLOS = 20

let destino = null
let abrirSelector = () => {}
export const usarSelector = (abrir) => (abrirSelector = abrir)

/** El mes que toca entregar en la institución elegida. */
export const siguiente = computed(() => institucion.value && leCorresponde(institucion.value, seleccion.tipo))

/** Sin argumentos, la institución y el tipo son los de la barra. */
export function subir({ institucion: id, tipo } = seleccion) {
  if (subida.fase) return avisar('Espera a que termine la subida en curso.')
  cerrarPanel()
  subida.eligiendo = id === null
  if (subida.eligiendo) return
  destino = { institucion: id, tipo }
  abrirSelector()
}

/** Arrastrado sobre la página: va a la institución y el tipo que se están viendo. */
export function soltar(archivo) {
  if (subida.fase || subida.porConfirmar) return avisar('Espera a que termine la subida en curso.')
  if (seleccion.institucion === null) return avisar('Elige primero la institución a la que pertenecen los logs.')
  destino = { institucion: seleccion.institucion, tipo: seleccion.tipo }
  return recibirArchivo(archivo)
}

const fase = (nombre, avance = AVANCE[nombre]) => Object.assign(subida, { fase: nombre, avance })
const reposar = () => fase(null, 0)
const impedirCierre = (e) => e.preventDefault()

export async function recibirArchivo(archivo) {
  if (!archivo || !destino) return
  const vigente = mismaSesion()
  fase('enviando', 2)
  addEventListener('beforeunload', impedirCierre)
  let id
  try {
    ({ id } = await enviarArchivo(`/subidas?${consulta(destino)}`, archivo, (x) => {
      if (vigente()) subida.avance = 2 + x * 58
    }))
  } catch (e) {
    if (vigente()) terminar(e)
    return
  } finally {
    removeEventListener('beforeunload', impedirCierre)
  }
  if (vigente()) await seguir(id)
}

/** Al entrar, retoma la subida que quedó en curso o por confirmar. */
export function retomar() {
  const [id] = portal.datos.en_curso
  if (id && !subida.fase && !subida.porConfirmar) seguir(id)
}

/** Consulta el proceso hasta que acaba o necesita una decisión. */
async function seguir(id) {
  const vigente = mismaSesion()
  for (let fallos = 0; ;) {
    let s
    try {
      s = await pedir(`/subidas/${id}`)
      fallos = 0
    } catch (e) {
      if (!vigente()) return
      if (e.estado === 401 || ++fallos > MAX_FALLOS) return terminar(e)
    }
    if (!vigente()) return
    if (s?.estado === 'por_confirmar') {
      reposar()
      subida.porConfirmar = s
      return
    }
    if (s?.estado === 'listo' || s?.estado === 'error') return resolver(s)
    if (s?.estado === 'cancelada') return reposar()
    if (s) fase(s.estado)
    await espera(PAUSA)
  }
}

/** accion: guardar, reemplazar o agregar */
export async function confirmar(accion) {
  const vigente = mismaSesion()
  const { id } = subida.porConfirmar
  subida.porConfirmar = null
  fase('procesando')
  try {
    await pedir(`/subidas/${id}/confirmar`, { metodo: 'POST', datos: { accion } })
  } catch (e) {
    if (vigente()) fallo(e) // si sigue por confirmar, se vuelve a preguntar
  }
  if (vigente()) await seguir(id)
}

export async function cancelar() {
  const vigente = mismaSesion()
  try {
    await pedir(`/subidas/${subida.porConfirmar.id}`, { metodo: 'DELETE' })
  } catch (e) {
    if (!vigente()) return
    fallo(e)
    if (![404, 409].includes(e.estado)) return // sin respuesta del servidor sigue pendiente
  }
  if (vigente()) subida.porConfirmar = null
}

async function resolver(s) {
  const vigente = mismaSesion()
  await refrescar()
  if (!vigente()) return
  if (s.estado === 'error') return terminar(new ErrorApi(400, s.detalle))
  terminar()
  avisar(`${mesAnio(s.mes)} de ${buscarInstitucion(s.institucion)?.nombre ?? 'la institución'} está listo.`)
  if (!irA(s)) await cargarTablero() // al cambiar de mes se carga solo
}

function terminar(error) {
  const vigente = mismaSesion()
  fase(error ? 'error' : 'listo')
  if (error) fallo(error)
  setTimeout(() => vigente() && reposar(), 2600)
}
