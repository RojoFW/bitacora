//! lector-logs ENTRADA SALIDA < encargo.json   convierte un archivo de logs, también .gz, en un evento JSON por línea
//! lector-logs --comprobar < encargo.json      solo mira que las reglas estén bien escritas
//! Escribe en la salida estándar el recuento. Lo usa el portal, en backend/app/infraestructura/lector.py.
mod fecha;
mod reglas;
mod valor;

use flate2::bufread::GzDecoder;
use serde::Serialize;
use std::collections::BTreeMap;
use std::fs::File;
use std::io::{self, BufRead, BufReader, BufWriter, Read, Write};

use reglas::{Encargo, Lector};

const TROZO: usize = 1 << 17;
const MAX_FALLOS: usize = 10_000;

#[derive(Default, Serialize)]
struct Recuento {
    buenas: u64,
    malas: u64,
    /// «AAAA-MM»: eventos
    meses: BTreeMap<String, u64>,
    patrones: Vec<u64>,
    /// (línea, motivo) de las primeras rechazadas
    fallos: Vec<(u64, &'static str)>,
    /// «dañado»: el .gz; «grande»: el contenido
    problema: Option<&'static str>,
}

/// Un .gz puede traer varias partes seguidas y ceros de relleno al final.
struct Partes<R: BufRead> {
    actual: Option<GzDecoder<R>>,
}

impl<R: BufRead> Read for Partes<R> {
    fn read(&mut self, destino: &mut [u8]) -> io::Result<usize> {
        while let Some(parte) = &mut self.actual {
            let n = parte.read(destino)?;
            if n > 0 || destino.is_empty() {
                return Ok(n);
            }
            let mut resto = self.actual.take().expect("hay una parte").into_inner();
            loop {
                let datos = resto.fill_buf()?;
                let ceros = datos.iter().take_while(|c| **c == 0).count();
                if datos.is_empty() {
                    return Ok(0);
                }
                let quedan = ceros < datos.len();
                resto.consume(ceros);
                if quedan {
                    break;
                }
            }
            self.actual = Some(GzDecoder::new(resto));
        }
        Ok(0)
    }
}

/// Sin blancos en los extremos, contando el tabulador vertical.
fn sin_bordes(linea: &[u8]) -> &[u8] {
    let blanco = |c: &u8| c.is_ascii_whitespace() || *c == 0x0b;
    let desde = linea.iter().position(|c| !blanco(c)).unwrap_or(linea.len());
    let hasta = linea.iter().rposition(|c| !blanco(c)).map_or(desde, |p| p + 1);
    &linea[desde..hasta]
}

fn leer(mut texto: impl BufRead, mut salida: impl Write, e: Encargo) -> Result<Recuento, String> {
    let (max_linea, maximo, malas_al_empezar) = (e.max_linea, e.maximo, e.malas_al_empezar);
    let mut lector = Lector::nuevo(e)?;
    let mut r = Recuento::default();
    let mut meses = BTreeMap::new();
    let (mut linea, mut evento) = (Vec::new(), Vec::new());
    let (mut leido, mut numero) = (0, 0);
    loop {
        linea.clear();
        // Una línea enorme se lee a trozos, para que quepa en memoria
        let n = match (&mut texto).take(max_linea as u64 + 1).read_until(b'\n', &mut linea) {
            Ok(n) => n as u64,
            Err(_) => {
                r.problema = Some("dañado");
                break;
            }
        };
        if n == 0 {
            break;
        }
        leido += n;
        numero += 1;
        if leido > maximo {
            r.problema = Some("grande");
            break;
        }
        let limpia = sin_bordes(&linea);
        if limpia.is_empty() {
            continue;
        }
        evento.clear();
        let resultado = if limpia.len() > max_linea { Err("línea demasiado larga") } else { lector.leer(limpia, &mut evento) };
        match resultado {
            Ok(mes) => {
                r.buenas += 1;
                *meses.entry(mes).or_insert(0) += 1;
                salida.write_all(&evento).map_err(|e| e.to_string())?;
            }
            Err(motivo) => {
                r.malas += 1;
                if r.fallos.len() < MAX_FALLOS {
                    r.fallos.push((numero, motivo));
                }
                if r.buenas == 0 && r.malas >= malas_al_empezar {
                    break;
                }
            }
        }
    }
    salida.flush().map_err(|e| e.to_string())?;
    r.meses = meses.into_iter().map(|((anio, mes), n)| (format!("{anio:04}-{mes:02}"), n)).collect();
    r.patrones = lector.usos;
    Ok(r)
}

fn ejecutar() -> Result<(), String> {
    let texto = |e: io::Error| e.to_string();
    let args: Vec<String> = std::env::args().skip(1).collect();
    let encargo: Encargo = serde_json::from_reader(io::stdin().lock()).map_err(|e| e.to_string())?;
    let [entrada, salida] = args.as_slice() else {
        return Lector::nuevo(encargo).map(drop);
    };
    let mut origen = BufReader::with_capacity(TROZO, File::open(entrada).map_err(texto)?);
    let destino = BufWriter::with_capacity(TROZO, File::create(salida).map_err(texto)?);
    let recuento = if origen.fill_buf().map_err(texto)?.starts_with(b"\x1f\x8b") {
        leer(BufReader::with_capacity(TROZO, Partes { actual: Some(GzDecoder::new(origen)) }), destino, encargo)
    } else {
        leer(origen, destino, encargo)
    }?;
    println!("{}", serde_json::to_string(&recuento).map_err(|e| e.to_string())?);
    Ok(())
}

fn main() {
    if let Err(e) = ejecutar() {
        eprintln!("{e}");
        std::process::exit(1);
    }
}
