import { reactive } from 'vue'

export const interfaz = reactive({
  panel: null, // notificaciones, institucion, usuarios, configuracion, clave
  mensaje: '',
})

export const abrirPanel = (nombre) => (interfaz.panel = nombre)
export const cerrarPanel = () => (interfaz.panel = null)

let reloj
export function avisar(texto) {
  interfaz.mensaje = ''
  clearTimeout(reloj)
  queueMicrotask(() => (interfaz.mensaje = texto)) // el cambio hace que se vuelva a leer aunque se repita
  reloj = setTimeout(() => (interfaz.mensaje = ''), 6000)
}
