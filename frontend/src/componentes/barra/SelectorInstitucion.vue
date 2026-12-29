<script setup>
import { nextTick, ref, watch } from 'vue'
import { abrirPanel } from '../../estado/interfaz'
import { atrasados, instituciones } from '../../estado/portal'
import { elegirInstitucion, institucion, seleccion } from '../../estado/seleccion'
import { admin } from '../../estado/sesion'
import { subida, subir } from '../../estado/subida'
import { mes } from '../../utiles/formato'
import Menu from '../comunes/Menu.vue'

const menu = ref(null)
watch(() => subida.eligiendo, (si) => si && nextTick(() => menu.value.abrir()))

function elegir(id) {
  const continuarSubida = subida.eligiendo
  subida.eligiendo = false
  elegirInstitucion(id)
  menu.value.cerrar()
  if (continuarSubida) subir()
}
function falta(i) {
  const meses = atrasados(i, seleccion.tipo)
  return meses.length > 2 ? `Faltan ${meses.length} meses` : meses.length ? `Falta ${meses.map(mes).join(' y ')}` : ''
}
function crear() {
  menu.value.cerrar()
  abrirPanel('institucion')
}
</script>

<template>
  <Menu id="m-institucion" ref="menu" class="b-institucion" :fijo="!admin" @cierra="subida.eligiendo = false">
    <template #boton><Transition name="texto" mode="out-in"><span :key="seleccion.institucion"><template v-if="institucion">{{ institucion.nombre }}</template><template v-else>Todas<i> las instituciones</i></template></span></Transition></template>
    <p v-if="subida.eligiendo">¿De qué institución son los logs?</p>
    <button v-else type="button" :aria-current="seleccion.institucion === null" @click="elegir(null)">Todas</button>
    <button v-for="i in instituciones" :key="i.id" type="button" :aria-current="i.id === seleccion.institucion" @click="elegir(i.id)">{{ i.nombre }}<small v-if="falta(i)">{{ falta(i) }}</small></button>
    <button type="button" class="nueva" @click="crear">+ Nueva institución</button>
  </Menu>
</template>
