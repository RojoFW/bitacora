<script setup>
// Cada día, una columna; detrás, más ancha y en gris, la del mes anterior. Arrastrando se eligen días y los demás desaparecen.
import { computed, ref } from 'vue'
import { elegirDias, mesCompleto, seleccion, todosLosDias } from '../../estado/seleccion'
import { dias as diasDe, mayuscula, mes, miles, tope } from '../../utiles/formato'

const props = defineProps({ panel: Object })
const caja = ref(null)
const sobre = ref(null) // día bajo el cursor
const inicio = ref(null) // día donde empezó el arrastre

const dias = computed(() => {
  const { filas, filas_anteriores: previas } = props.panel
  const datos = new Map(filas.map(([d, n], j) => [d, { n, antes: previas?.[j] ?? null }])) // null: no se compara o ese día no existía
  return Array.from({ length: diasDe(seleccion.mes) }, (_, j) => ({ d: j + 1, n: 0, antes: null, ...datos.get(j + 1) }))
})
const visible = (d) => d >= seleccion.desde && d <= seleccion.hasta
const maximo = computed(() => tope(Math.max(...dias.value.filter((x) => visible(x.d)).flatMap((x) => [x.n, x.antes ?? 0]))))
const alto = (n) => ({ height: `${Math.min(1, n / maximo.value) * 100}%` })
const marcado = (d) => inicio.value !== null && (d - inicio.value) * (d - sobre.value) <= 0
const senalado = computed(() => dias.value[sobre.value - 1])
const cuantos = computed(() => seleccion.hasta - seleccion.desde + 1)
const izquierda = computed(() => `${Math.min(88, Math.max(12, ((sobre.value - seleccion.desde + 0.5) / cuantos.value) * 100))}%`)
const descripcion = computed(() => `${props.panel.titulo}. ${dias.value.filter((x) => visible(x.d))
  .map((x) => `Día ${x.d}: ${x.n}${x.antes === null ? '' : `, ${props.panel.mes_anterior} ${x.antes}`}`).join('; ')}`)

const enRango = (d) => Math.min(seleccion.hasta, Math.max(seleccion.desde, d))
function diaEn(e) {
  const r = caja.value.getBoundingClientRect()
  return enRango(seleccion.desde + Math.floor(((e.clientX - r.left) / r.width) * cuantos.value))
}
function empezar(e) {
  if (e.button) return
  caja.value.setPointerCapture(e.pointerId) // el arrastre sigue aunque el cursor salga del gráfico
  sobre.value = inicio.value = diaEn(e)
}
function soltar() {
  if (inicio.value !== null) elegirDias(inicio.value, sobre.value)
  cancelar()
}
const cancelar = () => (inicio.value = sobre.value = null)
const salir = () => inicio.value === null && cancelar()

/** Con el teclado: flechas para moverse, Mayús para abarcar varios, Intro para elegir y Escape para volver al mes. */
function teclear(e) {
  const paso = { ArrowLeft: -1, ArrowRight: 1 }[e.key]
  if (paso) {
    const antes = sobre.value ?? (paso > 0 ? seleccion.desde - 1 : seleccion.hasta + 1)
    inicio.value = e.shiftKey ? inicio.value ?? enRango(antes) : null
    sobre.value = enRango(antes + paso)
  } else if (e.key === 'Enter' && sobre.value !== null) {
    inicio.value ??= sobre.value
    soltar()
  } else if (e.key === 'Escape') {
    if (sobre.value === null) todosLosDias()
    cancelar()
  } else return
  e.preventDefault()
}
</script>

<template>
  <section class="por-dia" :class="panel.color">
    <header>
      <div><h2>{{ panel.titulo }}</h2><p v-if="panel.ayuda">{{ panel.ayuda }}</p></div>
      <span>{{ mayuscula(mes(seleccion.mes)) }}</span><span v-if="panel.mes_anterior" class="antes">{{ mayuscula(panel.mes_anterior) }}</span>
    </header>
    <div class="marco">
      <div class="escala" aria-hidden="true"><span>{{ miles(maximo) }}</span><span>{{ maximo % 2 ? '' : miles(maximo / 2) }}</span><span>0</span></div>
      <div ref="caja" class="grafico" tabindex="0" role="application" aria-roledescription="gráfico" :aria-label="descripcion"
        @pointerdown="empezar" @pointermove="sobre = diaEn($event)" @pointerup="soltar" @pointercancel="cancelar" @pointerleave="salir" @keydown="teclear" @blur="cancelar">
        <div v-for="{ d, n, antes } in dias" :key="d" class="columna" :style="{ '--n': d }" :class="{ fuera: !visible(d), senalado: d === sobre, marcado: marcado(d) }">
          <u v-if="antes !== null" :style="alto(antes)" /><i :style="alto(n)" />
        </div>
        <div v-if="senalado" class="globo" :style="{ left: izquierda }" aria-live="polite">
          <b>{{ miles(senalado.n) }}</b>{{ senalado.d }} de {{ mes(seleccion.mes) }}
          <em v-if="senalado.antes !== null">{{ miles(senalado.antes) }} el {{ senalado.d }} de {{ panel.mes_anterior }}</em>
        </div>
      </div>
      <div class="dias" aria-hidden="true"><span v-for="{ d } in dias" :key="d" :class="{ fuera: !visible(d), salta: mesCompleto && (d - 1) % 5 }">{{ d }}</span></div>
      <p aria-hidden="true">Día del mes</p>
    </div>
  </section>
</template>
