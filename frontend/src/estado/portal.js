// Lo que el servidor informa al entrar: instituciones, entregas, plazo y avisos.
import { computed, reactive } from 'vue'
import { pedir } from '../servicios/api'
import { cuanto, mover, vence } from '../utiles/formato'
import { cuandoCierre, fallo, mismaSesion, sesion } from './sesion'

export const portal = reactive({ datos: null })
cuandoCierre(() => (portal.datos = null))

export const instituciones = computed(() => portal.datos?.instituciones ?? [])
export const tipos = computed(() => portal.datos?.tipos ?? [])
export const mesExigido = computed(() => (portal.datos ? mover(portal.datos.hoy.slice(0, 7), -1) : null))

export const buscarInstitucion = (id) => instituciones.value.find((i) => i.id === id) ?? null
export const entrego = (institucion, tipo, mes) => institucion.entregas[tipo].includes(mes)
/** Lo decide el servidor: los meses se entregan en orden y no se deben los anteriores al alta. */
export const debeEntregar = (institucion, tipo, mes) => institucion.debe_desde[tipo] <= mes
/** El mes más antiguo que debe o, si está al día, el último exigido. */
export const leCorresponde = (institucion, tipo) => institucion.corresponde[tipo]
/** entregado, atrasado, pendiente (todavía en plazo), futuro o fuera (no se debe o ya no se guarda). */
export function estadoDelMes(institucion, tipo, mes) {
  if (entrego(institucion, tipo, mes)) return 'entregado'
  if (mes > mesExigido.value) return 'futuro'
  if (!debeEntregar(institucion, tipo, mes)) return 'fuera'
  return vence(mes, portal.datos.plazo) < portal.datos.hoy ? 'atrasado' : 'pendiente'
}
/** El de varias a la vez es el de la que peor va. */
export function estadoConjunto(varias, tipo, mes) {
  const estados = varias.map((i) => estadoDelMes(i, tipo, mes))
  return ['atrasado', 'pendiente', 'entregado', 'futuro'].find((e) => estados.includes(e)) ?? (mes > mesExigido.value ? 'futuro' : 'fuera')
}
export const mesesDe = (anio) => Array.from({ length: 12 }, (_, n) => `${anio}-${String(n + 1).padStart(2, '0')}`)
/** Los años con algún mes de los doce que se guardan; el que empieza, desde que se le exige un mes o ya tiene datos. */
export function aniosGuardados(varias, tipo) {
  const enCurso = mover(mesExigido.value, 1)
  const ultimo = varias.some((i) => entrego(i, tipo, enCurso)) ? enCurso : mesExigido.value
  return [...new Set([mover(mesExigido.value, -11), ultimo].map((m) => m.slice(0, 4)))]
}
export const atrasados = (institucion, tipo) => portal.datos.meses.filter((m) => estadoDelMes(institucion, tipo, m) === 'atrasado').sort()
export const textoPlazo = (mes) => cuanto(vence(mes, portal.datos.plazo), portal.datos.hoy)

export async function cargarPortal() {
  const vigente = mismaSesion()
  const datos = await pedir('/estado')
  if (vigente()) portal.datos = datos
}

export async function refrescar() {
  if (!sesion.perfil || sesion.perfil.cambiar_clave) return
  const vigente = mismaSesion()
  try {
    await cargarPortal()
  } catch (e) {
    if (vigente()) fallo(e)
  }
}

export async function crearInstitucion(datos) {
  const creada = await pedir('/instituciones', { metodo: 'POST', datos })
  await refrescar()
  return creada
}

export async function guardarPlazo(dia) {
  await pedir('/plazo', { metodo: 'PUT', datos: { dia } })
  await refrescar()
}
