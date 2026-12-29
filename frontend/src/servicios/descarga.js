/** Guarda una respuesta como archivo, con el nombre que indica el servidor. */
export async function descargar(respuesta) {
  const url = URL.createObjectURL(await respuesta.blob())
  const enlace = document.createElement('a')
  enlace.href = url
  enlace.download = respuesta.headers.get('Content-Disposition').match(/filename="(.+?)"/)[1]
  enlace.click()
  setTimeout(() => URL.revokeObjectURL(url), 60000)
}
