<script setup>
// Un tipo de panel nuevo se dibuja aquí. Las cifras eligen qué gráfico se ve.
import { computed, ref, watch } from 'vue'
import { alternarFiltro, mesCompleto, seleccion } from '../../estado/seleccion'
import { cargarTablero, tablero } from '../../estado/tablero'
import { comparado } from '../../utiles/formato'
import Cifra from './Cifra.vue'
import Filtros from './Filtros.vue'
import GraficoPorDia from './GraficoPorDia.vue'
import ListaTop from './ListaTop.vue'
import SinDatos from './SinDatos.vue'

const paneles = computed(() => (tablero.datos?.paneles ?? []).map((p, j) => ({ ...p, j })))
const de = (tipo) => paneles.value.filter((p) => p.tipo === tipo)
const totales = computed(() => de('total').sort((a, b) => (b.color === 'alerta') - (a.color === 'alerta'))) // las alertas, primero
const elegido = ref(null)
watch(() => seleccion.tipo, () => (elegido.value = null))
const total = computed(() => totales.value.find((p) => p.j === elegido.value) ?? totales.value[0])
const cambio = computed(() => total.value?.mes_anterior && comparado(total.value.valor, total.value.anterior, total.value.mes_anterior, mesCompleto.value))
const suyo = (p) => p.total === null || p.total === total.value?.j // cada cifra tiene su gráfico y sus listas
const graficos = computed(() => de('por_dia').filter(suyo))
const listas = computed(() => de('top').filter(suyo))

function filtrar(panel, valor) {
  alternarFiltro(panel.campo, valor)
  elegido.value = panel.total ?? elegido.value // el gráfico pasa a mostrar lo mismo que la lista
}
</script>

<template>
  <main>
    <div v-if="tablero.error" class="vacio">
      <h1>No se pudo cargar el dashboard</h1>
      <p>{{ tablero.error }}</p>
      <button type="button" class="principal" @click="cargarTablero">Reintentar</button>
    </div>
    <p v-else-if="!tablero.datos" class="cargando" role="status">Cargando…</p>
    <div v-else-if="tablero.datos.con_datos" class="entrada">
      <div class="cifras">
        <Cifra v-for="p in totales" :key="p.j" :panel="p" :elegida="p === total" @click="elegido = p.j" />
        <Transition name="texto" mode="out-in">
          <p v-if="cambio" :key="cambio.titulo + cambio.detalle" class="cambio"><strong>{{ cambio.titulo }}</strong>{{ cambio.detalle }}</p>
        </Transition>
      </div>
      <Filtros />
      <GraficoPorDia v-for="p in graficos" :key="p.j" :panel="p" />
      <div class="listas">
        <ListaTop v-for="p in listas" :key="p.j" :panel="p" :unidad="total.titulo" :elegido="seleccion.filtros[p.campo]" @elegir="filtrar(p, $event)" />
      </div>
    </div>
    <SinDatos v-else />
  </main>
</template>
