<script setup>
import { computed } from 'vue'
import { abrirPanel } from '../../estado/interfaz'
import { debeEntregar, entrego, instituciones, mesExigido, portal, textoPlazo } from '../../estado/portal'
import { institucion, seleccion } from '../../estado/seleccion'
import { admin } from '../../estado/sesion'
import { siguiente, subir } from '../../estado/subida'
import { fechaDia, mes, mesAnio, vence } from '../../utiles/formato'

const primera = computed(() => admin.value && !instituciones.value.length)
const ordenado = computed(() => siguiente.value && siguiente.value < seleccion.mes && !entrego(institucion.value, seleccion.tipo, siguiente.value))
const titulo = computed(() => {
  if (!institucion.value) return `Nadie ha entregado ${mes(seleccion.mes)}`
  return entrego(institucion.value, seleccion.tipo, seleccion.mes)
    ? 'Sin registros' : `${institucion.value.nombre} no ha entregado ${mes(seleccion.mes)}`
})
</script>

<template>
  <div v-if="primera" class="vacio entrada">
    <h1>Crea la primera institución</h1>
    <button type="button" class="principal" @click="abrirPanel('institucion')">Crear institución</button>
  </div>
  <div v-else :key="titulo" class="vacio entrada">
    <h1>{{ titulo }}</h1>
    <p v-if="ordenado">Antes hay que entregar {{ mesAnio(siguiente).toLowerCase() }}: los meses se entregan en orden.</p>
    <p v-else-if="seleccion.mes > mesExigido">Podrás subir los logs cuando termine el mes.</p>
    <p v-else-if="!admin && siguiente !== seleccion.mes">Los logs de meses anteriores los sube el administrador.</p>
    <p v-else-if="institucion && !debeEntregar(institucion, seleccion.tipo, seleccion.mes)">Es anterior al alta de la institución y no es obligatorio. Si tienes los logs, puedes subirlos.</p>
    <p v-else>{{ textoPlazo(seleccion.mes) }}, el {{ fechaDia(vence(seleccion.mes, portal.datos.plazo)) }}.</p>
    <button v-if="ordenado || admin || siguiente === seleccion.mes" type="button" class="principal" @click="subir()">Subir {{ siguiente ? mes(ordenado ? siguiente : seleccion.mes) : 'logs' }}</button>
  </div>
</template>
