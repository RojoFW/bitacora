<script setup>
// Una acción que no se deshace: la primera pulsación pregunta y la segunda la hace.
import { ref } from 'vue'

defineProps({ accion: String, pregunta: String, ocupado: Boolean })
defineEmits(['si'])
const preguntando = ref(false)
</script>

<template>
  <Transition name="texto" mode="out-in">
    <button v-if="!preguntando" type="button" @click="preguntando = true">{{ accion }}</button>
    <div v-else class="pregunta" role="group" :aria-label="pregunta">
      <b>{{ pregunta }}</b>
      <button type="button" class="principal" :disabled="ocupado" @click="$emit('si')">Sí</button>
      <button type="button" @click="preguntando = false">No</button>
    </div>
  </Transition>
</template>
