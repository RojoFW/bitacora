//! Fechas de los logs, en microsegundos desde 1970: ISO con zona horaria, segundos desde 1970 o syslog.
use jiff::{Timestamp, civil, tz::TimeZone};

const MESES: [&str; 12] = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const SIN_ZONA: &str = "sin zona horaria no se sabe a qué día pertenece";
const NO_VALIDA: &str = "fecha no reconocida";
const DIA: i64 = 86_400;

/// (año, mes)
pub type Mes = (i16, i8);

pub struct Calendario {
    zona: TimeZone,
    /// Solo sirve para las fechas que no traen año.
    actual: Mes,
    /// Los eventos llegan seguidos: casi siempre es el mes del anterior.
    ultimo: Option<(i64, i64, Mes)>,
}

impl Calendario {
    pub fn nuevo(zona: &str, actual: Mes) -> Result<Self, String> {
        let zona = TimeZone::get(zona).map_err(|e| e.to_string())?;
        Ok(Self { zona, actual, ultimo: None })
    }

    pub fn leer(&self, texto: &str) -> Result<i64, &'static str> {
        let t = texto.as_bytes();
        if t.get(4) != Some(&b'-') && es_segundos(t) {
            return segundos(texto).ok_or(NO_VALIDA);
        }
        if let Some(local) = self.syslog(t)? {
            return Ok(self.zona.to_timestamp(local).map_err(|_| NO_VALIDA)?.as_microsecond());
        }
        iso(texto)
    }

    /// En la zona del portal. None si queda fuera del calendario.
    pub fn mes(&mut self, micros: i64) -> Option<Mes> {
        if let Some((desde, hasta, mes)) = self.ultimo && (desde..hasta).contains(&micros) {
            return Some(mes);
        }
        let dia = self.zona.to_datetime(Timestamp::from_microsecond(micros).ok()?).date();
        let limite = |d: civil::Date| self.zona.to_timestamp(d.to_datetime(civil::Time::midnight())).ok().map(|t| t.as_microsecond());
        let mes = (dia.year(), dia.month());
        if mes.0 < 1 {
            return None;
        }
        if let (Some(desde), Some(hasta)) = (limite(dia.first_of_month()), dia.last_of_month().tomorrow().ok().and_then(limite)) {
            self.ultimo = Some((desde, hasta, mes));
        }
        Some(mes)
    }

    /// «Nov  3 10:00:00», sin año y en la hora del portal. None si no tiene esa forma.
    fn syslog(&self, t: &[u8]) -> Result<Option<civil::DateTime>, &'static str> {
        if t.len() < 14 || !t[0].is_ascii_uppercase() || !t[1..3].iter().all(u8::is_ascii_lowercase) || t[3] != b' ' {
            return Ok(None);
        }
        let resto = t[3..].trim_ascii_start();
        let Some(corte) = resto.iter().position(|c| *c == b' ') else { return Ok(None) };
        let (dia, hora) = (&resto[..corte], &resto[corte + 1..]);
        if !t[3..t.len() - resto.len()].iter().all(|c| *c == b' ') || dia.len() > 2 || hora.len() != 8 || hora[2] != b':' || hora[5] != b':' {
            return Ok(None);
        }
        let (Some(d), Some(h), Some(m), Some(s)) = (cifras(dia), cifras(&hora[..2]), cifras(&hora[3..5]), cifras(&hora[6..])) else { return Ok(None) };
        let mes = MESES.iter().position(|x| x.as_bytes() == &t[..3]).ok_or(NO_VALIDA)? as i8 + 1;
        // Un log no trae fechas futuras: en enero, «Dec 31» es del año anterior
        let anio = if mes <= self.actual.1 { self.actual.0 } else { self.actual.0 - 1 };
        civil::DateTime::new(anio, mes, d as i8, h as i8, m as i8, s as i8, 0).map(Some).map_err(|_| NO_VALIDA)
    }
}

fn cifras(t: &[u8]) -> Option<i64> {
    (!t.is_empty() && t.len() < 10 && t.iter().all(u8::is_ascii_digit)).then(|| t.iter().fold(0, |n, c| n * 10 + i64::from(c - b'0')))
}

fn es_segundos(t: &[u8]) -> bool {
    let entero = t.iter().take_while(|c| c.is_ascii_digit()).count();
    let decimales = &t[entero..];
    (9..=11).contains(&entero) && (decimales.is_empty() || (decimales.len() > 1 && decimales[0] == b'.' && decimales[1..].iter().all(u8::is_ascii_digit)))
}

fn segundos(texto: &str) -> Option<i64> {
    let x: f64 = texto.parse().ok()?;
    Some(x.trunc() as i64 * 1_000_000 + (x.fract() * 1e6).round_ties_even() as i64)
}

