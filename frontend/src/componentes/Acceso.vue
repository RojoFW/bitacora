<script setup>
import { reactive } from 'vue'
import { CUENTAS } from '../demo/servidor'
import { entrar, salir, sesion } from '../estado/sesion'
import Icono from './comunes/Icono.vue'
import CampoClave from './formularios/CampoClave.vue'
import FormClave from './formularios/FormClave.vue'
import Formulario from './formularios/Formulario.vue'
import { usarEnvio } from './formularios/envio'

// Renglones de un registro: [comienzo, final]
const TRAZOS = [[150, 560], [150, 430], [220, 610], [220, 500], [150, 580], [150, 370], [220, 540], [150, 480]]
const datos = reactive({ usuario: CUENTAS[0].usuario, clave: CUENTAS[0].clave })
const usar = ({ usuario, clave }) => Object.assign(datos, { usuario, clave })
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
        <div class="cuentas-demo" role="group" aria-label="Cuenta de ejemplo">
          <button v-for="c in CUENTAS" :key="c.usuario" type="button" :aria-pressed="datos.usuario === c.usuario" @click="usar(c)">{{ c.titulo }}</button>
        </div>
        <Formulario :envio="envio" boton="Entrar">
          <label for="usuario">Usuario</label>
          <input id="usuario" v-model.trim="datos.usuario" required autocomplete="username" autofocus>
          <CampoClave id="clave" v-model="datos.clave" etiqueta="Contraseña" autocomplete="current-password" />
        </Formulario>
      </template>
    </div>
  </div>
</template>
