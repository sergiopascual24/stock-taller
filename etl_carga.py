import os
import pandas as pd
from sqlalchemy import create_engine, text
from config import URL_DB
from crear_tablas import asegurar_tablas

RUTAS = {
    "proveedores": "datos_crudos/proveedores.csv",
    "catalogo": "datos_crudos/catalogo.csv",
    "movimientos": "datos_crudos/movimientos.csv",
}


def ejecutar_etl():
    for nombre, ruta in RUTAS.items():
        if not os.path.exists(ruta):
            raise FileNotFoundError(
                f"No se encuentra '{ruta}'. Ejecuta primero: python generar_datos_prueba.py"
            )

    engine = create_engine(URL_DB)
    asegurar_tablas(engine)

    # EXTRACT
    df_prov = pd.read_csv(RUTAS["proveedores"])
    df_cat = pd.read_csv(RUTAS["catalogo"])
    df_mov = pd.read_csv(RUTAS["movimientos"])
    print(f"Leídos: {len(df_prov)} proveedores, {len(df_cat)} piezas, {len(df_mov)} movimientos.")

    # TRANSFORM
    df_prov["nombre"] = df_prov["nombre"].astype(str).str.strip().str.title()

    df_cat["referencia"] = df_cat["referencia"].astype(str).str.strip().str.upper()
    df_cat["descripcion"] = df_cat["descripcion"].astype(str).str.strip()

    df_mov["referencia"] = df_mov["referencia"].astype(str).str.strip().str.upper()
    df_mov["tipo"] = df_mov["tipo"].astype(str).str.strip().str.upper()
    df_mov["fecha"] = pd.to_datetime(df_mov["fecha"]).dt.date

    filas_antes = len(df_mov)
    df_mov = df_mov.drop_duplicates()
    print(f"Limpieza completada. Duplicados eliminados en movimientos: {filas_antes - len(df_mov)}")

    # LOAD (reinicio limpio para poder re-ejecutar el dataset de prueba sin conflictos)
    with engine.begin() as conn:
        conn.execute(
            text("TRUNCATE TABLE movimientos_stock, catalogo_piezas, proveedores RESTART IDENTITY CASCADE;")
        )

    df_prov.to_sql("proveedores", engine, if_exists="append", index=False)
    df_cat.to_sql("catalogo_piezas", engine, if_exists="append", index=False)
    df_mov.to_sql("movimientos_stock", engine, if_exists="append", index=False)

    print("Carga completada con éxito en PostgreSQL.")


if __name__ == "__main__":
    ejecutar_etl()