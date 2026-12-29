<script setup>
import { computed, onMounted, ref } from 'vue'
import { nombreInstitucion, seleccion } from '../../estado/seleccion'
import { admin } from '../../estado/sesion'
import { recibirArchivo, siguiente, subida, subir, usarSelector } from '../../estado/subida'
import { mes } from '../../utiles/formato'
import Icono from '../comunes/Icono.vue'

const FASES = {
  enviando: { icono: 'gira', texto: 'Enviando' },
  comprobando: { icono: 'gira', texto: 'Comprobando' },
  procesando: { icono: 'gira', texto: 'Procesando' },
  listo: { icono: 'listo', texto: 'Listo' },
  error: { icono: 'mal', texto: 'No se subió' },
}
const fase = computed(() => FASES[subida.fase])
const ayuda = computed(() => fase.value?.texto
  ?? (seleccion.institucion === null ? 'Subir logs: elige la institución' : `Subir ${admin.value ? 'logs' : mes(siguiente.value)} de ${nombreInstitucion.value}`))

const archivo = ref(null)
onMounted(() => usarSelector(() => {
  archivo.value.value = '' // permite volver a elegir el mismo archivo
  archivo.value.click()
}))
</script>

<template>
  <button type="button" class="b-subir" :disabled="!!fase" :title="fase?.texto ?? 'Subir logs'" :aria-label="ayuda" @click="subir()">
    <Icono :nombre="fase?.icono ?? 'subir'" />
  </button>
  <input ref="archivo" type="file" hidden @change="recibirArchivo($event.target.files[0])">
</template>
