<script setup>
// Se aparta cuando el cursor se acerca, para dejar leer lo que tapa.
import { onBeforeUnmount, onMounted, ref } from 'vue'

const MARGEN = 12
const marca = ref(null)
const cerca = ref(false)
function mirar(e) {
  const r = marca.value.getBoundingClientRect()
  cerca.value = e.clientX > r.left - MARGEN && e.clientX < r.right + MARGEN && e.clientY > r.top - MARGEN && e.clientY < r.bottom + MARGEN
}
onMounted(() => addEventListener('pointermove', mirar))
onBeforeUnmount(() => removeEventListener('pointermove', mirar))
</script>

<template>
  <img ref="marca" class="marca-de-agua" :class="{ oculta: cerca }" src="/logo-vertical.svg" alt="Bitácora">
</template>
