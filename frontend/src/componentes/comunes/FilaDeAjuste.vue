<script setup>
import Icono from './Icono.vue'

defineProps({ icono: String, nombre: String, valor: String, fallo: String })
</script>

<template>
  <button type="button" class="opcion">
    <i class="ficha-icono"><Icono :nombre="icono" /></i>
    <span><b>{{ nombre }}</b><small v-if="valor">{{ valor }}</small><small v-if="fallo" class="ojo">{{ fallo }}</small></span>
    <Icono nombre="sigue" />
  </button>
</template>
