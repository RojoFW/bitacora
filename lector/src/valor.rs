//! Los datos de un evento, sacados del JSON sin interpretar lo que no hace falta.
use serde::Deserialize;
use serde::de::{Deserializer, IgnoredAny, MapAccess, Visitor};
use serde_json::value::RawValue;
use std::borrow::Cow;
use std::fmt;

/// Texto o número listo para guardar.
#[derive(Clone, Debug, PartialEq)]
pub enum Dato {
    Texto(String),
    Numero(String),
    Logico(bool),
}

impl Dato {
    /// Como lo ven las expresiones de las reglas.
    pub fn como_texto(&self) -> &str {
        match self {
            Dato::Texto(t) | Dato::Numero(t) => t,
            Dato::Logico(true) => "True",
            Dato::Logico(false) => "False",
        }
    }

    pub fn escribir(&self, salida: &mut Vec<u8>) {
        match self {
            // Escribir en memoria no falla
            Dato::Texto(t) => serde_json::to_writer(salida, t).expect("texto"),
            Dato::Numero(n) => salida.extend_from_slice(n.as_bytes()),
            Dato::Logico(b) => salida.extend_from_slice(if *b { b"true" } else { b"false" }),
        }
    }
}

/// None si no hay dato: vacío, «-», un objeto o un número que no cabe.
pub fn limpio(valor: &RawValue, max_texto: usize) -> Option<Dato> {
    match valor.get().as_bytes()[0] {
        b'"' => limpio_texto(&texto(valor), max_texto),
        b'[' => limpio_texto(&lista(valor)?.into_iter().filter_map(texto_de).collect::<Vec<_>>().join(", "), max_texto),
        b't' => Some(Dato::Logico(true)),
        b'f' => Some(Dato::Logico(false)),
        b'{' | b'n' => None,
        _ => numero(valor.get()).map(Dato::Numero),
    }
}

pub fn limpio_texto(t: &str, max_texto: usize) -> Option<Dato> {
    if t.is_empty() || t == "-" {
        return None;
    }
    // Los bytes son al menos tantos como los caracteres
    let cabe = t.len() <= max_texto && !t.contains('\0');
    Some(Dato::Texto(if cabe { t.to_owned() } else { t.chars().filter(|c| *c != '\0').take(max_texto).collect() }))
}

/// Solo textos, números y lógicos.
pub fn texto_de(valor: &RawValue) -> Option<Cow<'_, str>> {
    match valor.get().as_bytes()[0] {
        b'"' => Some(texto(valor)),
        b't' => Some("True".into()),
        b'f' => Some("False".into()),
        b'{' | b'[' | b'n' => None,
        _ => numero(valor.get()).map(Cow::from),
    }
}

pub fn lista(valor: &RawValue) -> Option<Vec<&RawValue>> {
    serde_json::from_str(valor.get()).ok()
}

/// JSON permite escribir medio carácter (\ud800) y un texto no puede guardarlo: se cambia por «?».
fn texto(valor: &RawValue) -> Cow<'_, str> {
    let crudo = valor.get();
    let dentro = &crudo[1..crudo.len() - 1];
    if !dentro.contains('\\') {
        return dentro.into();
    }
    let entero = |t: &str| serde_json::from_str::<String>(t);
    entero(crudo).or_else(|_| entero(&sin_mitades(crudo))).unwrap_or_default().into()
}

fn sin_mitades(crudo: &str) -> String {
    let codigo = |p: usize| u16::from_str_radix(crudo.get(p..p + 6)?.strip_prefix("\\u")?, 16).ok();
    let mut limpio = String::with_capacity(crudo.len());
    let mut p = 0;
    while let Some(c) = crudo[p..].chars().next() {
        let largo = match codigo(p) {
            Some(0xD800..=0xDBFF) if matches!(codigo(p + 6), Some(0xDC00..=0xDFFF)) => 12,
            Some(0xD800..=0xDFFF) => {
                limpio.push('?');
                p += 6;
                continue;
            }
            _ if c == '\\' => 2, // así «\\ud800» no se confunde con un código
            _ => c.len_utf8(),
        };
        limpio.push_str(&crudo[p..p + largo]);
        p += largo;
    }
    limpio
}

/// Un entero, con todas sus cifras. Un decimal, con las mínimas que lo distinguen. None si es infinito.
fn numero(t: &str) -> Option<String> {
    if !t.contains(['.', 'e', 'E']) {
        return Some(if t == "-0" { "0" } else { t }.to_owned());
    }
    t.parse::<f64>().ok().filter(|x| x.is_finite()).map(decimal)
}

