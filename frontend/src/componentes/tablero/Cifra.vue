<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { miles } from '../../utiles/formato'

const props = defineProps({ panel: Object, elegida: Boolean })
const DURACION = 600
const visto = ref(0) // al aparecer cuenta desde cero
let cuadro
function contar(final) {
  cancelAnimationFrame(cuadro)
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return (visto.value = final)
  const inicio = visto.value
  const t0 = performance.now()
  const paso = (t) => {
    const avance = Math.min(1, Math.max(0, t - t0) / DURACION)
    visto.value = Math.round(final + (inicio - final) * (1 - avance) ** 4)
    if (avance < 1) cuadro = requestAnimationFrame(paso)
  }
  cuadro = requestAnimationFrame(paso)
}
onMounted(() => contar(props.panel.valor))
watch(() => props.panel.valor, contar)
onBeforeUnmount(() => cancelAnimationFrame(cuadro))
</script>

<template>
  <button type="button" class="cifra" :class="[panel.color, { elegida }]" :aria-pressed="elegida"><b>{{ miles(visto) }}</b> <span>{{ panel.titulo }}</span></button>
</template>
