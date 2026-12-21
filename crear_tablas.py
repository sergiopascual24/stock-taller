from sqlalchemy import create_engine, text
from config import URL_DB

SQL_TABLAS = """
CREATE TABLE IF NOT EXISTS proveedores (
    id_proveedor SERIAL PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL,
    plazo_entrega_dias INT DEFAULT 3
);

CREATE TABLE IF NOT EXISTS catalogo_piezas (
    referencia VARCHAR(50) PRIMARY KEY,
    descripcion VARCHAR(200) NOT NULL,
    categoria VARCHAR(50),
    stock_minimo INT DEFAULT 5
);

CREATE TABLE IF NOT EXISTS movimientos_stock (
    id_movimiento SERIAL PRIMARY KEY,
    fecha DATE NOT NULL,
    referencia VARCHAR(50) REFERENCES catalogo_piezas(referencia),
    tipo VARCHAR(10) CHECK (tipo IN ('ENTRADA', 'SALIDA')),
    cantidad INT NOT NULL,
    coste_unitario NUMERIC(10, 2),
    id_proveedor INT REFERENCES proveedores(id_proveedor)
);
"""


def asegurar_tablas(engine=None):
    """Crea las tablas del proyecto si todavía no existen."""
    eng = engine or create_engine(URL_DB)
    with eng.begin() as conn:
        conn.execute(text(SQL_TABLAS))


if __name__ == "__main__":
    asegurar_tablas()
    print("Conexión correcta. Las 3 tablas están creadas en PostgreSQL.")