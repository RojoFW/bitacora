<script setup>
import { ref } from 'vue'
import { avisar } from '../../estado/interfaz'
import { cambiarDia, enviarAhora, quitarProgramado } from '../../estado/programados'
import Confirmar from './Confirmar.vue'
import Formulario from './Formulario.vue'
import { usarEnvio } from './envio'

const props = defineProps({ envio: Object })
const emit = defineEmits(['listo', 'cancelar', 'recargar'])
const dia = ref(props.envio.dia)
const cambio = usarEnvio(async (tarea = (id) => cambiarDia(id, dia.value), aviso = 'Día guardado.', evento = 'listo') => {
  await tarea(props.envio.id)
  avisar(aviso)
  emit(evento)
})
</script>

<template>
  <Formulario :envio="cambio" boton="Guardar día" cancelable @cancelar="emit('cancelar')">
    <dl class="repaso"><dt>Para</dt><dd>{{ envio.destino }}</dd><dt>Informe</dt><dd>{{ envio.informe }}</dd><dt>Próximo</dt><dd>{{ envio.cuando }}</dd></dl>
    <p v-if="envio.fallo" class="error">{{ envio.fallo }}</p>
    <label for="f-dia">Día del mes</label>
    <input id="f-dia" v-model.number="dia" type="number" min="1" max="28" required>
    <div class="otras">
      <button type="button" :disabled="cambio.enCurso" @click="cambio.enviar(enviarAhora, 'Informe enviado.', 'recargar')">{{ cambio.enCurso ? 'Espera…' : 'Enviar ahora' }}</button>
      <Confirmar accion="Quitar envío" pregunta="¿Quitarlo?" :ocupado="cambio.enCurso" @si="cambio.enviar(quitarProgramado, 'Envío quitado.')" />
    </div>
  </Formulario>
</template>
