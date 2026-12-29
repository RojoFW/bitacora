<script setup>
// No se cierra al pulsar fuera ni con Escape: la contraseña no se puede volver a ver.
import { credenciales, entregadas } from '../../estado/credenciales'
import { portal } from '../../estado/portal'
import Modal from '../comunes/Modal.vue'
import CampoCopiar from './CampoCopiar.vue'

const datos = credenciales.value // se conserva mientras se retira
</script>

<template>
  <Modal class="exito" fijo icono="listo" :titulo="datos.titulo">
    <label for="c-usuario">Usuario</label><input id="c-usuario" :value="datos.usuario" readonly>
    <CampoCopiar id="c-clave" etiqueta="Contraseña temporal" :valor="datos.clave" />
    <p v-if="datos.telegram" class="nota">Para activar Telegram, debe pulsar «Iniciar» en {{ portal.datos.telegram?.bot ? `@${portal.datos.telegram.bot}` : 'el bot' }}.</p>
    <button type="button" class="principal ancho" @click="entregadas">Listo</button>
  </Modal>
</template>
