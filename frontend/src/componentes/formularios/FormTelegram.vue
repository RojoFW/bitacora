<script setup>
// La cuenta del propio administrador. Las de los demás se escriben en «Usuarios».
import { ref } from 'vue'
import { avisar } from '../../estado/interfaz'
import { asociarme } from '../../estado/telegram'
import CampoTelegram from './CampoTelegram.vue'
import CuentaTelegram from './CuentaTelegram.vue'
import Formulario from './Formulario.vue'
import { usarEnvio } from './envio'

const props = defineProps({ cuenta: Object })
const emit = defineEmits(['listo', 'cancelar'])
const alias = ref(props.cuenta ? `@${props.cuenta.alias}` : '')
const envio = usarEnvio(async () => {
  await asociarme(alias.value)
  avisar(alias.value ? 'Telegram guardado.' : 'Ya no recibirás avisos por Telegram.')
  emit('listo')
})
</script>

<template>
  <Formulario :envio="envio" boton="Guardar" cancelable @cancelar="emit('cancelar')">
    <CampoTelegram v-model="alias" opcional />
    <p v-if="cuenta" class="nota"><CuentaTelegram :cuenta="cuenta" /></p>
  </Formulario>
</template>
