<script setup>
// Arriba, de quién son los datos y qué se puede hacer; debajo, los meses del año.
import { abrirPanel } from '../../estado/interfaz'
import { tipos } from '../../estado/portal'
import { admin, salir } from '../../estado/sesion'
import { subida } from '../../estado/subida'
import Icono from '../comunes/Icono.vue'
import BotonExportar from './BotonExportar.vue'
import BotonNotificaciones from './BotonNotificaciones.vue'
import BotonSubir from './BotonSubir.vue'
import Meses from './Meses.vue'
import RevisarSubida from './RevisarSubida.vue'
import SelectorInstitucion from './SelectorInstitucion.vue'
import SelectorTipo from './SelectorTipo.vue'
import SoltarArchivo from './SoltarArchivo.vue'
</script>

<template>
  <header class="barra">
    <div class="fila">
      <div class="contexto" role="group" aria-label="Datos que estás viendo">
        <SelectorInstitucion />
        <SelectorTipo v-if="tipos.length > 1" />
      </div>
      <div class="acciones">
        <!-- Primero lo que se hace con estos datos; tras el hueco, lo de todo el portal, y salir al final -->
        <BotonSubir />
        <BotonExportar />
        <BotonNotificaciones class="aparte" />
        <button v-if="admin" type="button" title="Usuarios" aria-label="Usuarios" @click="abrirPanel('usuarios')"><Icono nombre="grupo" /></button>
        <button v-if="admin" type="button" title="Configuración" aria-label="Configuración" @click="abrirPanel('configuracion')"><Icono nombre="engranaje" /></button>
        <button v-else type="button" title="Contraseña" aria-label="Cambiar contraseña" @click="abrirPanel('clave')"><Icono nombre="candado" /></button>
        <button type="button" title="Salir" aria-label="Cerrar sesión" @click="salir"><Icono nombre="salir" /></button>
      </div>
    </div>
    <Meses />
    <RevisarSubida v-if="subida.porConfirmar" />
    <SoltarArchivo />
  </header>
</template>
