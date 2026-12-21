# Control de Stock y Compras para Talleres

MVP de ingeniería de datos y control de inventario pensado para talleres y pequeños negocios que trabajan con Excel/CSV y necesitan visibilidad real sobre su stock, su dinero parado y las subidas de precios de proveedores, usando una arquitectura open source ligera y de muy bajo coste.

## Por qué hice este proyecto

He trabajado varios años en el sector de los talleres de automoción y siempre veía el mismo problema: albaranes, hojas de Excel sueltas, piezas que se agotaban justo cuando hacían falta y subidas de precio de proveedores que pasaban desapercibidas hasta final de trimestre.

Al pasarme al mundo de los datos quise construir un proyecto end-to-end útil de verdad y sin sobredimensionar: un taller pequeño no necesita un clúster de Spark ni infraestructura cara. Con Python, SQL bien trabajado, PostgreSQL en Docker y una interfaz sencilla en Streamlit se resuelve el problema real gastando lo mínimo.

## Qué hace

- **Pipeline ETL con limpieza y validación:** lee archivos CSV y Excel, normaliza referencias (espacios, mayúsculas), convierte fechas y elimina duplicados dentro del archivo antes de cargar en PostgreSQL.
- **Ingesta automática desde Google Drive (opcional):** monitoriza una carpeta buzón (`1_Pendientes`), procesa los archivos en memoria RAM con `io.BytesIO` y los mueve a `2_Procesados` si todo va bien o a `3_Errores` si falla el formato o faltan columnas.
- **Control de stock en tiempo real:** calcula las existencias a partir de los movimientos (`ENTRADA` / `SALIDA`) y marca automáticamente las piezas bajo mínimo (`REPONER`).
- **Detección de subidas de precio:** compara cada nueva compra con la anterior mediante la función de ventana `LAG()` en PostgreSQL y calcula el porcentaje de encarecimiento.
- **Detección de stock muerto:** identifica piezas con stock positivo que llevan más de X meses sin salida y estima el capital inmovilizado con el último coste de compra.
- **Generador automático de pedidos en Excel:** crea un archivo `.xlsx` descargable con una pestaña resumen (`Resumen_Pedido`) y una pestaña separada por proveedor listo para enviar.
- **Altas desde la web:** formularios para registrar nuevas piezas y proveedores sin tocar SQL ni DBeaver.
- **Carga incremental por interfaz:** barra lateral para arrastrar y subir nuevos `.csv` o `.xlsx` desde el navegador.

## Arquitectura y flujo de datos

```mermaid
flowchart LR
    A[CSV / Excel local] --> C[Validación y limpieza<br/>Python + pandas]
    B[Google Drive<br/>1_Pendientes] --> C
    C -->|OK| D[(PostgreSQL 16\<br/>Docker)]
    C -->|Error| E[Google Drive<br/>3_Errores]
    C -->|Procesado| F[Google Drive<br/>2_Procesados]
    D --> G[Consultas SQL<br/>LAG / DISTINCT ON]
    G --> H[Panel Streamlit<br/>KPIs, Alertas y Altas]
    H --> I[Pedido .xlsx<br/>por proveedor]
```

## Stack técnico

| Capa | Tecnología |
| :--- | :--- |
| Lenguaje y ETL | Python, pandas, SQLAlchemy, psycopg[binary] |
| Base de datos | PostgreSQL 16 (en contenedor Docker con volumen persistente) |
| Interfaz web | Streamlit |
| Exportación / Lectura Excel | openpyxl |
| Ingesta en nube (opcional) | Google Drive API v3 (`google-api-python-client`, `google-auth`) |
| Configuración e infraestructura | Docker, Docker Compose, python-dotenv |

## Estructura del proyecto

```text
stock_taller/
├── config.py                 # Carga centralizada de variables de entorno (.env)
├── crear_tablas.py           # Creación del esquema relacional (3 tablas)
├── generar_datos_prueba.py   # Generador de CSVs de ejemplo con errores típicos
├── etl_carga.py              # Pipeline ETL inicial hacia PostgreSQL
├── sincronizar_drive.py      # Ingesta desde Google Drive (buzón de 3 carpetas)
├── app.py                    # Aplicación web en Streamlit (3 pestañas)
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .env.example
├── .gitignore
└── .dockerignore
```

## Cómo ejecutarlo

### Opción A: Todo con Docker Compose (la más rápida)

1. Clona el repositorio:

   ```bash
   git clone [https://github.com/TU_USUARIO/stock-taller.git](https://github.com/TU_USUARIO/stock-taller.git)
   cd stock-taller
   ```

