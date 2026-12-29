<script setup>
defineProps({ etiqueta: String })
const usuario = defineModel({ type: String })
</script>

<template>
  <label for="f-usuario">{{ etiqueta }}</label>
  <input id="f-usuario" v-model.trim="usuario" required pattern="[A-Za-z0-9][A-Za-z0-9._\-]{2,63}" title="Al menos 3 caracteres: letras sin acento, números, punto o guion" autocomplete="off">
</template>
