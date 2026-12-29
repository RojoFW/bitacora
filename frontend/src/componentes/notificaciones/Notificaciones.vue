<script setup>
import { computed } from 'vue'
import { actividad, delPortal, marcarLeido, sinLeer, vencidos } from '../../estado/avisos'
import { cerrarPanel } from '../../estado/interfaz'
import { portal, textoPlazo, tipos } from '../../estado/portal'
import { irA } from '../../estado/seleccion'
import { admin } from '../../estado/sesion'
import { subir } from '../../estado/subida'
import { agruparPorDia, mes } from '../../utiles/formato'
import Icono from '../comunes/Icono.vue'
import EstadoDelMes from './EstadoDelMes.vue'
import { CLASES } from './clases'

const dias = computed(() => agruparPorDia(actividad.value, portal.datos.hoy))
const tipoDe = (a) => (tipos.value.length > 1 ? ` (${tipos.value.find((t) => t.id === a.tipo)?.nombre})` : '')

function abrir(a) {
  marcarLeido(a.id)
  if (!CLASES[a.clase].verDatos) return subir(a)
  cerrarPanel()
  irA(a)
}
</script>

<template>
  <EstadoDelMes />

  <template v-if="admin && vencidos.length + delPortal.length">
    <div class="seccion"><h3>Pendientes</h3></div>
    <div v-for="a in delPortal" :key="a.id" class="pendiente">
      <span class="sello"><Icono :nombre="CLASES[a.clase].icono" /></span>
      <span><b>{{ CLASES[a.clase].titulo(a) }}</b><small>{{ CLASES[a.clase].detalle(a) }}</small></span>
    </div>
    <div v-for="a in vencidos" :key="a.id" class="pendiente">
      <span class="sello"><Icono nombre="reloj" /></span>
      <span><b>{{ a.nombre }}</b><small>{{ mes(a.mes) }}{{ tipoDe(a) }}. {{ textoPlazo(a.mes) }}</small></span>
      <button type="button" @click="subir(a)">Subir logs</button>
    </div>
  </template>

  <div class="seccion">
    <h3>Actividad</h3>
    <button v-if="sinLeer" type="button" class="enlace" @click="marcarLeido()">Marcar todo como leído</button>
  </div>
  <p v-if="!dias.length" class="tenue nada">No hay avisos nuevos.</p>
  <TransitionGroup name="leido" type="animation">
    <template v-for="grupo in dias" :key="grupo.dia">
      <div class="dia">{{ grupo.dia }}</div>
      <button v-for="(a, n) in grupo.avisos" :key="a.id" type="button" class="actividad" :class="a.clase" :style="{ '--n': n }" @click="abrir(a)">
        <i><Icono :nombre="CLASES[a.clase].icono" /></i>
        <span><b>{{ CLASES[a.clase].titulo(a, admin) }}{{ tipoDe(a) }}</b><small>{{ CLASES[a.clase].detalle(a) }}</small><em>{{ CLASES[a.clase].accion }}</em></span>
        <time :datetime="a.creado">{{ a.creado.slice(11, 16) }}</time>
      </button>
    </template>
  </TransitionGroup>
</template>
