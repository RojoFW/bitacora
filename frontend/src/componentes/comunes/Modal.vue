<script setup>
// Ventana centrada para una sola tarea. «fijo»: solo la cierra su botón. Quien la abre la envuelve en <Transition name="panel">.
import { onMounted, ref } from 'vue'
import Icono from './Icono.vue'

const props = defineProps({ titulo: String, icono: String, fijo: Boolean })
const emit = defineEmits(['cerrar'])
const caja = ref(null)
const cerrar = () => props.fijo || emit('cerrar')
onMounted(() => {
  caja.value.showModal()
  caja.value.querySelector('[data-foco], input, select')?.focus()
})
</script>

<template>
  <dialog ref="caja" class="modal" aria-labelledby="titulo-modal" @cancel.self.prevent="cerrar" @pointerdown.self="cerrar">
    <header><span><Icono :nombre="icono" /></span><h2 id="titulo-modal">{{ titulo }}</h2></header>
    <div class="contenido"><slot /></div>
  </dialog>
</template>
