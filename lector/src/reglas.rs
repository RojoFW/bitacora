//! Lo que dice lector.yaml: de dónde sale cada campo y qué se añade.
use fancy_regex::Regex;
use serde::Deserialize;
use serde_json::Value;
use serde_json::value::RawValue;
use std::collections::HashMap;

use crate::fecha::{Calendario, Mes};
use crate::valor::{Dato, limpio, limpio_texto, lista, objeto, texto_de};

/// Lo que manda el portal por la entrada estándar.
#[derive(Deserialize)]
pub struct Encargo {
    zona: String,
    actual: Mes,
    fecha: String,
    /// Todos los campos; los auxiliares solo sirven a las reglas y no se guardan.
    campos: Vec<String>,
    auxiliares: Vec<String>,
    requeridos: Vec<String>,
    patrones: Vec<String>,
    extraer: Vec<(String, Vec<String>)>,
    reglas: Vec<(Vec<(String, String)>, Vec<(String, Value)>)>,
    /// Con qué nombre se guarda la fecha.
    guardar_fecha: String,
    max_texto: usize,
    pub max_linea: usize,
    /// Bytes, ya descomprimidos.
    pub maximo: u64,
    /// Si las primeras líneas son malas y ninguna vale, no es este formato.
    pub malas_al_empezar: u64,
}

/// Un punto de las rutas de extraer: qué campos se sacan de ahí y por dónde se sigue.
#[derive(Default)]
struct Nodo {
    /// (campo, orden): entre las rutas de un campo vale la primera con dato.
    campos: Vec<(usize, usize)>,
    hijos: HashMap<String, Nodo>,
}

struct Patron {
    expresion: Regex,
    /// (grupo, campo)
    grupos: Vec<(usize, usize)>,
}

struct Regla {
    si: Vec<(usize, Regex)>,
    poner: Vec<(usize, Dato)>,
}

pub struct Lector {
    calendario: Calendario,
    fecha: String,
    campo_fecha: Option<usize>,
    /// El nombre de cada campo ya escrito en JSON. None: no se guarda.
    claves: Vec<Option<Vec<u8>>>,
    clave_fecha: Vec<u8>,
    requeridos: Vec<Option<usize>>,
    patrones: Vec<Patron>,
    /// De cada línea solo se interpreta lo que está aquí.
    rutas: Nodo,
    reglas: Vec<Regla>,
    max_texto: usize,
    evento: Vec<Option<Dato>>,
    elegido: Vec<usize>, // el orden de la ruta de donde salió cada campo
    /// Cuántas líneas ha reconocido cada patrón.
    pub usos: Vec<u64>,
}

/// Tiene que cumplirse entera.
fn expresion(texto: &str) -> Result<Regex, String> {
    Regex::new(&format!(r"\A(?:{texto})\z")).map_err(|e| format!("{texto}: {e}"))
}

impl Lector {
    pub fn nuevo(e: Encargo) -> Result<Self, String> {
        let campo = |nombre: &str| e.campos.iter().position(|c| c == nombre);
        let clave = |nombre: &str| format!("{}:", Value::from(nombre)).into_bytes();
        let patrones = e.patrones.iter().map(|p| {
            let expresion = expresion(p)?;
            let grupos = expresion.capture_names().enumerate().filter_map(|(n, g)| Some((n, campo(g?)?))).collect();
            Ok(Patron { expresion, grupos })
        }).collect::<Result<Vec<_>, String>>()?;
        let mut rutas = Nodo::default();
        for (nombre, posibles) in &e.extraer {
            let campo = campo(nombre).ok_or_else(|| format!("campo desconocido: {nombre}"))?;
            for (orden, ruta) in posibles.iter().enumerate() {
                let nodo = ruta.split('.').fold(&mut rutas, |n, parte| n.hijos.entry(parte.to_owned()).or_default());
                nodo.campos.push((campo, orden));
            }
        }
        let reglas = e.reglas.iter().map(|(si, poner)| Ok(Regla {
            // Un campo que nadie saca no se cumple nunca
            si: si.iter().map(|(c, x)| Ok((campo(c).unwrap_or(usize::MAX), expresion(x)?))).collect::<Result<_, String>>()?,
            poner: poner.iter().filter_map(|(c, v)| Some((campo(c)?, Dato::Texto(v.as_str().map_or_else(|| v.to_string(), str::to_owned))))).collect(),
        })).collect::<Result<Vec<_>, String>>()?;
        Ok(Self {
            calendario: Calendario::nuevo(&e.zona, e.actual)?,
            campo_fecha: campo(&e.fecha),
            claves: e.campos.iter().map(|c| (!e.auxiliares.contains(c)).then(|| clave(c))).collect(),
            clave_fecha: clave(&e.guardar_fecha),
            requeridos: e.requeridos.iter().map(|c| campo(c)).collect(),
            usos: vec![0; patrones.len()],
            evento: vec![None; e.campos.len()],
            elegido: vec![usize::MAX; e.campos.len()],
            max_texto: e.max_texto,
            fecha: e.fecha,
            patrones,
            rutas,
            reglas,
        })
    }

