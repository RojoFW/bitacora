<script setup>
// Lista de todos los usuarios; al pulsar uno se ve lo que se puede hacer con él. Todos los de una institución ven y hacen lo mismo.
import { computed, onMounted, ref } from 'vue'
import { instituciones } from '../../estado/portal'
import { agruparUsuarios, listarUsuarios } from '../../estado/usuarios'
import Icono from '../comunes/Icono.vue'
import Resumen from '../comunes/Resumen.vue'
import UsuarioDetalle from './UsuarioDetalle.vue'
import UsuarioNuevo from './UsuarioNuevo.vue'
import { usarEnvio } from './envio'
import { usarVistas } from './vistas'

defineOptions({ inheritAttrs: false })
const { vista, sentido, ir, enfocar } = usarVistas()
const usuarios = ref(null)
const texto = ref('')
const institucion = ref(null) // null: todas

const carga = usarEnvio(async () => (usuarios.value = await listarUsuarios()))
onMounted(carga.enviar)
const grupos = computed(() => agruparUsuarios(usuarios.value ?? [], instituciones.value, texto.value, institucion.value))
const elegido = computed(() => usuarios.value?.find((u) => u.id === vista.value.id))
const resultado = computed(() => grupos.value.flatMap((g) => g.usuarios.map((u) => u.id)).join()) // al cambiar, las filas vuelven a entrar
const cuantos = computed(() => grupos.value.reduce((n, g) => n + g.usuarios.length, 0))
const titulo = computed(() => (usuarios.value ? `${cuantos.value} ${cuantos.value === 1 ? 'usuario' : 'usuarios'}` : 'Cargando…'))

async function quitado() {
  texto.value = '' // lo buscado ha dejado de existir
  await carga.enviar()
  ir('lista')
}
</script>

<template>
  <Transition :name="sentido" mode="out-in" @enter="enfocar">
    <div v-if="vista.nombre === 'lista'" key="lista" class="vista">
      <Resumen :titulo="titulo" />
      <div class="filtro">
        <input v-model="texto" type="search" placeholder="Buscar usuario" aria-label="Buscar usuario" autocomplete="off" data-foco>
        <select v-model="institucion" aria-label="Institución">
          <option :value="null">Todas las instituciones</option>
          <option v-for="i in instituciones" :key="i.id" :value="i.id">{{ i.nombre }}</option>
        </select>
      </div>
      <p v-if="carga.error" class="error" role="alert">{{ carga.error }}</p>
      <div :key="resultado">
        <section v-for="g in grupos" :key="g.id" class="grupo">
          <h3>{{ g.nombre }}</h3>
          <button v-for="(u, n) in g.usuarios" :key="u.id" type="button" class="opcion" :style="{ '--n': n }" @click="ir('usuario', { id: u.id })">
            <span><b>{{ u.usuario }}</b><small v-if="!u.estrenado">Pendiente de cambiar la contraseña temporal</small></span><Icono nombre="sigue" />
          </button>
        </section>
        <p v-if="usuarios && !grupos.length" class="tenue vacio-lista">{{ instituciones.length ? 'Ningún usuario coincide.' : 'Crea antes una institución.' }}</p>
      </div>
      <div v-if="instituciones.length" class="pie"><button type="button" class="principal ancho" @click="ir('alta')">Agregar usuario</button></div>
    </div>
    <UsuarioNuevo v-else-if="vista.nombre === 'alta'" key="alta" :institucion="institucion" @volver="ir('lista')" />
    <UsuarioDetalle v-else-if="vista.nombre === 'usuario' && elegido" :key="elegido.id" :usuario="elegido" @volver="ir('lista')" @quitado="quitado" @recargar="carga.enviar()" />
  </Transition>
</template>
