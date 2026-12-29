// Node exige la extensión en los import; Vite no. Aquí se completa para las pruebas.
import { register } from 'node:module'

register('data:text/javascript,' + encodeURIComponent(`
export const resolve = (nombre, contexto, sigue) =>
  sigue(/^[.]{1,2}[/]/.test(nombre) && !/[.]\\w+$/.test(nombre) ? nombre + '.js' : nombre, contexto)
`))
