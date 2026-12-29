export class ErrorApi extends Error {
  constructor(estado, mensaje) {
    super(mensaje)
    this.estado = estado
  }
}

const SIN_RED = 'No hay conexión con el servidor. Vuelve a intentarlo.'

function mensaje(estado, texto) {
  try {
    const d = JSON.parse(texto).detail
    if (typeof d === 'string') return d
  } catch { /* la respuesta no es JSON */ }
  return estado === 422 ? 'Revisa los datos: alguno no es válido.' : `El servidor respondió con un error (${estado}).`
}

export async function pedir(ruta, { metodo = 'GET', datos, crudo = false } = {}) {
  let r
  try {
    r = await fetch(`/api${ruta}`, {
      method: metodo,
      headers: { 'X-Portal': '1', ...(datos ? { 'Content-Type': 'application/json' } : {}) },
      body: datos ? JSON.stringify(datos) : undefined,
    })
  } catch {
    throw new ErrorApi(0, SIN_RED)
  }
  if (!r.ok) throw new ErrorApi(r.status, mensaje(r.status, await r.text()))
  return crudo ? r : r.status === 204 ? null : r.json()
}

export const consulta = (o) =>
  new URLSearchParams(Object.entries(o).flatMap(([k, v]) => [v ?? []].flat().map((x) => [k, x]))).toString()

/** XMLHttpRequest porque fetch no informa del avance del envío. */
export function enviarArchivo(ruta, archivo, avance) {
  return new Promise((ok, mal) => {
    const x = new XMLHttpRequest()
    x.open('POST', `/api${ruta}`)
    x.setRequestHeader('X-Portal', '1')
    x.setRequestHeader('Content-Type', 'application/octet-stream')
    x.upload.onprogress = (e) => e.lengthComputable && avance(e.loaded / e.total)
    x.onload = () => (x.status < 300 ? ok(JSON.parse(x.responseText)) : mal(new ErrorApi(x.status, mensaje(x.status, x.responseText))))
    x.onerror = () => mal(new ErrorApi(0, SIN_RED))
    x.send(archivo)
  })
}
