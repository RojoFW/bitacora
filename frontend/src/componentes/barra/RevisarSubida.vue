<script setup>
// Lo que se encontró en el archivo, antes de que cuente. Solo aparece si hay algo que decidir.
import { computed, onMounted, ref } from 'vue'
import { buscarInstitucion } from '../../estado/portal'
import { cancelar, confirmar, subida } from '../../estado/subida'
import { mesAnio, miles } from '../../utiles/formato'
import { advertencias } from '../../utiles/revision'

const s = computed(() => subida.porConfirmar)
const ajeno = computed(() => s.value.revision.equipos.length > 0) // entonces no se recomienda ninguna opción
const caja = ref(null)
onMounted(() => caja.value.showModal())
</script>

<template>
  <!-- Con Escape no se cierra: perder un archivo ya leído debe ser una decisión -->
  <dialog ref="caja" class="confirmar" aria-labelledby="titulo-revision" @cancel.prevent>
    <p>{{ buscarInstitucion(s.institucion)?.nombre }}</p>
    <h2 id="titulo-revision">{{ mesAnio(s.mes) }}</h2>
    <p>El archivo trae {{ miles(s.eventos) }} {{ s.eventos === 1 ? 'evento' : 'eventos' }} de este mes.</p>
    <ul v-if="advertencias(s).length" class="nota">
      <li v-for="a in advertencias(s)" :key="a">{{ a }}</li>
    </ul>
    <template v-if="s.actuales === null">
      <button type="button" :class="{ principal: !ajeno }" @click="confirmar('guardar')">Guardar</button>
    </template>
    <template v-else>
      <p>Ya había {{ miles(s.actuales) }} {{ s.actuales === 1 ? 'evento' : 'eventos' }}. Al agregar, los que estén en los dos archivos se cuentan una sola vez.</p>
      <button type="button" :class="{ principal: !ajeno }" @click="confirmar('agregar')">Agregar a lo que hay</button>
      <button type="button" @click="confirmar('reemplazar')">Reemplazar lo que hay</button>
    </template>
    <button type="button" @click="cancelar">Cancelar</button>
  </dialog>
</template>
