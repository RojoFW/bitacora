// Los logs guardan nombres técnicos. Aquí se separa lo que se lee de lo que explica qué es.

// Los grupos de reglas de Emerging Threats, que Suricata usa por defecto: «ET SCAN Potential SSH Scan»
const GRUPOS = {
  ADWARE_PUP: 'Programa no deseado', ATTACK_RESPONSE: 'Posible ataque logrado', CINS: 'Dirección con mala reputación',
  COINMINER: 'Minado de criptomonedas', COMPROMISED: 'Dirección con mala reputación', CURRENT_EVENTS: 'Campaña de ataque reciente',
  DNS: 'Consulta de nombres sospechosa', DOS: 'Intento de saturar un servicio', DROP: 'Dirección con mala reputación',
  EXPLOIT: 'Intento de aprovechar un fallo', EXPLOIT_KIT: 'Intento de aprovechar un fallo', HUNTING: 'Actividad por revisar',
  INFO: 'Actividad informativa', MALWARE: 'Programa malicioso', MOBILE_MALWARE: 'Programa malicioso en un móvil',
  P2P: 'Intercambio de archivos', PHISHING: 'Engaño para robar datos', POLICY: 'Posible uso no permitido', SCAN: 'Exploración de la red',
  SQL: 'Ataque a una base de datos', TOR: 'Uso de la red Tor', TROJAN: 'Programa malicioso', USER_AGENTS: 'Programa sospechoso',
  WEB_CLIENT: 'Ataque a un navegador', WEB_SERVER: 'Ataque a un servidor web', WEB_SPECIFIC_APPS: 'Ataque a una aplicación web',
}

function firma(texto) {
  const [, grupo, resto] = /^(?:ET|ETPRO)\s+([A-Z0-9_]+)\s+(.+)$/.exec(texto) ?? []
  if (GRUPOS[grupo]) return { nombre: resto, detalle: GRUPOS[grupo] }
  const propia = /^SURICATA\s+(.+)$/.exec(texto)
  return propia ? { nombre: propia[1], detalle: 'Tráfico fuera de lo normal' } : { nombre: texto, detalle: '' }
}

const INTERNA = /^(10\.|127\.|169\.254\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.|::1$|f[cd][0-9a-f]{2}:|fe[89ab][0-9a-f]:)/i
const direccion = (ip) => ({ nombre: ip, detalle: INTERNA.test(ip) ? 'Equipo de la red interna' : 'Dirección externa' })

/** { nombre, detalle }; «detalle» queda vacío si no se sabe con seguridad qué es. */
export function describir(campo, valor, nombres = {}) {
  if (nombres[valor]) return { nombre: nombres[valor], detalle: '' }
  if (campo === 'firma') return firma(valor)
  return campo?.startsWith('ip_') ? direccion(valor) : { nombre: valor, detalle: '' }
}
