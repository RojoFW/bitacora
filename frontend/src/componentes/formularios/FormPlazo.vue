<script setup>
import { computed, ref } from 'vue'
import { avisar } from '../../estado/interfaz'
import { guardarPlazo, mesExigido, portal } from '../../estado/portal'
import { fechaDia, mes, vence } from '../../utiles/formato'
import Formulario from './Formulario.vue'
import { usarEnvio } from './envio'

const emit = defineEmits(['listo', 'cancelar'])
const dia = ref(portal.datos.plazo)
const valido = computed(() => Number.isInteger(dia.value) && dia.value >= 1 && dia.value <= 28)
const envio = usarEnvio(async () => {
  await guardarPlazo(dia.value)
  avisar('Plazo guardado.')
  emit('listo')
})
</script>

<template>
  <Formulario :envio="envio" boton="Guardar plazo" cancelable @cancelar="emit('cancelar')">
    <label for="f-plazo">Día límite del mes siguiente</label>
    <input id="f-plazo" v-model.number="dia" type="number" min="1" max="28" required>
    <p class="importante">{{ valido ? `${mes(mesExigido)} vence el ${fechaDia(vence(mesExigido, dia))}` : 'Elige un día del 1 al 28' }}</p>
  </Formulario>
</template>
