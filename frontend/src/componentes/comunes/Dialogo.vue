<script setup>
// Panel lateral. No se cierra solo: avisa, y App lo retira con su animación de salida.
import { onMounted, ref } from 'vue'
import Icono from './Icono.vue'

defineProps({ titulo: String })
const emit = defineEmits(['cerrar'])
const caja = ref(null)
onMounted(() => caja.value.showModal())
</script>

<template>
  <dialog ref="caja" class="panel" aria-labelledby="titulo-dialogo" @cancel.self.prevent="emit('cerrar')" @pointerdown.self="emit('cerrar')">
    <div class="hoja-dialogo">
      <header>
        <h2 id="titulo-dialogo">{{ titulo }}</h2>
        <button type="button" class="cerrar" title="Cerrar" aria-label="Cerrar" @click="emit('cerrar')"><Icono nombre="mal" /></button>
      </header>
      <div class="cuerpo"><slot /></div>
    </div>
  </dialog>
</template>
