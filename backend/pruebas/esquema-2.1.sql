CREATE TABLE IF NOT EXISTS instituciones (
    id INTEGER PRIMARY KEY,    -- al azar: un número correlativo revelaría cuántas hay
    nombre TEXT NOT NULL UNIQUE COLLATE NOCASE,
    creada TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS usuarios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario TEXT NOT NULL UNIQUE COLLATE NOCASE,
    clave TEXT NOT NULL,
    institucion INTEGER REFERENCES instituciones(id),  -- NULL: administrador
    cambiar_clave INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS sesiones (
    token TEXT PRIMARY KEY,
    usuario INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    vence REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS subidas (
    id TEXT PRIMARY KEY,
    tipo TEXT NOT NULL,
    institucion INTEGER NOT NULL REFERENCES instituciones(id),
    mes TEXT NOT NULL,
    estado TEXT NOT NULL,      -- recibiendo, comprobando, procesando, listo, error, reemplazada
    eventos INTEGER NOT NULL DEFAULT 0,
    detalle TEXT NOT NULL DEFAULT '',
    autor INTEGER REFERENCES usuarios(id),
    creada TEXT NOT NULL
);
-- Una entrega vigente por tipo, institución y mes; y una subida en curso por institución,
-- para que ninguna acapare el servidor
CREATE UNIQUE INDEX IF NOT EXISTS una_vigente ON subidas(tipo, institucion, mes) WHERE estado = 'listo';
CREATE UNIQUE INDEX IF NOT EXISTS una_en_curso ON subidas(institucion)
    WHERE estado IN ('recibiendo', 'comprobando', 'procesando');
CREATE TABLE IF NOT EXISTS avisos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    clase TEXT NOT NULL,       -- entregado, rechazado, vencido, recordatorio
    tipo TEXT NOT NULL,
    institucion INTEGER NOT NULL REFERENCES instituciones(id),
    mes TEXT NOT NULL,
    detalle TEXT NOT NULL DEFAULT '',
    creado TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS un_aviso_de_plazo ON avisos(clase, tipo, institucion, mes)
    WHERE clase IN ('vencido', 'recordatorio');
CREATE TABLE IF NOT EXISTS leidos (
    usuario INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    aviso INTEGER NOT NULL REFERENCES avisos(id) ON DELETE CASCADE,
    PRIMARY KEY (usuario, aviso)
);
CREATE TABLE IF NOT EXISTS ajustes (clave TEXT PRIMARY KEY, valor TEXT NOT NULL);
INSERT OR IGNORE INTO ajustes VALUES ('plazo', '5');