    /// Añade el evento a la salida y devuelve su mes. Si la línea no vale, el motivo.
    pub fn leer(&mut self, linea: &[u8], salida: &mut Vec<u8>) -> Result<Mes, &'static str> {
        self.evento.fill(None);
        let micros = if self.patrones.is_empty() { self.de_json(linea) } else { self.de_texto(linea) }?;
        self.aplicar_reglas();
        if self.requeridos.iter().any(|c| c.is_none_or(|c| self.evento[c].is_none())) {
            return Err("faltan campos");
        }
        let mes = self.calendario.mes(micros).ok_or("fecha fuera del calendario")?;
        salida.push(b'{');
        salida.extend_from_slice(&self.clave_fecha);
        salida.extend_from_slice(micros.to_string().as_bytes());
        for (clave, dato) in self.claves.iter().zip(&self.evento) {
            if let (Some(clave), Some(dato)) = (clave, dato) {
                salida.push(b',');
                salida.extend_from_slice(clave);
                dato.escribir(salida);
            }
        }
        salida.extend_from_slice(b"}\n");
        Ok(mes)
    }

    fn de_texto(&mut self, linea: &[u8]) -> Result<i64, &'static str> {
        let texto = String::from_utf8_lossy(linea);
        for (n, patron) in self.patrones.iter().enumerate() {
            // Un patrón que se eterniza con una línea retorcida cuenta como que no la reconoce
            let Ok(Some(grupos)) = patron.expresion.captures(texto.as_ref()) else { continue };
            for (grupo, campo) in &patron.grupos {
                self.evento[*campo] = grupos.get(*grupo).and_then(|g| limpio_texto(g.as_str(), self.max_texto));
            }
            self.usos[n] += 1;
            let fecha = self.campo_fecha.and_then(|c| self.evento[c].as_ref()).ok_or("falta la fecha")?;
            return self.calendario.leer(fecha.como_texto());
        }
        Err("no coincide con ningún patrón")
    }

    fn de_json(&mut self, linea: &[u8]) -> Result<i64, &'static str> {
        let linea = linea.strip_prefix(b"\xef\xbb\xbf").unwrap_or(linea); // marca que añaden algunos editores
        let datos = objeto(linea, |n| n == self.fecha || self.rutas.hijos.contains_key(n)).ok_or("no es un objeto JSON")?;
        let (_, fecha) = datos.iter().find(|(n, _)| *n == self.fecha).ok_or("falta la fecha")?;
        let micros = self.calendario.leer(&texto_de(fecha).ok_or("fecha no reconocida")?)?;
        for (nombre, valor) in &datos {
            if let Some(nodo) = self.rutas.hijos.get(nombre.as_ref()) {
                extraer(nodo, valor, self.max_texto, &mut self.evento, &mut self.elegido);
            }
        }
        Ok(micros)
    }

    fn aplicar_reglas(&mut self) {
        for regla in &self.reglas {
            let cumple = regla.si.iter().all(|(campo, x)| {
                self.evento.get(*campo).and_then(Option::as_ref).is_some_and(|d| x.is_match(d.como_texto()).unwrap_or(false))
            });
            if cumple {
                for (campo, dato) in &regla.poner {
                    self.evento[*campo] = Some(dato.clone());
                }
            }
        }
    }
}

fn extraer(nodo: &Nodo, valor: &RawValue, max_texto: usize, evento: &mut [Option<Dato>], elegido: &mut [usize]) {
    for &(campo, orden) in &nodo.campos {
        if evento[campo].is_some() && elegido[campo] < orden {
            continue; // ya hay uno preferente
        }
        if let Some(dato) = limpio(valor, max_texto) {
            evento[campo] = Some(dato);
            elegido[campo] = orden;
        }
    }
    if nodo.hijos.is_empty() {
        return;
    }
    let json = valor.get().as_bytes();
    if json[0] == b'{' {
        for (nombre, valor) in objeto(json, |n| nodo.hijos.contains_key(n)).unwrap_or_default() {
            extraer(&nodo.hijos[nombre.as_ref()], valor, max_texto, evento, elegido);
        }
    } else if json[0] == b'[' {
        let partes = lista(valor).unwrap_or_default();
        for (nombre, hijo) in &nodo.hijos {
            if let Some(valor) = nombre.parse::<usize>().ok().and_then(|n| partes.get(n)) {
                extraer(hijo, valor, max_texto, evento, elegido);
            }
        }
    }
}
