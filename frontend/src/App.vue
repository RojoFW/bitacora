<script setup>
import { computed, onBeforeUnmount, onMounted } from 'vue'
import Acceso from './componentes/Acceso.vue'
import Barra from './componentes/barra/Barra.vue'
import Dialogo from './componentes/comunes/Dialogo.vue'
import Modal from './componentes/comunes/Modal.vue'
import MarcaDeAgua from './componentes/comunes/MarcaDeAgua.vue'
import Mensaje from './componentes/comunes/Mensaje.vue'
import Configuracion from './componentes/formularios/Configuracion.vue'
import CredencialesNuevas from './componentes/formularios/CredencialesNuevas.vue'
import FormClave from './componentes/formularios/FormClave.vue'
import FormInstitucion from './componentes/formularios/FormInstitucion.vue'
import Usuarios from './componentes/formularios/Usuarios.vue'
import Notificaciones from './componentes/notificaciones/Notificaciones.vue'
import Tablero from './componentes/tablero/Tablero.vue'
import { credenciales } from './estado/credenciales'
import { cerrarPanel, interfaz } from './estado/interfaz'
import { portal, refrescar } from './estado/portal'
import { seleccion } from './estado/seleccion'
import { iniciar, sesion } from './estado/sesion'

const PANELES = {
  notificaciones: { titulo: 'Notificaciones', contenido: Notificaciones },
  institucion: { titulo: 'Nueva institución', contenido: FormInstitucion },
  usuarios: { titulo: 'Usuarios', contenido: Usuarios },
  configuracion: { titulo: 'Configuración', contenido: Configuracion },
}
const CADA_MINUTO = 60000
const dentro = computed(() => sesion.perfil && portal.datos && seleccion.mes)
const panel = computed(() => PANELES[interfaz.panel])

// Al retirarse el panel, el foco vuelve a donde estaba
let origen
const recordar = () => (origen = document.activeElement)
const devolver = () => origen?.isConnected && origen.focus()

const alVolver = () => document.hidden || refrescar()
let reloj
onMounted(() => {
  iniciar()
  reloj = setInterval(alVolver, CADA_MINUTO)
  document.addEventListener('visibilitychange', alVolver)
})
onBeforeUnmount(() => {
  clearInterval(reloj)
  document.removeEventListener('visibilitychange', alVolver)
})
</script>

<template>
  <template v-if="!sesion.cargando">
    <template v-if="dentro">
      <Barra />
      <Tablero />
      <MarcaDeAgua />
      <Transition name="panel" @before-enter="recordar" @after-leave="devolver">
        <Dialogo v-if="panel" :key="interfaz.panel" :class="interfaz.panel" :titulo="panel.titulo" @cerrar="cerrarPanel">
          <component :is="panel.contenido" @listo="cerrarPanel" />
        </Dialogo>
      </Transition>
      <Transition name="panel" @before-enter="recordar" @after-leave="devolver">
        <Modal v-if="interfaz.panel === 'clave'" titulo="Cambiar contraseña" icono="candado" @cerrar="cerrarPanel"><FormClave @listo="cerrarPanel" @cancelar="cerrarPanel" /></Modal>
      </Transition>
      <Transition name="panel"><CredencialesNuevas v-if="credenciales" /></Transition>
    </template>
    <Acceso v-else />
  </template>
  <Mensaje />
</template>
