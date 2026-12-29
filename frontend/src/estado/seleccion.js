// Lo que se está viendo: institución, tipo de log, período y filtros. Todo lo demás se deduce de aquí.
import { computed, reactive } from 'vue'
import { dias, mes, mesAnio } from '../utiles/formato'
import { buscarInstitucion, estadoDelMes, mesExigido } from './portal'
import { cuandoCierre } from './sesion'

const VACIA = { institucion: null, tipo: null, mes: null, desde: 1, hasta: 31 } // institucion null: todas
export const seleccion = reactive({ ...VACIA, filtros: {} }) // filtros: lo elegido en las listas, por campo
cuandoCierre(() => Object.assign(seleccion, VACIA, { filtros: {} }))

export const institucion = computed(() => buscarInstitucion(seleccion.institucion))
export const mesCompleto = computed(() => seleccion.desde === 1 && seleccion.hasta === dias(seleccion.mes))
export const nombreInstitucion = computed(() => institucion.value?.nombre ?? 'todas las instituciones')
export const textoPeriodo = computed(() => (mesCompleto.value
  ? mesAnio(seleccion.mes) : `${seleccion.desde} al ${seleccion.hasta} de ${mes(seleccion.mes)}`))

export function elegirMes(m) {
  Object.assign(seleccion, { mes: m, desde: 1, hasta: dias(m), filtros: {} })
}

/** Si la institución nueva no tiene nada que ver en ese mes, se pasa al último exigido. */
export function elegirInstitucion(id) {
  if (id === seleccion.institucion) return
  const nueva = buscarInstitucion(id)
  const visible = !nueva || !['futuro', 'fuera'].includes(estadoDelMes(nueva, seleccion.tipo, seleccion.mes))
  seleccion.institucion = id
  elegirMes(visible ? seleccion.mes : mesExigido.value)
}

export function elegirTipo(tipo) {
  seleccion.tipo = tipo
  elegirMes(seleccion.mes)
}

export const elegirDias = (a, b) => Object.assign(seleccion, { desde: Math.min(a, b), hasta: Math.max(a, b) })
export const todosLosDias = () => elegirDias(1, dias(seleccion.mes))

/** Al repetir el mismo valor, se quita. */
export function alternarFiltro(campo, valor) {
  const { [campo]: actual, ...otros } = seleccion.filtros
  seleccion.filtros = actual === valor ? otros : { ...otros, [campo]: valor }
}

/** Devuelve si ha cambiado algo; si no, conserva los días. */
export function irA({ institucion: id, tipo, mes: m }) {
  if (seleccion.institucion === id && seleccion.tipo === tipo && seleccion.mes === m) return false
  Object.assign(seleccion, { institucion: id, tipo })
  elegirMes(m)
  return true
}

/** El administrador empieza por el mes que se exige; el cliente, por su último mes con datos. */
export function seleccionInicial(perfil, tipo) {
  const entregados = buscarInstitucion(perfil.institucion)?.entregas[tipo] ?? []
  irA({ institucion: perfil.institucion, tipo, mes: [...entregados].sort().at(-1) ?? mesExigido.value })
}

export const comoConsulta = () => ({
  institucion: seleccion.institucion, mes: seleccion.mes, desde: seleccion.desde, hasta: seleccion.hasta,
})
