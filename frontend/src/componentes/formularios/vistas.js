import { nextTick, ref } from 'vue'

/** Una lista y sus detalles dentro del mismo panel. «sentido» elige hacia dónde se mueve la animación. */
export function usarVistas() {
  const vista = ref({ nombre: 'lista' })
  const sentido = ref('avanza')
  function ir(nombre, datos = {}) {
    sentido.value = nombre === 'lista' ? 'vuelve' : 'avanza'
    vista.value = { nombre, ...datos }
  }
  /** El foco pasa a la vista nueva: el botón pulsado ya no existe. */
  const enfocar = (el) => nextTick(() => el.querySelector('[data-foco], .volver, .pie button, button')?.focus())
  return { vista, sentido, ir, enfocar }
}
