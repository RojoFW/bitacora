<script setup>
import { reactive } from 'vue'
import { entregar } from '../../estado/credenciales'
import { crearInstitucion, portal } from '../../estado/portal'
import { elegirInstitucion } from '../../estado/seleccion'
import Resumen from '../comunes/Resumen.vue'
import CampoUsuario from './CampoUsuario.vue'
import Formulario from './Formulario.vue'
import PreguntaTelegram from './PreguntaTelegram.vue'
import { usarEnvio } from './envio'

const datos = reactive({ nombre: '', usuario: '', telegram: '' })
const envio = usarEnvio(async () => {
  const { id, usuario, clave } = await crearInstitucion(datos)
  elegirInstitucion(id)
  entregar({ titulo: 'Institución creada con éxito', usuario, clave, telegram: !!datos.telegram })
})
</script>

<template>
  <Resumen nota="Nueva institución" :titulo="datos.nombre || 'Sin nombre'" />
  <Formulario :envio="envio" boton="Crear institución">
    <label for="f-nombre">Nombre de la institución</label>
    <input id="f-nombre" v-model.trim="datos.nombre" required minlength="2" maxlength="64" autocomplete="off" autofocus>
    <CampoUsuario v-model="datos.usuario" etiqueta="Primer usuario" />
    <PreguntaTelegram v-if="portal.datos.telegram" v-model="datos.telegram" />
  </Formulario>
</template>
