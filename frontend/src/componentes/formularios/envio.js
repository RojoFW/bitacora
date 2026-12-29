import { reactive } from 'vue'

/** Estado común de los formularios: qué falló y si se está enviando. */
export function usarEnvio(tarea) {
  const envio = reactive({ error: '', enCurso: false, enviar })
  async function enviar(...datos) {
    Object.assign(envio, { error: '', enCurso: true })
    try {
      await tarea(...datos)
    } catch (e) {
      envio.error = e.message
    } finally {
      envio.enCurso = false
    }
  }
  return envio
}
