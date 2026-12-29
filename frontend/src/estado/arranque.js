// Orden en que se prepara la aplicación al abrir la sesión.
import { cargarPortal, portal, tipos } from './portal'
import { seleccionInicial } from './seleccion'
import { cuandoAbra, sesion } from './sesion'
import { retomar } from './subida'

cuandoAbra(async () => {
  await cargarPortal()
  if (!portal.datos) return
  seleccionInicial(sesion.perfil, tipos.value[0].id)
  retomar()
})
