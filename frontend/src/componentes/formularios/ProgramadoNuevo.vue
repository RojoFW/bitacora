<script setup>
import { computed, ref } from 'vue'
import { avisar } from '../../estado/interfaz'
import { buscarInstitucion, instituciones, portal } from '../../estado/portal'
import { programarInforme } from '../../estado/programados'
import CuentaTelegram from './CuentaTelegram.vue'
import Formulario from './Formulario.vue'
import { usarEnvio } from './envio'

const CORREO = 'correo'
const props = defineProps({ personas: Array })
const emit = defineEmits(['listo', 'cancelar'])
const medios = portal.datos.envio_de_informes
const dia = ref(Math.min(portal.datos.plazo + 1, 28))
const destino = ref(medios.telegram ? '' : CORREO) // el número de un usuario, o «correo»
const correo = ref('')
const institucion = ref(null)

const persona = computed(() => props.personas.find((p) => p.id === destino.value))
const suya = computed(() => persona.value?.institucion ?? null) // un cliente solo recibe lo de su institución
const envio = usarEnvio(async () => {
  const quien = destino.value === CORREO ? { correo: correo.value } : { usuario: destino.value }
  await programarInforme({ dia: dia.value, institucion: suya.value ?? institucion.value, ...quien })
  avisar('Envío programado.')
  emit('listo')
})
</script>

<template>
  <Formulario :envio="envio" boton="Programar" cancelable @cancelar="emit('cancelar')">
    <label for="f-dia">Día del mes</label>
    <input id="f-dia" v-model.number="dia" type="number" min="1" max="28" required>
    <label for="f-destino">Para quién</label>
    <select id="f-destino" v-model="destino" required>
      <option v-if="medios.telegram" value="" disabled>Elige a quién</option>
      <template v-if="medios.telegram">
        <option v-for="p in personas" :key="p.id" :value="p.id">@{{ p.telegram.alias }} ({{ p.usuario }})</option>
      </template>
      <option v-if="medios.correo" :value="CORREO">Una dirección de correo</option>
    </select>
    <p v-if="medios.telegram && !personas.length" class="nota">Ningún usuario tiene Telegram asociado.</p>
    <p v-if="persona && !persona.telegram.activo" class="nota"><CuentaTelegram :cuenta="persona.telegram" /></p>
    <template v-if="destino === CORREO">
      <label for="f-correo">Dirección de correo</label>
      <input id="f-correo" v-model.trim="correo" type="email" required maxlength="254" placeholder="nombre@empresa.cu" autocomplete="off">
    </template>
    <p v-if="suya" class="nota">Informe de {{ buscarInstitucion(suya)?.nombre }}.</p>
    <template v-else>
      <label for="f-informe">Informe</label>
      <select id="f-informe" v-model="institucion">
        <option :value="null">Todas las instituciones</option>
        <option v-for="i in instituciones" :key="i.id" :value="i.id">{{ i.nombre }}</option>
      </select>
    </template>
  </Formulario>
</template>
