<script setup>
// Las filas no se mueven al filtrar: el texto se desvanece y aparece el nuevo, y la barra cambia de tamaño.
import { computed, ref, watch } from 'vue'
import { describir } from '../../utiles/descripcion'
import { flecha, miles } from '../../utiles/formato'

const props = defineProps({ panel: Object, elegido: String, unidad: String })
defineEmits(['elegir'])
const puestos = ref(0) // los que ya no hacen falta se quedan vacíos en vez de descolocar la página
watch(() => props.panel.filas.length, (n) => (puestos.value = Math.max(puestos.value, n)), { immediate: true })
const filas = computed(() => {
  const { filas: actuales, filas_anteriores: previas } = props.panel
  const mayor = Math.max(1, ...actuales.map(([, n]) => n), ...(previas ?? []))
  return Array.from({ length: puestos.value }, (_, j) => {
    const [valor, n] = actuales[j] ?? []
    if (valor === undefined) return { valor: '', nombre: '', detalle: '', cifra: '', cambio: '', ancho: 0, antes: 0 }
    return { valor, ...describir(props.panel.campo, valor, props.panel.nombres), cifra: miles(n), cambio: previas ? flecha(n, previas[j]) : '', ancho: (n / mayor) * 100, antes: ((previas?.[j] ?? 0) / mayor) * 100 }
  })
})
</script>

<template>
  <section class="lista" :class="panel.color">
    <h2>{{ panel.titulo }}</h2>
    <p v-if="panel.ayuda">{{ panel.ayuda }}</p>
    <div v-if="panel.filas.length" class="columnas" aria-hidden="true"><b>{{ unidad }}</b><small v-if="panel.mes_anterior">Cambio</small></div>
    <p v-else class="vacia-lista">Nada en este período.</p>
    <button v-for="(f, j) in filas" :key="j" type="button" :class="{ elegida: f.valor && f.valor === elegido, vacia: !f.valor, sola: !panel.mes_anterior }" :style="{ '--n': j }"
      :disabled="!f.valor" :aria-pressed="f.valor === elegido" :title="f.valor" @click="$emit('elegir', f.valor)">
      <Transition name="texto" mode="out-in"><span :key="f.valor">{{ f.nombre }}<small v-if="f.detalle">{{ f.detalle }}</small></span></Transition>
      <Transition name="texto" mode="out-in"><b :key="f.valor + f.cifra">{{ f.cifra }}</b></Transition>
      <Transition name="texto" mode="out-in"><small :key="f.valor + f.cifra + f.cambio">{{ f.cambio }}</small></Transition>
      <em><u :style="{ width: `${f.antes}%` }" /><i :style="{ width: `${f.ancho}%` }" /></em>
    </button>
  </section>
</template>
