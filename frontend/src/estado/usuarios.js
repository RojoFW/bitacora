// Usuarios de todas las instituciones. Solo los pide el administrador al abrir su panel.
import { pedir } from '../servicios/api'

export const listarUsuarios = () => pedir('/usuarios')
export const crearUsuario = (institucion, usuario, telegram) => pedir(`/instituciones/${institucion}/usuarios`, { metodo: 'POST', datos: { usuario, telegram } })
export const asociarTelegram = (id, telegram) => pedir(`/usuarios/${id}/telegram`, { metodo: 'PUT', datos: { telegram } })
export const restablecerClave = (id) => pedir(`/usuarios/${id}/clave`, { metodo: 'POST' })
export const quitarUsuario = (id) => pedir(`/usuarios/${id}`, { metodo: 'DELETE' })

/** [{ id, nombre, usuarios }] en el orden de las instituciones, solo con las que tienen a alguien que coincida. */
export function agruparUsuarios(usuarios, instituciones, texto = '', institucion = null) {
  const buscado = texto.trim().toLowerCase()
  return instituciones
    .filter((i) => institucion === null || i.id === institucion)
    .map((i) => ({ id: i.id, nombre: i.nombre, usuarios: usuarios.filter((u) => u.institucion === i.id && u.usuario.toLowerCase().includes(buscado)) }))
    .filter((g) => g.usuarios.length)
}
