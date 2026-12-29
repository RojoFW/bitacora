<script setup>
// Botón con un menú flotante. Usa la API popover: se cierra al pulsar fuera o con Escape.
import { ref } from 'vue'

defineOptions({ inheritAttrs: false })
const props = defineProps({ id: String, fijo: Boolean })
const emit = defineEmits(['cierra'])
const boton = ref(null)
const menu = ref(null)

function colocar(e) {
  if (e.newState !== 'open') return
  const r = boton.value.getBoundingClientRect()
  menu.value.style.top = `${r.bottom + 6}px`
  menu.value.style.left = `${Math.max(8, Math.min(r.left, innerWidth - 296))}px`
}
defineExpose({
  abrir: () => menu.value.matches(':popover-open') || menu.value.showPopover(),
  cerrar: () => menu.value.matches(':popover-open') && menu.value.hidePopover(),
})
</script>

<template>
  <button ref="boton" type="button" v-bind="$attrs" :disabled="props.fijo" :popovertarget="id"><slot name="boton" /></button>
  <div :id="id" ref="menu" class="menu" popover @beforetoggle="colocar" @toggle="$event.newState === 'closed' && emit('cierra')">
    <slot />
  </div>
</template>
