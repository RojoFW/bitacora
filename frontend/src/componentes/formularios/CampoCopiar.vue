<script setup>
// Una contraseña que se copia sin necesidad de verla: quien esté delante de la pantalla no la lee.
import { nextTick, ref } from 'vue'
import Icono from '../comunes/Icono.vue'

const props = defineProps({ id: String, etiqueta: String, valor: String })
const campo = ref(null)
const visible = ref(false)
const copiado = ref(false)

async function copiar() {
  try {
    await navigator.clipboard.writeText(props.valor)
    copiado.value = true
  } catch { // sin permiso del navegador: se enseña y se selecciona, porque oculta no se puede copiar con el teclado
    visible.value = true
    await nextTick()
    campo.value.select()
  }
}
</script>

<template>
  <label :for="id">{{ etiqueta }}</label>
  <div class="campo-clave copiar">
    <input :id="id" ref="campo" :type="visible ? 'text' : 'password'" :value="valor" readonly autocomplete="off">
    <button type="button" class="ver" :title="visible ? 'Ocultar' : 'Ver'" :aria-label="`${visible ? 'Ocultar' : 'Ver'} contraseña`" :aria-pressed="visible" @click="visible = !visible">
      <Icono :nombre="visible ? 'ojo-tachado' : 'ojo'" />
    </button>
    <button type="button" :title="copiado ? 'Copiada' : 'Copiar'" :aria-label="`Copiar ${etiqueta.toLowerCase()}`" data-foco @click="copiar">
      <Transition name="texto" mode="out-in"><Icono :key="copiado" :nombre="copiado ? 'listo' : 'copiar'" /></Transition>
    </button>
  </div>
  <p class="importante" role="status">{{ copiado ? 'Copiada. No se volverá a mostrar.' : 'Cópiala ahora: no se volverá a mostrar.' }}</p>
</template>
