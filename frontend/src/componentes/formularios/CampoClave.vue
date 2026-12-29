<script setup>
import { ref } from 'vue'
import Icono from '../comunes/Icono.vue'

defineOptions({ inheritAttrs: false })
defineProps({ id: String, etiqueta: String })
const clave = defineModel({ type: String })
const visible = ref(false)
</script>

<template>
  <label :for="id">{{ etiqueta }}</label>
  <div class="campo-clave">
    <input :id="id" v-model="clave" v-bind="$attrs" :type="visible ? 'text' : 'password'" required autocapitalize="off" spellcheck="false">
    <button type="button" :title="visible ? 'Ocultar' : 'Ver'" :aria-label="`${visible ? 'Ocultar' : 'Ver'}: ${etiqueta.toLowerCase()}`" :aria-pressed="visible" @click="visible = !visible">
      <Icono :nombre="visible ? 'ojo-tachado' : 'ojo'" />
    </button>
  </div>
</template>
