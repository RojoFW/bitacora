// La contraseña temporal recién creada: { titulo, usuario, clave, telegram }. Solo se ve una vez.
import { ref } from 'vue'
import { cerrarPanel } from './interfaz'
import { cuandoCierre } from './sesion'

const PAUSA = 900 // primero se retira el panel y después aparece: así se nota que ha terminado
export const credenciales = ref(null)
let espera

export function entregar(datos) {
  cerrarPanel()
  clearTimeout(espera)
  espera = setTimeout(() => (credenciales.value = datos), PAUSA)
}
export const entregadas = () => (credenciales.value = null)
cuandoCierre(() => {
  clearTimeout(espera)
  entregadas()
})
