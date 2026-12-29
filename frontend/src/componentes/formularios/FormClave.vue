<script setup>
import { reactive } from 'vue'
import { avisar } from '../../estado/interfaz'
import { cambiarClave } from '../../estado/sesion'
import CampoClave from './CampoClave.vue'
import Formulario from './Formulario.vue'
import { usarEnvio } from './envio'

defineProps({ estrena: Boolean }) // acaba de entrar con la temporal: no se le vuelve a pedir
const emit = defineEmits(['listo', 'cancelar'])
const datos = reactive({ actual: '', nueva: '', repetida: '' })
const envio = usarEnvio(async () => {
  await cambiarClave(datos)
  avisar('Contraseña cambiada.')
  emit('listo')
})
</script>

<template>
  <Formulario :envio="envio" boton="Guardar contraseña" :cancelable="!estrena" @cancelar="emit('cancelar')">
    <CampoClave v-if="!estrena" id="f-actual" v-model="datos.actual" etiqueta="Contraseña actual" autocomplete="current-password" />
    <CampoClave id="f-nueva" v-model="datos.nueva" etiqueta="Contraseña nueva" minlength="10" autocomplete="new-password" />
    <p class="nota">Al menos 10 caracteres.</p>
    <CampoClave id="f-repetida" v-model="datos.repetida" etiqueta="Repite la contraseña nueva" autocomplete="new-password" />
  </Formulario>
</template>