/// AAAA-MM-DD o AAAAMMDD, un separador, la hora y la zona: «Z» o ±HH[:MM[:SS]], con o sin un espacio delante.
fn iso(texto: &str) -> Result<i64, &'static str> {
    let corte = if texto.as_bytes().get(4) == Some(&b'-') { 10 } else { 8 };
    let (dia, resto) = texto.split_at_checked(corte).ok_or(NO_VALIDA)?;
    let d = dia.as_bytes();
    let partes = if corte == 10 { (d[7] == b'-').then(|| (cifras(&d[..4]), cifras(&d[5..7]), cifras(&d[8..]))) } else { Some((cifras(&d[..4]), cifras(&d[4..6]), cifras(&d[6..]))) };
    let Some((Some(anio @ 1..), Some(mes), Some(dia))) = partes else { return Err(NO_VALIDA) };
    let fecha = civil::Date::new(anio as i16, mes as i8, dia as i8).map_err(|_| NO_VALIDA)?;
    let mut letras = resto.chars();
    if letras.next().is_none() {
        return Err(SIN_ZONA);
    }
    let tiempo = letras.as_str().as_bytes();
    let zona = ["-", "+", "Z"].iter().find_map(|s| tiempo.iter().position(|c| *c == s.as_bytes()[0]));
    let hora = &tiempo[..zona.unwrap_or(tiempo.len())];
    let hora = reloj(hora.strip_suffix(b" ").unwrap_or(hora)).ok_or(NO_VALIDA)?;
    let zona = zona.ok_or(SIN_ZONA)?;
    let desfase = if tiempo[zona] == b'Z' {
        (zona + 1 == tiempo.len()).then_some(0)
    } else {
        reloj(&tiempo[zona + 1..]).filter(|x| *x < DIA * 1_000_000).map(|x| if tiempo[zona] == b'-' { -x } else { x })
    }
    .ok_or(NO_VALIDA)?;
    let medianoche = TimeZone::UTC.to_timestamp(fecha.to_datetime(civil::Time::midnight())).map_err(|_| NO_VALIDA)?.as_microsecond();
    Ok(medianoche + hora - desfase)
}

/// HH[:MM[:SS[.ffffff]]], con o sin los dos puntos, en microsegundos. 24:00 es el final del día.
fn reloj(t: &[u8]) -> Option<i64> {
    let (t, micros) = match t.iter().position(|c| *c == b'.' || *c == b',') {
        Some(p) => (&t[..p], decimales(&t[p + 1..])?),
        None => (t, None),
    };
    let ancho = if t.get(2) == Some(&b':') { 3 } else { 2 };
    let mut partes = [0; 3];
    let mut cuantas = 0;
    let mut p = 0;
    while p < t.len() {
        if cuantas == 3 || (cuantas > 0 && ancho == 3 && t[p - 1] != b':') {
            return None;
        }
        partes[cuantas] = cifras(t.get(p..p + 2)?)?;
        cuantas += 1;
        p += ancho;
    }
    let completa = cuantas > 0 && p == t.len() + ancho - 2 && (micros.is_none() || cuantas == 3);
    let [h, m, s] = partes;
    let micros = micros.unwrap_or(0);
    let cabe = m < 60 && s < 60 && (h < 24 || (h == 24 && m + s + micros == 0));
    (completa && cabe).then_some(((h * 60 + m) * 60 + s) * 1_000_000 + micros)
}

fn decimales(t: &[u8]) -> Option<Option<i64>> {
    if t.is_empty() || !t.iter().all(u8::is_ascii_digit) {
        return None;
    }
    let n = t.len().min(6);
    Some(Some(cifras(&t[..n])? * 10_i64.pow(6 - n as u32)))
}

#[cfg(test)]
mod pruebas {
    use super::*;

    fn leer(texto: &str) -> Result<i64, &'static str> {
        Calendario::nuevo("America/Havana", (2026, 11)).unwrap().leer(texto)
    }

    #[test]
    fn formatos() {
        let diez = 1_793_718_000_000_000; // 3 de noviembre de 2026 a las 10:00 en La Habana
        for t in ["Nov  3 10:00:00", "2026-11-03T10:00:00-0500", "2026-11-03T15:00:00Z", "2026-11-03 15:00:00.000000+00:00", "2026-11-03 10:00:00 -0500", "20261103T100000-05", "1793718000", "1793718000.0"] {
            assert_eq!(leer(t), Ok(diez), "{t}");
        }
        assert_eq!(leer("2026-11-03T15:00:00.1234567Z"), Ok(diez + 123_456));
        assert_eq!(leer("2026-11-02T24:00Z"), leer("2026-11-03T00:00Z"));
    }

    #[test]
    fn rechazos() {
        for t in ["", "hola", "2026-11-03T10:00:00", "2026-13-03T10:00:00Z", "2026-02-30T10:00:00Z", "2026-11-03T25:00:00Z", "2026-11-03T10:0:00Z", "2026-11-03T10:00:00Z ",
                  "Xxx  3 10:00:00", "Feb 30 10:00:00", "12345678", "2026-11-03T10:00:00+24:00", "2026-11-03T10:00.5Z", "2026-11-03T10:00:00x-0500", "2026-11-03T10:00:00  Z", "0000-01-01T00:00:00Z"] {
            assert!(leer(t).is_err(), "{t}");
        }
    }

    #[test]
    fn el_mes_es_el_del_portal() {
        let mut c = Calendario::nuevo("America/Havana", (2026, 11)).unwrap();
        for (t, mes) in [("2026-11-01T02:00:00Z", (2026, 10)), ("2026-11-01T04:00:00Z", (2026, 11)), ("2026-12-01T04:59:59Z", (2026, 11)), ("2026-12-01T05:00:00Z", (2026, 12))] {
            let m = c.leer(t).unwrap();
            assert_eq!(c.mes(m), Some(mes), "{t}");
        }
    }
}
