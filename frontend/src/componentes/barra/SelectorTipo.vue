<script setup>
import { ref } from 'vue'
import { tipos } from '../../estado/portal'
import { elegirTipo, seleccion } from '../../estado/seleccion'
import Menu from '../comunes/Menu.vue'

const menu = ref(null)
function elegir(id) {
  elegirTipo(id)
  menu.value.cerrar()
}
</script>

<template>
  <Menu id="m-tipo" ref="menu" class="b-tipo">
    <template #boton><span>{{ tipos.find((t) => t.id === seleccion.tipo)?.nombre }}</span></template>
    <button v-for="t in tipos" :key="t.id" type="button" :aria-current="t.id === seleccion.tipo" @click="elegir(t.id)">{{ t.nombre }}</button>
  </Menu>
</template>
