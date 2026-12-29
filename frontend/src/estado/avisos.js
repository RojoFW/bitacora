import { computed } from 'vue'
import { pedir } from '../servicios/api'
import { portal, refrescar } from './portal'
import { fallo } from './sesion'

export const avisos = computed(() => portal.datos?.avisos ?? [])
export const sinLeer = computed(() => avisos.value.filter((a) => !a.leido).length)
export const vencidos = computed(() => avisos.value.filter((a) => a.clase === 'vencido'))
/** Del propio portal, no de una entrega: solo le llegan al administrador y siguen hasta que se resuelven. */
export const delPortal = computed(() => avisos.value.filter((a) => a.clase === 'copia_fallida'))
export const actividad = computed(() => avisos.value.filter((a) => !vencidos.value.includes(a) && !delPortal.value.includes(a)))

/** Sin argumento marca todos. */
export async function marcarLeido(aviso = null) {
  try {
    await pedir('/avisos/leidos', { metodo: 'POST', datos: { aviso } })
    await refrescar()
  } catch (e) {
    fallo(e)
  }
}
