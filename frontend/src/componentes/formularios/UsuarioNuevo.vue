<script setup>
import { reactive } from 'vue'
import { instituciones, portal } from '../../estado/portal'
import { entregar } from '../../estado/credenciales'
import { crearUsuario } from '../../estado/usuarios'
import Resumen from '../comunes/Resumen.vue'
import CampoUsuario from './CampoUsuario.vue'
import Formulario from './Formulario.vue'
import PreguntaTelegram from './PreguntaTelegram.vue'
import { usarEnvio } from './envio'

const props = defineProps({ institucion: Number })
const emit = defineEmits(['volver'])
const datos = reactive({ institucion: props.institucion ?? (instituciones.value.length === 1 ? instituciones.value[0].id : ''), usuario: '', telegram: '' })
const envio = usarEnvio(async () => {
  const nuevo = await crearUsuario(datos.institucion, datos.usuario, datos.telegram)
  entregar({ titulo: 'Usuario creado con éxito', ...nuevo, telegram: !!datos.telegram })
})
</script>

<template>
  <div class="vista">
    <Resumen volver nota="Usuario nuevo" :titulo="datos.usuario || 'Sin nombre'" @volver="emit('volver')" />
    <Formulario :envio="envio" boton="Crear usuario">
      <label for="f-institucion">Institución</label>
      <select id="f-institucion" v-model="datos.institucion" required data-foco>
        <option value="" disabled>Elige una</option>
        <option v-for="i in instituciones" :key="i.id" :value="i.id">{{ i.nombre }}</option>
      </select>
      <CampoUsuario v-model="datos.usuario" etiqueta="Nombre de usuario" />
      <PreguntaTelegram v-if="portal.datos.telegram" v-model="datos.telegram" />
    </Formulario>
  </div>
</template>
