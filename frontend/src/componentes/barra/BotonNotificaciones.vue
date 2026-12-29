<script setup>
import { sinLeer } from '../../estado/avisos'
import { abrirPanel } from '../../estado/interfaz'
import Icono from '../comunes/Icono.vue'
</script>

<template>
  <button type="button" title="Notificaciones" :aria-label="sinLeer ? `Notificaciones: ${sinLeer} sin leer` : 'Notificaciones'" @click="abrirPanel('notificaciones')">
    <Icono nombre="campana" /><span v-if="sinLeer" class="cuenta">{{ sinLeer }}</span>
  </button>
</template>
