// Informes que se envían solos. Solo se piden al abrir su panel.
import { pedir } from '../servicios/api'

export const listarProgramados = () => pedir('/programados')
export const programarInforme = (datos) => pedir('/programados', { metodo: 'POST', datos })
export const cambiarDia = (id, dia) => pedir(`/programados/${id}`, { metodo: 'PUT', datos: { dia } })
export const quitarProgramado = (id) => pedir(`/programados/${id}`, { metodo: 'DELETE' })
export const enviarAhora = (id) => pedir(`/programados/${id}/enviar`, { metodo: 'POST' })
