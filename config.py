import os
from urllib.parse import quote_plus
from dotenv import load_dotenv

load_dotenv()

POSTGRES_USER = os.getenv("POSTGRES_USER", "admin")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "password123")
POSTGRES_DB = os.getenv("POSTGRES_DB", "taller_db")
POSTGRES_HOST = os.getenv("POSTGRES_HOST", "localhost")
POSTGRES_PORT = os.getenv("POSTGRES_PORT", "5432")

URL_DB = os.getenv("DATABASE_URL") or (
    f"postgresql://{quote_plus(POSTGRES_USER)}:{quote_plus(POSTGRES_PASSWORD)}"
    f"@{POSTGRES_HOST}:{POSTGRES_PORT}/{POSTGRES_DB}"
)

GOOGLE_CREDENTIALS_PATH = os.getenv("GOOGLE_CREDENTIALS_PATH", "credenciales.json")
DRIVE_ID_PENDIENTES = os.getenv("DRIVE_ID_PENDIENTES", "")
DRIVE_ID_PROCESADOS = os.getenv("DRIVE_ID_PROCESADOS", "")
DRIVE_ID_ERRORES = os.getenv("DRIVE_ID_ERRORES", "")