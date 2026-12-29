<script setup>
// Al crear un usuario, Telegram es opcional: el campo aparece, y se exige, solo si se marca.
import { nextTick, ref, watch } from 'vue'
import CampoTelegram from './CampoTelegram.vue'

const alias = defineModel({ type: String })
const tiene = ref(false)
watch(tiene, async (si) => {
  alias.value = ''
  await nextTick()
  if (si) document.getElementById('f-telegram')?.focus()
})
</script>

<template>
  <label class="casilla"><input v-model="tiene" type="checkbox">Usará Telegram</label>
  <Transition name="texto"><div v-if="tiene"><CampoTelegram v-model="alias" /></div></Transition>
</template>