2. (Opcional) Copia `.env.example` a `.env` y personaliza tus credenciales:

   ```bash
   cp .env.example .env
   ```

3. Levanta PostgreSQL y la aplicación web:

   ```bash
   docker compose up --build -d
   ```

4. Genera y carga los datos ficticios de prueba (opcional, para ver el panel con información desde el primer momento):

   ```bash
   docker compose exec app python generar_datos_prueba.py
   docker compose exec app python etl_carga.py
   ```

5. Abre `http://localhost:8501` en tu navegador.

### Opción B: En local con entorno virtual de Python

1. Crea y activa el entorno virtual:

   ```bash
   python -m venv venv
   # En Windows (PowerShell):
   .\venv\Scripts\activate
   # En Linux / macOS:
   source venv/bin/activate
   ```

2. Instala las dependencias:

   ```bash
   pip install -r requirements.txt
   ```

3. Crea tu archivo `.env` a partir de `.env.example`, levanta solo PostgreSQL con Docker y carga el dataset de ejemplo:

   ```bash
   docker compose up -d db
   python crear_tablas.py
   python generar_datos_prueba.py
   python etl_carga.py
   ```

4. Arranca Streamlit:

   ```bash
   streamlit run app.py
   ```

*(Los datos generados incluyen también `datos_crudos/compra_nueva_ejemplo.csv` para probar la subida incremental desde la barra lateral o desde Drive).*

## Configuración opcional de Google Drive API

Si quieres probar la carga automática desde Drive:

1. Crea un proyecto en Google Cloud Console y habilita **Google Drive API**.
2. Crea una **Cuenta de servicio**, genera una clave en formato JSON y guárdala en la raíz como `credenciales.json` (está excluida en `.gitignore`).
3. Crea una carpeta en tu Google Drive (por ejemplo `Taller_Buzon`) con tres subcarpetas: `1_Pendientes`, `2_Procesados` y `3_Errores`.
4. Comparte la carpeta principal con el correo `client_email` de tu JSON (permiso de Editor).
5. Rellena `DRIVE_ID_PENDIENTES`, `DRIVE_ID_PROCESADOS` y `DRIVE_ID_ERRORES` en tu archivo `.env` con los IDs que aparecen en la URL de cada carpeta.
6. Sube un archivo `.csv` o `.xlsx` a `1_Pendientes` y ejecuta:

   ```bash
   python sincronizar_drive.py
   ```

## Decisiones técnicas destacadas

- **Modelo basado en movimientos:** el stock actual nunca se guarda como un campo manual que se descuadra; se calcula dinámicamente sumando `ENTRADA` y restando `SALIDA`.
- **Window Functions y `DISTINCT ON` en SQL:** `LAG()` detecta encarecimientos por referencia comparando compras consecutivas y `DISTINCT ON (referencia)` obtiene el último coste y proveedor sin duplicar registros.
- **Sincronización de secuencias `SERIAL`:** al cargar IDs explícitos desde CSV, el alta de nuevos proveedores ejecuta `setval(...)` antes del `INSERT` para evitar choques de clave primaria.
- **Consultas parametrizadas:** todas las entradas de formularios y filtros usan parámetros (`:ref`, `:meses`, `:mult`, etc.) con SQLAlchemy.
- **Procesamiento en memoria:** tanto la descarga desde Drive como la generación del pedido `.xlsx` trabajan con `io.BytesIO` para no llenar el disco de archivos temporales.

## Capturas de pantalla

### Panel principal
![Panel principal](docs/panel_principal.png)

### Stock muerto y pedidos
![Stock muerto y pedidos](docs/NOMBRE_EXACTO_TERCER_ARCHIVO.png)

### Altas de piezas y proveedores
![Altas de piezas y proveedores](docs/altas.png)

## Próximas mejoras en la hoja de ruta

- Botón de sincronización con Google Drive integrado en la barra lateral de Streamlit y ejecución programada (`cron` / Programador de tareas).
- Control de duplicados contra el histórico ya cargado en PostgreSQL y tabla de log de cargas (`fecha`, `archivo`, `filas`, `estado`).
- Autenticación básica por usuario/contraseña y despliegue en un VPS económico (~5–10 €/mes).
- Lectura automática de albaranes en PDF.

## Licencia

Distribuido bajo licencia MIT. Consulta el archivo `LICENSE`.

## Autor

**Sergio Pascual Vidaurreta**  
LinkedIn: [linkedin.com/in/sergiopascualv](https://www.linkedin.com/in/sergiopascualv/)