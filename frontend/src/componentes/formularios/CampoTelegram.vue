<script setup>
defineProps({ opcional: Boolean })
const alias = defineModel({ type: String })
</script>

<template>
  <label for="f-telegram">Usuario de Telegram</label>
  <input id="f-telegram" v-model.trim="alias" :required="!opcional" placeholder="@nombre" maxlength="64" autocomplete="off">
</template>
