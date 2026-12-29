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
    estado TEXT NOT NULL,      -- recibiendo, comprobando, procesando, por_confirmar, listo, error, reemplazada, cancelada
    eventos INTEGER NOT NULL DEFAULT 0,
    detalle TEXT NOT NULL DEFAULT '',
    autor INTEGER REFERENCES usuarios(id),
    creada TEXT NOT NULL,
    revision TEXT              -- JSON: lo que se encontró en el archivo
);
-- Una entrega vigente por tipo, institución y mes; y una subida en curso por institución,
-- para que ninguna acapare el servidor
CREATE UNIQUE INDEX IF NOT EXISTS una_vigente ON subidas(tipo, institucion, mes) WHERE estado = 'listo';
CREATE UNIQUE INDEX IF NOT EXISTS una_en_curso ON subidas(institucion)
    WHERE estado IN ('recibiendo', 'comprobando', 'procesando');
CREATE TABLE IF NOT EXISTS avisos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    clase TEXT NOT NULL,       -- entregado, rechazado, vencido, ultimo_dia, recordatorio, copia_fallida
    tipo TEXT,                 -- sin tipo, institución ni mes: es un aviso del portal
    institucion INTEGER REFERENCES instituciones(id),
    mes TEXT,
    detalle TEXT NOT NULL DEFAULT '',
    creado TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS un_aviso_de_plazo ON avisos(clase, tipo, institucion, mes)
    WHERE clase IN ('vencido', 'ultimo_dia', 'recordatorio');
CREATE UNIQUE INDEX IF NOT EXISTS un_aviso_de_copias ON avisos(clase) WHERE clase = 'copia_fallida';
CREATE TABLE IF NOT EXISTS leidos (
    usuario INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    aviso INTEGER NOT NULL REFERENCES avisos(id) ON DELETE CASCADE,
    PRIMARY KEY (usuario, aviso)
);
CREATE TABLE IF NOT EXISTS ajustes (clave TEXT PRIMARY KEY, valor TEXT NOT NULL);
INSERT OR IGNORE INTO ajustes VALUES ('plazo', '5');
-- Cuenta de Telegram que el administrador asocia a cada usuario
CREATE TABLE IF NOT EXISTS vinculos (
    usuario INTEGER PRIMARY KEY REFERENCES usuarios(id) ON DELETE CASCADE,
    alias TEXT NOT NULL UNIQUE COLLATE NOCASE,
    cuenta INTEGER UNIQUE,     -- su número en Telegram, que no cambia; sin comprobar, se conoce cuando escribe
    nombre TEXT NOT NULL,
    desde TEXT,                -- cuándo escribió al bot; hasta entonces no se le puede enviar nada
    ultimo_aviso INTEGER NOT NULL DEFAULT 0  -- los avisos posteriores están por enviar
);
-- Avisos en camino: siguen aquí hasta que el bot los acepta. Si el aviso deja de ser cierto, no se envía
CREATE TABLE IF NOT EXISTS envios (
    lote TEXT NOT NULL,        -- al azar: ni restaurando una copia se repite
    usuario INTEGER NOT NULL REFERENCES vinculos(usuario) ON DELETE CASCADE,
    aviso INTEGER NOT NULL REFERENCES avisos(id) ON DELETE CASCADE,
    PRIMARY KEY (usuario, aviso)
);
-- Informes que se envían solos cada mes
CREATE TABLE IF NOT EXISTS programados (
    id TEXT PRIMARY KEY,
    dia INTEGER NOT NULL,
    usuario INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,  -- por Telegram, quien lo recibe
    correo TEXT,               -- NULL: por Telegram
    institucion INTEGER REFERENCES instituciones(id),  -- NULL: todas
    ultimo TEXT NOT NULL,      -- mes del último informe enviado
    fallo TEXT NOT NULL DEFAULT ''
);
