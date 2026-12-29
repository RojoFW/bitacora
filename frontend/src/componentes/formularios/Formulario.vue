<script setup>
defineProps({ envio: Object, boton: String, cancelable: Boolean })
defineEmits(['cancelar'])
</script>

<template>
  <form :class="{ 'con-error': envio.error }" @submit.prevent="envio.enviar()">
    <slot />
    <div class="pie">
      <div class="fallo" role="alert"><p v-if="envio.error">{{ envio.error }}</p></div>
      <button v-if="cancelable" type="button" @click="$emit('cancelar')">Cancelar</button>
      <button class="principal ancho" :disabled="envio.enCurso">{{ boton }}</button>
    </div>
  </form>
</template>
