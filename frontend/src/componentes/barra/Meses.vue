<script setup>
// Un año, de enero a diciembre, con el estado de cada entrega. Las flechas pasan al otro año del que se guardan datos,
// sin cambiar lo que se está viendo. Durante una subida la línea se llena según el avance.
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { aniosGuardados, estadoConjunto, instituciones, mesesDe, mesExigido } from '../../estado/portal'
import { elegirMes, institucion, seleccion } from '../../estado/seleccion'
import { subida } from '../../estado/subida'
import { mes, mesAnio } from '../../utiles/formato'
import Icono from '../comunes/Icono.vue'

const ESTADOS = { entregado: 'Entregado', atrasado: 'Atrasado', pendiente: 'En plazo', futuro: 'Todavía no toca', fuera: 'Sin datos' }
const ICONOS = { entregado: 'listo', atrasado: 'falta' }
const tira = ref(null)
const anio = ref(seleccion.mes.slice(0, 4))
const sentido = ref('avanza')
const vistas = computed(() => (institucion.value ? [institucion.value] : instituciones.value))
const estadoDe = (m) => estadoConjunto(vistas.value, seleccion.tipo, m)
const meses = computed(() => mesesDe(anio.value).map((m) => {
  const estado = estadoDe(m)
  return { m, estado, elegible: !['fuera', 'futuro'].includes(estado) || m === mesExigido.value }
}))
const leyenda = computed(() => ['entregado', 'atrasado', 'pendiente'].filter((e) => e !== 'pendiente' || meses.value.some((x) => x.estado === e)))
const flechas = computed(() => {
  const anios = aniosGuardados(vistas.value, seleccion.tipo)
  const flecha = (otro) => ({ anio: otro, atraso: !!otro && mesesDe(otro).some((m) => estadoDe(m) === 'atrasado') })
  return { antes: flecha(anios.findLast((a) => a < anio.value)), despues: flecha(anios.find((a) => a > anio.value)) }
})

function ver(otro) {
  if (otro === anio.value) return
  sentido.value = otro > anio.value ? 'avanza' : 'vuelve'
  anio.value = otro
}
function centrar() {
  const caja = tira.value
  const elegido = caja?.querySelector('.elegido')
  if (elegido) caja.scrollTo({ left: elegido.offsetLeft - (caja.clientWidth - elegido.clientWidth) / 2 }) // solo se mueve en el móvil
}
onMounted(() => {
  centrar()
  addEventListener('resize', centrar)
})
onBeforeUnmount(() => removeEventListener('resize', centrar))
watch(() => [seleccion.mes, seleccion.institucion], () => {
  if (!seleccion.mes) return
  ver(seleccion.mes.slice(0, 4))
  nextTick(centrar)
})
</script>

<template>
  <div class="tiempo">
    <div class="claves" aria-hidden="true"><span v-for="e in leyenda" :key="e" :class="e">{{ ESTADOS[e] }}</span></div>
    <button type="button" class="flecha" :class="{ atraso: flechas.antes.atraso }" :disabled="!flechas.antes.anio" :title="flechas.antes.anio"
      :aria-label="`Año anterior${flechas.antes.atraso ? ', con atrasos' : ''}`" @click="ver(flechas.antes.anio)"><Icono nombre="atras" /></button>
    <div ref="tira" class="ventana">
      <Transition :name="sentido" mode="out-in" @after-enter="centrar">
        <nav :key="anio" class="meses" :aria-label="`Meses de ${anio}`">
          <div class="tramo" aria-hidden="true"><i><b :style="{ transform: `scaleX(${subida.avance / 100})` }" /></i><span>{{ anio }}</span></div>
          <button v-for="({ m, estado, elegible }, j) in meses" :key="m" type="button" :class="[estado, { elegido: m === seleccion.mes }]" :style="{ gridColumn: j + 1 }"
            :disabled="!elegible" :aria-current="m === seleccion.mes" :aria-label="`${mesAnio(m)}: ${ESTADOS[estado].toLowerCase()}`" :title="ESTADOS[estado]" @click="elegirMes(m)">
            <span class="nodo"><Icono v-if="ICONOS[estado]" :nombre="ICONOS[estado]" /></span>{{ mes(m).slice(0, 3) }}
          </button>
        </nav>
      </Transition>
    </div>
    <button type="button" class="flecha" :class="{ atraso: flechas.despues.atraso }" :disabled="!flechas.despues.anio" :title="flechas.despues.anio"
      :aria-label="`Año siguiente${flechas.despues.atraso ? ', con atrasos' : ''}`" @click="ver(flechas.despues.anio)"><Icono nombre="sigue" /></button>
  </div>
</template>
