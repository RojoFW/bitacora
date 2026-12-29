<script setup>
import { computed } from 'vue'
import { debeEntregar, entrego, leCorresponde, instituciones, mesExigido, portal, textoPlazo, tipos } from '../../estado/portal'
import { admin } from '../../estado/sesion'
import { subir } from '../../estado/subida'
import Resumen from '../comunes/Resumen.vue'
import { fechaDia, mes, vence } from '../../utiles/formato'

const pendientesDe = (i) => tipos.value.filter((t) => !entrego(i, t.id, mesExigido.value))
const obligadas = computed(() => instituciones.value.filter((i) => tipos.value.some((t) => debeEntregar(i, t.id, mesExigido.value)) || !pendientesDe(i).length))
const hechas = computed(() => obligadas.value.filter((i) => !pendientesDe(i).length).length)
const falta = computed(() => !admin.value && hechas.value < obligadas.value.length)
const resumen = computed(() => {
  if (!obligadas.value.length) return 'Aún no se exigen'
  if (admin.value) return `${hechas.value} de ${obligadas.value.length} instituciones`
  return falta.value ? 'Falta tu entrega' : 'Al día'
})
// Al cliente se le pide primero lo más antiguo que deba
const pendiente = computed(() => falta.value && { institucion: obligadas.value[0].id, tipo: pendientesDe(obligadas.value[0])[0].id })
const elMes = computed(() => (falta.value ? leCorresponde(obligadas.value[0], pendiente.value.tipo) : mesExigido.value))
</script>

<template>
  <Resumen :nota="`Entregas de ${mes(elMes)}`" :titulo="resumen">
    <div v-if="admin && obligadas.length" class="linea"><i :style="{ width: `calc(${(hechas / obligadas.length) * 100}% - 7px)` }" /></div>
    <template v-if="falta">
      <p>{{ textoPlazo(elMes) }}, el {{ fechaDia(vence(elMes, portal.datos.plazo)) }}.</p>
      <button type="button" @click="subir(pendiente)">Subir {{ mes(elMes) }}</button>
    </template>
  </Resumen>
</template>
