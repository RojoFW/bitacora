<script setup>
import { portal } from '../../estado/portal'

defineProps({ cuenta: Object })
</script>

<template>
  <template v-if="!cuenta">Sin asociar.</template>
  <template v-else-if="!cuenta.comprobado">Cuenta sin verificar.</template>
  <template v-else-if="!cuenta.activo">Sin activar: hay que pulsar «Iniciar» en {{ portal.datos.telegram.bot ? `@${portal.datos.telegram.bot}` : 'el bot' }}.</template>
  <template v-else>Activo{{ cuenta.nombre ? `: ${cuenta.nombre}` : '' }}.</template>
</template>
