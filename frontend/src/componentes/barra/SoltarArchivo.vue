<script setup>
// Arrastrar el archivo de logs sobre cualquier parte de la página equivale a pulsar «Subir».
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { nombreInstitucion, seleccion } from '../../estado/seleccion'
import { soltar } from '../../estado/subida'

const encima = ref(false)
const esArchivo = (e) => e.dataTransfer?.types.includes('Files')
const EVENTOS = {
  dragenter: (e) => (encima.value = !document.querySelector('dialog[open]')),
  dragover: () => {},
  dragleave: (e) => e.relatedTarget || (encima.value = false), // sin destino: salió de la ventana
  drop: (e) => {
    if (encima.value) soltar(e.dataTransfer.files[0])
    encima.value = false
  },
}
function atender(e) {
  if (!esArchivo(e)) return
  e.preventDefault() // si no, el navegador abriría el archivo
  EVENTOS[e.type](e)
}
onMounted(() => Object.keys(EVENTOS).forEach((x) => addEventListener(x, atender)))
onBeforeUnmount(() => Object.keys(EVENTOS).forEach((x) => removeEventListener(x, atender)))
</script>

<template>
  <Teleport to="body">
    <Transition name="sube">
      <div v-if="encima" class="soltar">
        {{ seleccion.institucion === null ? 'Elige antes una institución' : 'Suelta el archivo' }}
        <p>{{ seleccion.institucion === null ? 'No se sabe de quién son los logs' : `Para ${nombreInstitucion}` }}</p>
      </div>
    </Transition>
  </Teleport>
</template>
