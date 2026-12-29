<script setup>
import { computed } from 'vue'
import { alternarFiltro, mesCompleto, seleccion, todosLosDias } from '../../estado/seleccion'
import { tablero } from '../../estado/tablero'
import { describir } from '../../utiles/descripcion'

const dias = computed(() => (seleccion.desde === seleccion.hasta ? `Día ${seleccion.desde}` : `Del ${seleccion.desde} al ${seleccion.hasta}`))
const nombre = (campo, valor) => describir(campo, valor, tablero.datos.paneles.find((p) => p.campo === campo)?.nombres).nombre
const fichas = computed(() => [
  ...(mesCompleto.value ? [] : [{ id: 'dias', texto: dias.value, quitar: todosLosDias }]),
  ...Object.entries(seleccion.filtros).map(([campo, valor]) => ({ id: campo, texto: nombre(campo, valor), quitar: () => alternarFiltro(campo, valor) })),
])
</script>

<template>
  <div class="filtros">
    <Transition name="texto" mode="out-in">
      <p v-if="!fichas.length">Para ver solo una parte, arrastra sobre los días o pulsa una fila.</p>
      <div v-else>
        <span>Viendo solo</span>
        <TransitionGroup name="ficha">
          <button v-for="f in fichas" :key="f.id" type="button" class="ficha" title="Quitar" :aria-label="`Quitar: ${f.texto}`" @click="f.quitar"><span>{{ f.texto }}</span></button>
        </TransitionGroup>
      </div>
    </Transition>
  </div>
</template>