fn decimal(x: f64) -> String {
    let cientifico = format!("{x:e}");
    let (mantisa, exponente) = cientifico.split_once('e').expect("siempre lleva exponente");
    let e: i32 = exponente.parse().expect("exponente");
    if (-4..16).contains(&e) {
        let t = x.to_string();
        return if t.contains('.') { t } else { t + ".0" };
    }
    format!("{mantisa}e{}{:02}", if e < 0 { '-' } else { '+' }, e.abs())
}

/// Los datos de un objeto cuyo nombre interesa. Si uno se repite, vale el último.
pub fn objeto<'a>(json: &'a [u8], interesa: impl Fn(&str) -> bool) -> Option<Vec<(Cow<'a, str>, &'a RawValue)>> {
    struct Seleccion<F>(F);

    impl<'a, F: Fn(&str) -> bool> Visitor<'a> for Seleccion<F> {
        type Value = Vec<(Cow<'a, str>, &'a RawValue)>;

        fn expecting(&self, f: &mut fmt::Formatter) -> fmt::Result {
            f.write_str("un objeto")
        }

        fn visit_map<M: MapAccess<'a>>(self, mut mapa: M) -> Result<Self::Value, M::Error> {
            let mut datos: Self::Value = Vec::new();
            while let Some(Nombre(nombre)) = mapa.next_key()? {
                if !(self.0)(&nombre) {
                    mapa.next_value::<IgnoredAny>()?;
                    continue;
                }
                let valor = mapa.next_value()?;
                match datos.iter_mut().find(|(n, _)| *n == nombre) {
                    Some(anterior) => anterior.1 = valor,
                    None => datos.push((nombre, valor)),
                }
            }
            Ok(datos)
        }
    }

    #[derive(Deserialize)]
    struct Nombre<'a>(#[serde(borrow)] Cow<'a, str>);

    let mut lector = serde_json::Deserializer::from_slice(json);
    let datos = lector.deserialize_map(Seleccion(interesa)).ok()?;
    lector.end().ok()?;
    Some(datos)
}

#[cfg(test)]
mod pruebas {
    use super::*;

    fn de(json: &str) -> Option<Dato> {
        limpio(serde_json::from_str(json).unwrap(), 5)
    }

    #[test]
    fn numeros() {
        let casos = [("1", "1"), ("-0", "0"), ("1.10", "1.1"), ("1e5", "100000.0"), ("1e16", "1e+16"), ("0.00001", "1e-05"), ("-0.0", "-0.0"),
                     ("12345678901234567890123", "12345678901234567890123"), ("0.0001", "0.0001"), ("1.5e300", "1.5e+300")];
        for (json, espera) in casos {
            assert_eq!(de(json), Some(Dato::Numero(espera.to_owned())), "{json}");
        }
        assert_eq!(de("1e999"), None);
    }

    #[test]
    fn textos_y_listas() {
        let t = |x: &str| Some(Dato::Texto(x.to_owned()));
        assert_eq!((de("\"\""), de("\"-\""), de("{}"), de("[]"), de("null")), (None, None, None, None, None));
        assert_eq!(de("\"ñandúes\""), t("ñandú"));
        assert_eq!(de("\"a\\u0000b\""), t("ab"));
        assert_eq!(de("[1, \"b\", null, {}]"), t("1, b"));
    }

    #[test]
    fn medios_caracteres() {
        let casos = [("\"\\ud800x\"", "?x"), ("\"\\ud83d\\ude00\"", "😀"), ("\"\\udc00\\ud800\"", "??"), ("\"\\\\ud8\"", "\\ud8"), ("\"\\ud800\\n\"", "?\n")];
        for (json, espera) in casos {
            assert_eq!(de(json), Some(Dato::Texto(espera.to_owned())), "{json}");
        }
    }

    #[test]
    fn si_un_dato_se_repite_vale_el_ultimo() {
        let datos = objeto(br#"{"a": 1, "b": {"x": [}"#, |_| true);
        assert!(datos.is_none());
        let datos = objeto(br#"{"a": 1, "b": 2, "a": 3}"#, |n| n == "a").unwrap();
        assert_eq!(datos.iter().map(|(n, v)| (n.as_ref(), v.get())).collect::<Vec<_>>(), [("a", "3")]);
    }
}
