<script setup>
import { computed, ref } from 'vue'
import { entregar } from '../../estado/credenciales'
import { avisar } from '../../estado/interfaz'
import { buscarInstitucion, portal } from '../../estado/portal'
import { asociarTelegram, quitarUsuario, restablecerClave } from '../../estado/usuarios'
import Resumen from '../comunes/Resumen.vue'
import CampoTelegram from './CampoTelegram.vue'
import Confirmar from './Confirmar.vue'
import CuentaTelegram from './CuentaTelegram.vue'
import { usarEnvio } from './envio'

const props = defineProps({ usuario: Object })
const emit = defineEmits(['volver', 'quitado', 'recargar'])
const actual = computed(() => (props.usuario.telegram ? `@${props.usuario.telegram.alias}` : ''))
const alias = ref(actual.value)

const cambio = usarEnvio((tarea) => tarea())
const guardarTelegram = () => cambio.enviar(async () => {
  await asociarTelegram(props.usuario.id, alias.value)
  avisar(alias.value ? 'Telegram guardado.' : 'Ya no recibirá avisos por Telegram.')
  emit('recargar')
})
const claveNueva = () => cambio.enviar(async () => entregar({ titulo: 'Contraseña creada con éxito', ...await restablecerClave(props.usuario.id) }))
const quitar = () => cambio.enviar(async () => {
  await quitarUsuario(props.usuario.id)
  avisar(`${props.usuario.usuario} ya no puede entrar.`)
  emit('quitado')
})
</script>

<template>
  <div class="vista">
    <Resumen volver :nota="buscarInstitucion(usuario.institucion)?.nombre" :titulo="usuario.usuario" @volver="emit('volver')" />
    <p v-if="cambio.error" class="error" role="alert">{{ cambio.error }}</p>
    <form v-if="portal.datos.telegram" class="ajuste" @submit.prevent="guardarTelegram">
      <CampoTelegram v-model="alias" opcional />
      <p class="nota"><CuentaTelegram :cuenta="usuario.telegram" /></p>
      <button :class="{ principal: alias !== actual }" :disabled="cambio.enCurso || alias === actual">Guardar Telegram</button>
    </form>
    <section class="ajuste">
      <h3>Contraseña</h3>
      <p class="nota">{{ usuario.estrenado ? 'Al crear una temporal se cierran sus sesiones.' : 'Pendiente de cambiar la temporal.' }}</p>
      <Confirmar accion="Crear contraseña temporal" pregunta="¿Anular la actual?" :ocupado="cambio.enCurso" @si="claveNueva" />
    </section>
    <section class="ajuste">
      <h3>Acceso</h3>
      <p class="nota">Sus entregas se conservan.</p>
      <Confirmar accion="Quitar usuario" :pregunta="`¿Quitar a ${usuario.usuario}?`" :ocupado="cambio.enCurso" @si="quitar" />
    </section>
  </div>
</template>
