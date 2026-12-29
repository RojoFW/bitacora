// Cuenta de Telegram del administrador. Solo se pide al abrir su panel.
import { pedir } from '../servicios/api'

export const miTelegram = () => pedir('/telegram')
export const asociarme = (telegram) => pedir('/telegram', { metodo: 'PUT', datos: { telegram } })
