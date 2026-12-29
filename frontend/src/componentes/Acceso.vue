<script setup>
import { reactive } from 'vue'
import { entrar, salir, sesion } from '../estado/sesion'
import Icono from './comunes/Icono.vue'
import CampoClave from './formularios/CampoClave.vue'
import FormClave from './formularios/FormClave.vue'
import Formulario from './formularios/Formulario.vue'
import { usarEnvio } from './formularios/envio'

// Renglones de un registro: [comienzo, final]
const TRAZOS = [[150, 560], [150, 430], [220, 610], [220, 500], [150, 580], [150, 370], [220, 540], [150, 480]]
const datos = reactive({ usuario: '', clave: '' })
const envio = usarEnvio(async () => {
  try {
    await entrar(datos.usuario, datos.clave)
  } finally {
    datos.clave = ''
  }
})
</script>

<template>
  <div class="acceso">
    <div class="arte" aria-hidden="true">
      <svg viewBox="0 0 700 800" preserveAspectRatio="xMidYMid slice">
        <path v-for="([desde, hasta], n) in TRAZOS" :key="n" :d="`M${desde} ${170 + n * 66}H${hasta}`" pathLength="1" :style="{ '--n': n }" />
      </svg>
    </div>
    <div class="formulario">
      <img src="/logo-vertical.svg" alt="Bitácora" width="150">
      <template v-if="sesion.perfil?.cambiar_clave">
        <button type="button" class="volver" @click="salir"><Icono nombre="atras" />Volver</button>
        <h1>Crea tu contraseña</h1>
        <FormClave estrena />
      </template>
      <template v-else>
        <h1>Análisis de logs</h1>
        <Formulario :envio="envio" boton="Entrar">
          <label for="usuario">Usuario</label>
          <input id="usuario" v-model.trim="datos.usuario" required autocomplete="username" autofocus>
          <CampoClave id="clave" v-model="datos.clave" etiqueta="Contraseña" autocomplete="current-password" />
        </Formulario>
        <p class="tenue ayuda">¿Olvidaste la contraseña? Pide una nueva al administrador.</p>
      </template>
    </div>
  </div>
</template>
