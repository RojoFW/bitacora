// Explica con palabras lo que el servidor encontró en un archivo.
import { mes, miles } from './formato'

/** [1, 2, 3, 8] → «1 al 3 y 8» */
export function rangos(dias) {
  const grupos = []
  for (const d of dias) {
    if (grupos.at(-1)?.at(-1) === d - 1) grupos.at(-1).push(d)
    else grupos.push([d])
  }
  const textos = grupos.flatMap((g) => (g.length > 2 ? `${g[0]} al ${g.at(-1)}` : g.map(String)))
  return textos.length > 1 ? `${textos.slice(0, -1).join(', ')} y ${textos.at(-1)}` : textos.join('')
}

const seguidos = (d) => d.at(-1) - d[0] === d.length - 1

function diasQueFaltan({ con_datos: con, sin_datos: sin }, elMes) {
  if (con.length === 1) return `Solo tiene datos del ${con[0]} de ${elMes}.`
  if (seguidos(con)) return `Solo tiene datos del ${con[0]} al ${con.at(-1)} de ${elMes}.`
  return sin.length === 1 ? `Falta el día ${sin[0]}.` : `Faltan los días ${rangos(sin)}.`
}

export function advertencias({ mes: m, revision: r }) {
  const lista = []
  if (r.sin_datos.length) lista.push(diasQueFaltan(r, mes(m)))
  if (r.fuera) lista.push(`${miles(r.fuera)} ${r.fuera === 1 ? 'evento es de otro mes y no se guardará' : 'eventos son de otros meses y no se guardarán'}.`)
  if (r.equipos.length) lista.push(`Puede ser de otra institución: viene de ${r.equipos.join(', ')} y hasta ahora los logs venían de ${r.habituales.join(', ')}.`)
  return lista
}
