import { computed, reactive } from 'vue'
import { ErrorApi, pedir } from '../servicios/api'
import { avisar, cerrarPanel } from './interfaz'

export const sesion = reactive({ cargando: true, perfil: null })
export const admin = computed(() => sesion.perfil?.admin ?? false)

// Los demás módulos se suscriben: la sesión no necesita conocerlos
const alAbrirse = []
const alCerrarse = []
export const cuandoAbra = (f) => alAbrirse.push(f)
export const cuandoCierre = (f) => alCerrarse.push(f)

// Una respuesta que llega tras cambiar de usuario no debe mostrarse al siguiente
let turno = 0
export function mismaSesion() {
  const mio = turno
  return () => mio === turno
}

function cerrar() {
  turno++
  sesion.perfil = null
  cerrarPanel()
  alCerrarse.forEach((f) => f())
}

async function abrir(perfil) {
  sesion.perfil = perfil
  if (!perfil.cambiar_clave) for (const f of alAbrirse) await f()
}

const caducada = (e) => e instanceof ErrorApi && e.estado === 401

/** Trata el error de una operación: sin sesión se vuelve al acceso; si no, se explica. */
export function fallo(e) {
  if (caducada(e)) cerrar()
  else avisar(e.message)
}

export async function iniciar() {
  try {
    await abrir(await pedir('/sesion'))
  } catch (e) {
    if (!caducada(e)) avisar(e.message)
  } finally {
    sesion.cargando = false
  }
}

export async function entrar(usuario, clave) {
  await abrir(await pedir('/sesion', { metodo: 'POST', datos: { usuario, clave } }))
}

export async function salir() {
  try {
    await pedir('/sesion', { metodo: 'DELETE' })
    cerrar()
  } catch (e) {
    // Si el servidor no la cerró sigue abierta: mostrar el acceso haría creer lo contrario
    if (caducada(e)) cerrar()
    else avisar(`No se pudo cerrar la sesión. ${e.message}`)
  }
}

export async function cambiarClave({ actual, nueva, repetida }) {
  if (nueva !== repetida) throw new Error('Las contraseñas nuevas no coinciden.')
  await pedir('/clave', { metodo: 'PUT', datos: { actual, nueva } })
  const estrena = sesion.perfil.cambiar_clave
  sesion.perfil.cambiar_clave = false
  if (estrena) await abrir(sesion.perfil)
}
