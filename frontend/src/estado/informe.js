import { reactive } from 'vue'
import { consulta, pedir } from '../servicios/api'
import { descargar } from '../servicios/descarga'
import { espera } from '../utiles/espera'
import { comoConsulta } from './seleccion'
import { cuandoCierre, fallo, mismaSesion } from './sesion'

export const informe = reactive({ fase: null }) // generando, listo
cuandoCierre(() => (informe.fase = null))

/** PDF de la institución y los días elegidos, con todos los dashboards. Los filtros de las listas no se aplican. */
export async function exportar() {
  if (informe.fase) return
  const vigente = mismaSesion()
  informe.fase = 'generando'
  try {
    const respuesta = await pedir(`/informe?${consulta(comoConsulta())}`, { crudo: true })
    if (!vigente()) return
    await descargar(respuesta)
    informe.fase = 'listo'
    await espera(1800)
  } catch (e) {
    if (vigente()) fallo(e)
  } finally {
    if (vigente()) informe.fase = null
  }
}
