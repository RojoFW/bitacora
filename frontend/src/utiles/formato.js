const MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto',
  'septiembre', 'octubre', 'noviembre', 'diciembre']

export const miles = (n) => String(n).replace(/\B(?=(\d{3})+$)/g, '\u202f')
export const mes = (m) => MESES[+m.slice(5) - 1]
export const mesAnio = (m) => `${mayuscula(mes(m))} ${m.slice(0, 4)}`
export const mayuscula = (t) => t[0].toUpperCase() + t.slice(1)
export const dias = (m) => new Date(+m.slice(0, 4), +m.slice(5), 0).getDate()
export const mover = (m, n) => {
  const t = +m.slice(0, 4) * 12 + +m.slice(5) - 1 + n
  return `${Math.floor(t / 12)}-${String((t % 12) + 1).padStart(2, '0')}`
}
const numeroDia = (f) => Date.UTC(+f.slice(0, 4), +f.slice(5, 7) - 1, +f.slice(8, 10)) / 864e5
export const fechaDia = (f) => `${+f.slice(8, 10)} de ${mes(f.slice(0, 7))}`
export function dia(f, hoy) {
  const n = numeroDia(hoy) - numeroDia(f)
  return n === 0 ? 'Hoy' : n === 1 ? 'Ayer' : fechaDia(f)
}
/** [{ dia, avisos }] conservando el orden. */
export function agruparPorDia(avisos, hoy) {
  const grupos = []
  for (const a of avisos) {
    const cual = dia(a.creado, hoy)
    if (grupos.at(-1)?.dia !== cual) grupos.push({ dia: cual, avisos: [] })
    grupos.at(-1).avisos.push(a)
  }
  return grupos
}
/** Los logs de un mes vencen el día fijado del mes siguiente. */
export const vence = (m, plazo) => `${mover(m, 1)}-${String(plazo).padStart(2, '0')}`
export function cuanto(fecha, hoy) {
  const n = numeroDia(hoy) - numeroDia(fecha)
  const d = (x) => `${x} ${x === 1 ? 'día' : 'días'}`
  return n > 0 ? `Venció hace ${d(n)}` : n === 0 ? 'Vence hoy' : `Vence en ${d(-n)}`
}
/** «▲ 120», «▼ 3» o «=» */
export const flecha = (valor, anterior) => (valor === anterior ? '=' : `${valor > anterior ? '▲' : '▼'} ${miles(Math.abs(valor - anterior))}`)
/** Frente al mes anterior: { titulo: «20 % más que en octubre», detalle: «Octubre: 5 000» } */
export function comparado(valor, anterior, mesAnterior, completo = true) {
  const detalle = `${mayuscula(mesAnterior)}${completo ? '' : ', mismos días'}: ${miles(anterior)}`
  if (valor === anterior) return { titulo: `Igual que en ${mesAnterior}`, detalle }
  const cuanto = anterior ? `${Math.abs((valor / anterior - 1) * 100).toFixed(1).replace('.0', '').replace('.', ',')} %` : miles(valor)
  return { titulo: `${cuanto} ${valor > anterior ? 'más' : 'menos'} que en ${mesAnterior}`, detalle }
}
/** Valor redondo para el eje de un gráfico. */
export function tope(n) {
  if (n <= 0) return 1
  const p = 10 ** Math.floor(Math.log10(n))
  return [1, 2, 4, 5, 10].map((x) => x * p).find((x) => x >= n)
}
