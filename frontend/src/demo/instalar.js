// Se importa antes que nada en main.js: lo que la interfaz pide a /api lo contesta servidor.js, sin salir del navegador.
import { espera } from '../utiles/espera'
import { crearServidor, Rechazo } from './servidor'
import './demo.css'

const responder = crearServidor()
const PAUSA = 140 // como una red rápida: deja ver las transiciones
const deLaApi = (url) => typeof url === 'string' && url.startsWith('/api/')

function contestar(metodo, url, datos) {
  try {
    const cuerpo = responder(metodo, url.slice(4), datos)
    return { estado: cuerpo === undefined ? 204 : 200, cuerpo }
  } catch (e) {
    if (!(e instanceof Rechazo)) throw e
    return { estado: e.estado, cuerpo: { detail: e.message || [] } }
  }
}

const pedirDeVerdad = window.fetch.bind(window)
window.fetch = async (url, opciones = {}) => {
  if (!deLaApi(url)) return pedirDeVerdad(url, opciones)
  await espera(PAUSA)
  const { estado, cuerpo } = contestar(opciones.method ?? 'GET', url, opciones.body ? JSON.parse(opciones.body) : undefined)
  if (cuerpo?.archivo) {
    const pdf = await pedirDeVerdad(cuerpo.archivo)
    return new Response(await pdf.blob(), { status: pdf.status, headers: { 'Content-Disposition': 'attachment; filename="informe-de-ejemplo.pdf"' } })
  }
  return new Response(estado === 204 ? null : JSON.stringify(cuerpo), { status: estado })
}

/** Solo lo que usa enviarArchivo. El archivo no se lee ni se envía: se imita el avance. */
window.XMLHttpRequest = class {
  upload = {}
  open(metodo, url) { Object.assign(this, { metodo, url }) }
  setRequestHeader() {}
  async send() {
    for (let parte = 1; parte <= 8; parte++) {
      await espera(PAUSA)
      this.upload.onprogress?.({ lengthComputable: true, loaded: parte, total: 8 })
    }
    const { estado, cuerpo } = contestar(this.metodo, this.url)
    Object.assign(this, { status: estado, responseText: JSON.stringify(cuerpo) })
    this.onload()
  }
}

const nota = document.createElement('p')
nota.className = 'nota-demo'
nota.innerHTML = '<b>Demo</b> con datos inventados. <span>Los archivos no se leen ni se envían. </span><a href="https://github.com/RojoFW/bitacora" target="_blank" rel="noopener">Ver el código</a>'
document.body.append(nota)
