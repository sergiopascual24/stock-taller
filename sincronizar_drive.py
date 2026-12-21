import io
import os
import pandas as pd
from sqlalchemy import create_engine
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload

from config import (
    DRIVE_ID_ERRORES,
    DRIVE_ID_PENDIENTES,
    DRIVE_ID_PROCESADOS,
    GOOGLE_CREDENTIALS_PATH,
    URL_DB,
)
from crear_tablas import asegurar_tablas

COLUMNAS_OBLIGATORIAS = {
    "fecha", "referencia", "tipo", "cantidad", "coste_unitario", "id_proveedor"
}
SCOPES = ["https://www.googleapis.com/auth/drive"]


def validar_configuracion_drive():
    if not os.path.exists(GOOGLE_CREDENTIALS_PATH):
        raise FileNotFoundError(
            f"No se encuentra el archivo de credenciales en '{GOOGLE_CREDENTIALS_PATH}'. "
            "Configura GOOGLE_CREDENTIALS_PATH en tu archivo .env."
        )
    if not all([DRIVE_ID_PENDIENTES, DRIVE_ID_PROCESADOS, DRIVE_ID_ERRORES]):
        raise ValueError(
            "Faltan IDs de carpetas de Drive en el archivo .env "
            "(DRIVE_ID_PENDIENTES, DRIVE_ID_PROCESADOS, DRIVE_ID_ERRORES)."
        )


def crear_servicio_drive():
    creds = service_account.Credentials.from_service_account_file(
        GOOGLE_CREDENTIALS_PATH, scopes=SCOPES
    )
    return build("drive", "v3", credentials=creds)


def mover_archivo(service, file_id, carpeta_origen, carpeta_destino):
    """Mueve un archivo cambiando sus carpetas padre en Google Drive."""
    service.files().update(
        fileId=file_id,
        addParents=carpeta_destino,
        removeParents=carpeta_origen,
        fields="id, parents",
    ).execute()


def procesar_buzon():
    validar_configuracion_drive()
    service = crear_servicio_drive()

    engine = create_engine(URL_DB)
    asegurar_tablas(engine)

    query = f"'{DRIVE_ID_PENDIENTES}' in parents and trashed = false"
    resultados = service.files().list(q=query, fields="files(id, name)").execute()
    archivos = resultados.get("files", [])

    if not archivos:
        print("No hay archivos nuevos en 1_Pendientes.")
        return

    print(f"Encontrados {len(archivos)} archivo(s) para procesar...")

    for archivo in archivos:
        file_id = archivo["id"]
        nombre = archivo["name"]
        print(f"\nProcesando: {nombre}...")

        try:
            if not (nombre.endswith(".csv") or nombre.endswith(".xlsx")):
                raise ValueError("Formato no soportado (solo .csv o .xlsx).")

            # Descarga en memoria RAM sin escribir archivos temporales en disco
            request = service.files().get_media(fileId=file_id)
            buffer = io.BytesIO()
            downloader = MediaIoBaseDownload(buffer, request)
            done = False
            while not done:
                _, done = downloader.next_chunk()
            buffer.seek(0)

            df = pd.read_csv(buffer) if nombre.endswith(".csv") else pd.read_excel(buffer)

            if not COLUMNAS_OBLIGATORIAS.issubset(df.columns):
                raise ValueError(
                    f"Faltan columnas obligatorias. Encontradas: {list(df.columns)}"
                )

            df["referencia"] = df["referencia"].astype(str).str.strip().str.upper()
            df["tipo"] = df["tipo"].astype(str).str.strip().str.upper()
            df["fecha"] = pd.to_datetime(df["fecha"]).dt.date
            df = df.drop_duplicates()

            df.to_sql("movimientos_stock", engine, if_exists="append", index=False)

            mover_archivo(service, file_id, DRIVE_ID_PENDIENTES, DRIVE_ID_PROCESADOS)
            print(f"OK: {len(df)} filas cargadas. Archivo movido a 2_Procesados.")

        except Exception as e:
            mover_archivo(service, file_id, DRIVE_ID_PENDIENTES, DRIVE_ID_ERRORES)
            print(f"ERROR en {nombre}: {e}. Archivo movido a 3_Errores.")


if __name__ == "__main__":
    procesar_buzon()