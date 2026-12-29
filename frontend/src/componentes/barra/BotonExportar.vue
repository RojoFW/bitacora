<script setup>
import { computed } from 'vue'
import { exportar, informe } from '../../estado/informe'
import { nombreInstitucion, textoPeriodo } from '../../estado/seleccion'
import Icono from '../comunes/Icono.vue'

const FASES = { generando: { icono: 'gira', texto: 'Generando' }, listo: { icono: 'listo', texto: 'Listo' } }
const fase = computed(() => FASES[informe.fase])
const ayuda = computed(() => fase.value?.texto ?? `Exportar PDF de ${nombreInstitucion.value}, ${textoPeriodo.value.toLowerCase()}`)
</script>

<template>
  <button type="button" :disabled="!!fase" :title="fase?.texto ?? 'Exportar'" :aria-label="ayuda" @click="exportar">
    <Transition name="texto" mode="out-in"><Icono :key="informe.fase" :nombre="fase?.icono ?? 'bajar'" /></Transition>
  </button>
</template>
