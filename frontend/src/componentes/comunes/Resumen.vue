<script setup>
// Lo principal de cada panel, sobre el color de la marca. Con «volver», es el detalle de una lista.
import Icono from './Icono.vue'

defineProps({ nota: String, titulo: String, volver: Boolean })
defineEmits(['volver'])
</script>

<template>
  <div class="resumen">
    <button v-if="volver" type="button" class="volver" @click="$emit('volver')"><Icono nombre="atras" />Volver</button>
    <p v-if="nota">{{ nota }}</p>
    <strong>{{ titulo }}</strong>
    <slot />
  </div>
</template>
