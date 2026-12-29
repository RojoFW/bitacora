import { reactive, watch } from 'vue'
import { consulta, pedir } from '../servicios/api'
import { portal } from './portal'
import { comoConsulta, seleccion } from './seleccion'
import { cuandoCierre, fallo } from './sesion'

export const tablero = reactive({ datos: null, error: '' })

let turno = 0
cuandoCierre(() => {
  turno++
  Object.assign(tablero, { datos: null, error: '' })
})

export async function cargarTablero() {
  if (!portal.datos || !seleccion.mes) return
  const mio = ++turno // se ignora la respuesta de una selección anterior
  tablero.error = ''
  try {
    const datos = await pedir(`/dashboard/${seleccion.tipo}?${consulta({ ...comoConsulta(), filtro: Object.entries(seleccion.filtros).map((f) => f.join(':')) })}`)
    if (mio === turno) tablero.datos = datos
  } catch (e) {
    if (mio !== turno) return
    tablero.datos = null
    if (e.estado === 401) fallo(e)
    else tablero.error = e.message
  }
}

// Al filtrar se conserva lo que hay mientras llega lo nuevo: así la pantalla cambia sin parpadear
watch(() => ({ ...seleccion }), (ahora, antes) => {
  if (['institucion', 'tipo', 'mes'].some((x) => ahora[x] !== antes[x])) tablero.datos = null
  cargarTablero()
})
