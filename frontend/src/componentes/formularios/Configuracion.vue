<script setup>
// Lo que hay y cómo está, en filas iguales. Cada una abre su ventana con solo sus campos.
import { computed, onMounted, ref } from 'vue'
import { buscarInstitucion, portal } from '../../estado/portal'
import { listarProgramados } from '../../estado/programados'
import { sesion } from '../../estado/sesion'
import { miTelegram } from '../../estado/telegram'
import { fechaDia } from '../../utiles/formato'
import FilaDeAjuste from '../comunes/FilaDeAjuste.vue'
import Modal from '../comunes/Modal.vue'
import Resumen from '../comunes/Resumen.vue'
import FormClave from './FormClave.vue'
import FormPlazo from './FormPlazo.vue'
import FormTelegram from './FormTelegram.vue'
import ProgramadoDetalle from './ProgramadoDetalle.vue'
import ProgramadoNuevo from './ProgramadoNuevo.vue'
import { usarEnvio } from './envio'

defineOptions({ inheritAttrs: false })
const conInformes = portal.datos.envio_de_informes
const conTelegram = portal.datos.telegram
const cuenta = ref(null)
const personas = ref([])
const envios = ref([])
const abierta = ref('') // plazo, alta, envio, telegram, clave
const idEnvio = ref(null)

const carga = usarEnvio(async () => {
  if (conTelegram) cuenta.value = await miTelegram()
  if (!conInformes) return
  const r = await listarProgramados()
  personas.value = r.personas
  envios.value = r.programados.map((p) => ({
    ...p,
    informe: p.institucion === null ? 'Todas las instituciones' : buscarInstitucion(p.institucion)?.nombre,
    destino: p.correo ?? `@${r.personas.find((x) => x.id === p.usuario)?.telegram.alias}`,
    cuando: p.proximo > portal.datos.hoy ? fechaDia(p.proximo) : 'Pendiente',
  }))
})
onMounted(carga.enviar)

const VENTANAS = {
  plazo: { titulo: 'Plazo de entrega', icono: 'calendario', contenido: FormPlazo },
  alta: { titulo: 'Programar envío', icono: 'sobre', contenido: ProgramadoNuevo, datos: () => ({ personas: personas.value }) },
  envio: { titulo: 'Envío de informe', icono: 'sobre', contenido: ProgramadoDetalle, datos: () => ({ envio: envios.value.find((p) => p.id === idEnvio.value) }) },
  telegram: { titulo: 'Tu Telegram', icono: 'avion', contenido: FormTelegram, datos: () => ({ cuenta: cuenta.value }) },
  clave: { titulo: 'Cambiar contraseña', icono: 'candado', contenido: FormClave },
}
const ventana = computed(() => VENTANAS[abierta.value])
const estadoDeTelegram = computed(() => {
  if (!cuenta.value) return 'Sin asociar'
  return `@${cuenta.value.alias}${cuenta.value.activo ? '' : ', sin activar'}`
})

let origen
function abrir(nombre, id = null) {
  origen = document.activeElement
  idEnvio.value = id
  abierta.value = nombre
}
const cerrar = () => (abierta.value = '')
async function hecho() {
  cerrar()
  await carga.enviar()
}
const devolver = () => origen?.isConnected && origen.focus()
</script>

<template>
  <Resumen nota="Administrador" :titulo="sesion.perfil.usuario" />
  <p v-if="carga.error" class="error" role="alert">{{ carga.error }}</p>
  <section class="ajustes">
    <h3>Entregas</h3>
    <FilaDeAjuste icono="calendario" nombre="Plazo de entrega" :valor="`Hasta el día ${portal.datos.plazo} del mes siguiente`" @click="abrir('plazo')" />
  </section>
  <section v-if="conInformes" class="ajustes">
    <h3>Informes automáticos</h3>
    <FilaDeAjuste v-for="p in envios" :key="p.id" :icono="p.correo ? 'sobre' : 'avion'" :nombre="p.destino" :valor="`${p.informe}, cada día ${p.dia}`" :fallo="p.fallo" @click="abrir('envio', p.id)" />
    <FilaDeAjuste class="agrega" icono="mas" nombre="Programar envío" @click="abrir('alta')" />
  </section>
  <section class="ajustes">
    <h3>Tu cuenta</h3>
    <FilaDeAjuste v-if="conTelegram" icono="avion" nombre="Telegram" :valor="estadoDeTelegram" @click="abrir('telegram')" />
    <FilaDeAjuste icono="candado" nombre="Contraseña" @click="abrir('clave')" />
  </section>
  <Teleport to="body">
    <Transition name="panel" @after-leave="devolver">
      <Modal v-if="ventana" :key="abierta" :titulo="ventana.titulo" :icono="ventana.icono" @cerrar="cerrar">
        <component :is="ventana.contenido" v-bind="ventana.datos?.()" @listo="hecho" @cancelar="cerrar" @recargar="carga.enviar()" />
      </Modal>
    </Transition>
  </Teleport>
</template>
