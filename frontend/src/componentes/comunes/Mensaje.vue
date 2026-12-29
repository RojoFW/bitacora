<script setup>
// Popover manual: se ve también por encima de un panel abierto.
import { nextTick, ref, watch } from 'vue'
import { interfaz } from '../../estado/interfaz'

const caja = ref(null)
watch(() => interfaz.mensaje, async (texto) => {
  await nextTick()
  if (caja.value.matches(':popover-open')) caja.value.hidePopover()
  if (texto) caja.value.showPopover()
})
</script>

<template>
  <div ref="caja" class="mensaje" role="status" popover="manual">{{ interfaz.mensaje }}</div>
</template>
