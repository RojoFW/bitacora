// Cómo se cuenta cada clase de aviso. Una clase nueva se agrega aquí, sin tocar el componente.
import { textoPlazo } from '../../estado/portal'
import { mes, miles } from '../../utiles/formato'

export const CLASES = {
  entregado: {
    icono: 'listo',
    verDatos: true,
    titulo: (a, admin) => (admin ? `${a.nombre} entregó ${mes(a.mes)}` : `Entregaste ${mes(a.mes)}`),
    detalle: (a) => `${miles(a.detalle)} eventos`,
    accion: 'Ver dashboard',
  },
  rechazado: {
    icono: 'mal',
    titulo: (a, admin) => (admin ? `${a.nombre}: archivo rechazado` : 'Archivo rechazado'),
    detalle: (a) => a.detalle,
    accion: 'Subir otro archivo',
  },
  copia_fallida: {
    icono: 'mal',
    titulo: () => 'Falló la copia de seguridad',
    detalle: (a) => a.detalle,
  },
  ultimo_dia: {
    icono: 'reloj',
    titulo: (a) => `Hoy termina el plazo de ${mes(a.mes)}`,
    detalle: () => '',
    accion: 'Subir logs',
  },
  recordatorio: {
    icono: 'reloj',
    titulo: (a) => `Recuerda entregar ${mes(a.mes)}`,
    detalle: (a) => textoPlazo(a.mes),
    accion: 'Subir logs',
  },
}
