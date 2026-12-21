import io
import re
import pandas as pd
import streamlit as st
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError

from config import URL_DB
from crear_tablas import asegurar_tablas

st.set_page_config(page_title="Control de Stock - Taller", layout="wide")
st.title("Panel de Control de Stock y Compras")


@st.cache_resource
def get_engine():
    eng = create_engine(URL_DB)
    asegurar_tablas(eng)
    return eng


engine = get_engine()


# --- FUNCIONES AUXILIARES PARA EXPORTAR EXCEL ---
def limpiar_nombre_hoja(nombre):
    limpio = re.sub(r'[\\/?*\[\]:]', "_", str(nombre)).strip()
    return limpio[:31] if limpio else "Proveedor"


def generar_excel_pedido(df_pedido):
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df_pedido.to_excel(writer, sheet_name="Resumen_Pedido", index=False)

        nombres_usados = {"Resumen_Pedido"}
        for proveedor, grupo in df_pedido.groupby("proveedor"):
            base = limpiar_nombre_hoja(proveedor)
            nombre_hoja = base
            contador = 2
            while nombre_hoja in nombres_usados:
                sufijo = f"_{contador}"
                nombre_hoja = f"{base[:31 - len(sufijo)]}{sufijo}"
                contador += 1
            nombres_usados.add(nombre_hoja)
            grupo.to_excel(writer, sheet_name=nombre_hoja, index=False)

    buffer.seek(0)
    return buffer


# --- BARRA LATERAL: Subida de nuevos movimientos ---
st.sidebar.header("Subir nuevos movimientos")
st.sidebar.write(
    "Arrastra un archivo CSV o Excel con las columnas: "
    "`fecha`, `referencia`, `tipo`, `cantidad`, `coste_unitario`, `id_proveedor`."
)

archivo_subido = st.sidebar.file_uploader("Selecciona un archivo", type=["csv", "xlsx"])

if archivo_subido is not None:
    try:
        if archivo_subido.name.lower().endswith(".csv"):
            df_nuevo = pd.read_csv(archivo_subido)
        else:
            df_nuevo = pd.read_excel(archivo_subido)

        st.sidebar.write("Vista previa del archivo:")
        st.sidebar.dataframe(df_nuevo.head(3), hide_index=True)

        if st.sidebar.button("Limpiar y cargar en Base de Datos", type="primary"):
            columnas_necesarias = {
                "fecha", "referencia", "tipo", "cantidad", "coste_unitario", "id_proveedor"
            }
            if not columnas_necesarias.issubset(df_nuevo.columns):
                st.sidebar.error("Faltan columnas obligatorias en el archivo.")
            else:
                df_nuevo["referencia"] = df_nuevo["referencia"].astype(str).str.strip().str.upper()
                df_nuevo["tipo"] = df_nuevo["tipo"].astype(str).str.strip().str.upper()
                df_nuevo["fecha"] = pd.to_datetime(df_nuevo["fecha"]).dt.date
                df_nuevo = df_nuevo.drop_duplicates()

                df_nuevo.to_sql("movimientos_stock", engine, if_exists="append", index=False)
                st.session_state["msg_carga"] = f"{len(df_nuevo)} movimientos cargados correctamente."
                st.rerun()

    except Exception as e:
        st.sidebar.error(f"Error al procesar el archivo: {e}")

if "msg_carga" in st.session_state:
    st.sidebar.success(st.session_state.pop("msg_carga"))


# --- PESTAÑAS PRINCIPALES ---
tab_panel, tab_pedidos, tab_altas = st.tabs([
    "Panel Principal",
    "Stock Muerto y Pedidos",
    "Altas (Piezas y Proveedores)",
])


# ==========================================
# PESTAÑA 1: PANEL PRINCIPAL
# ==========================================
with tab_panel:
    query_stock = """
    SELECT
        c.referencia,
        c.descripcion,
        c.categoria,
        COALESCE(SUM(CASE WHEN m.tipo = 'ENTRADA' THEN m.cantidad ELSE -m.cantidad END), 0) AS stock_actual,
        c.stock_minimo,
        CASE
            WHEN COALESCE(SUM(CASE WHEN m.tipo = 'ENTRADA' THEN m.cantidad ELSE -m.cantidad END), 0) <= c.stock_minimo
            THEN 'REPONER'
            ELSE 'OK'
        END AS estado
    FROM catalogo_piezas c
    LEFT JOIN movimientos_stock m ON c.referencia = m.referencia
    GROUP BY c.referencia, c.descripcion, c.categoria, c.stock_minimo
    ORDER BY estado DESC, stock_actual ASC;
    """

    query_precios = """
    WITH compras AS (
        SELECT
            m.fecha,
            m.referencia,
            c.descripcion,
            p.nombre AS proveedor,
            m.coste_unitario AS precio_actual,
            LAG(m.coste_unitario) OVER (PARTITION BY m.referencia ORDER BY m.fecha) AS precio_anterior
        FROM movimientos_stock m
        JOIN catalogo_piezas c ON m.referencia = c.referencia
        JOIN proveedores p ON m.id_proveedor = p.id_proveedor
        WHERE m.tipo = 'ENTRADA'
    )
    SELECT
        fecha,
        referencia,
        descripcion,
        proveedor,
        precio_anterior,
        precio_actual,
        ROUND(((precio_actual - precio_anterior) / precio_anterior) * 100, 1) AS subida_pct
    FROM compras
    WHERE precio_anterior IS NOT NULL AND precio_actual > precio_anterior;
    """

    df_stock = pd.read_sql(text(query_stock), engine)
    df_precios = pd.read_sql(text(query_precios), engine)

    if df_stock.empty:
        st.info(
            "Todavía no hay piezas en el catálogo. Ejecuta `generar_datos_prueba.py` y "
            "`etl_carga.py`, o añade tus primeras piezas desde la pestaña de Altas."
        )
    else:
        col1, col2, col3 = st.columns(3)
        piezas_en_alerta = len(df_stock[df_stock["estado"] == "REPONER"])

        col1.metric("Referencias en catálogo", len(df_stock))
        col2.metric("Piezas bajo mínimo (Reponer)", piezas_en_alerta)
        col3.metric("Alertas de subida de precio", len(df_precios))

        st.divider()

        st.subheader("Estado del Inventario")
        st.dataframe(df_stock, use_container_width=True, hide_index=True)

        st.subheader("Stock Actual por Referencia")
        st.bar_chart(df_stock.set_index("referencia")[["stock_actual", "stock_minimo"]])

        st.divider()

        st.subheader("Alertas de Subida de Precios")
        if df_precios.empty:
            st.success("No se han detectado subidas de precio en las últimas compras.")
        else:
            st.warning("Se han detectado encarecimientos respecto a pedidos anteriores:")
            st.dataframe(df_precios, use_container_width=True, hide_index=True)


# ==========================================
# PESTAÑA 2: STOCK MUERTO Y PEDIDOS
# ==========================================
with tab_pedidos:
    st.subheader("Alerta de Stock Muerto (Dinero inmovilizado)")
    meses_limite = st.slider(
        "Considerar stock muerto si no ha tenido salidas en más de (meses):",
        min_value=1,
        max_value=24,
        value=6,
    )

    query_stock_muerto = """
    WITH resumen AS (
        SELECT
            c.referencia,
            c.descripcion,
            c.categoria,
            COALESCE(SUM(CASE WHEN m.tipo = 'ENTRADA' THEN m.cantidad ELSE -m.cantidad END), 0) AS stock_actual,
            MAX(CASE WHEN m.tipo = 'SALIDA' THEN m.fecha END) AS ultima_salida,
            MAX(CASE WHEN m.tipo = 'ENTRADA' THEN m.fecha END) AS ultima_entrada
        FROM catalogo_piezas c
        LEFT JOIN movimientos_stock m ON c.referencia = m.referencia
        GROUP BY c.referencia, c.descripcion, c.categoria
    ),
    ultimos_costes AS (
        SELECT DISTINCT ON (referencia)
            referencia,
            coste_unitario AS ultimo_coste
        FROM movimientos_stock
        WHERE tipo = 'ENTRADA' AND coste_unitario IS NOT NULL
        ORDER BY referencia, fecha DESC, id_movimiento DESC
    )
    SELECT
        r.referencia,
        r.descripcion,
        r.categoria,
        r.stock_actual,
        r.ultima_entrada,
        r.ultima_salida,
        CURRENT_DATE - COALESCE(r.ultima_salida, r.ultima_entrada) AS dias_parado,
        ROUND(COALESCE(r.stock_actual * u.ultimo_coste, 0), 2) AS capital_inmovilizado_eur
    FROM resumen r
    LEFT JOIN ultimos_costes u ON r.referencia = u.referencia
    WHERE r.stock_actual > 0
      AND (
          (r.ultima_salida IS NOT NULL AND r.ultima_salida < (CURRENT_DATE - make_interval(months => CAST(:meses AS INT)))::date)
          OR (r.ultima_salida IS NULL AND r.ultima_entrada IS NOT NULL AND r.ultima_entrada < (CURRENT_DATE - make_interval(months => CAST(:meses AS INT)))::date)
      )
    ORDER BY capital_inmovilizado_eur DESC, dias_parado DESC;
    """

    df_muerto = pd.read_sql(text(query_stock_muerto), engine, params={"meses": int(meses_limite)})

    if df_muerto.empty:
        st.success(f"No hay piezas con stock parado de más de {meses_limite} meses.")
    else:
        capital_total = float(df_muerto["capital_inmovilizado_eur"].sum())
        c1, c2 = st.columns(2)
        c1.metric("Referencias paradas", len(df_muerto))
        c2.metric("Capital inmovilizado estimado", f"{capital_total:,.2f} €")
        st.dataframe(df_muerto, use_container_width=True, hide_index=True)

    st.divider()

    st.subheader("Generador de Pedido Automático")
    multiplicador = st.number_input(
        "Reponer hasta cubrir cuántas veces el stock mínimo (ej: 2 = el doble del mínimo):",
        min_value=1,
        max_value=5,
        value=2,
    )

    query_pedido = """
    WITH stock_calc AS (
        SELECT
            c.referencia,
            c.descripcion,
            c.categoria,
            c.stock_minimo,
            COALESCE(SUM(CASE WHEN m.tipo = 'ENTRADA' THEN m.cantidad ELSE -m.cantidad END), 0) AS stock_actual
        FROM catalogo_piezas c
        LEFT JOIN movimientos_stock m ON c.referencia = m.referencia
        GROUP BY c.referencia, c.descripcion, c.categoria, c.stock_minimo
    ),
    ultima_compra AS (
        SELECT DISTINCT ON (m.referencia)
            m.referencia,
            p.nombre AS proveedor,
            p.plazo_entrega_dias,
            m.coste_unitario AS ultimo_coste
        FROM movimientos_stock m
        JOIN proveedores p ON m.id_proveedor = p.id_proveedor
        WHERE m.tipo = 'ENTRADA'
        ORDER BY m.referencia, m.fecha DESC, m.id_movimiento DESC
    )
    SELECT
        COALESCE(u.proveedor, 'Sin proveedor registrado') AS proveedor,
        u.plazo_entrega_dias,
        s.referencia,
        s.descripcion,
        s.stock_actual,
        s.stock_minimo,
        GREATEST((s.stock_minimo * CAST(:mult AS INT)) - s.stock_actual, 1) AS cantidad_sugerida,
        COALESCE(u.ultimo_coste, 0::numeric) AS ultimo_coste_eur,
        ROUND(
            GREATEST((s.stock_minimo * CAST(:mult AS INT)) - s.stock_actual, 1) * COALESCE(u.ultimo_coste, 0::numeric),
            2
        ) AS coste_estimado_eur
    FROM stock_calc s
    LEFT JOIN ultima_compra u ON s.referencia = u.referencia
    WHERE s.stock_actual <= s.stock_minimo
    ORDER BY proveedor, s.referencia;
    """

    df_pedido = pd.read_sql(text(query_pedido), engine, params={"mult": int(multiplicador)})

    if df_pedido.empty:
        st.success("Todas las piezas están por encima del stock mínimo. No hace falta pedir nada.")
    else:
        total_pedido = float(df_pedido["coste_estimado_eur"].sum())
        st.info(
            f"Hay **{len(df_pedido)} referencia(s)** para reponer en "
            f"**{df_pedido['proveedor'].nunique()} proveedor(es)** — "
            f"Coste estimado total: **{total_pedido:,.2f} €**"
        )
        st.dataframe(df_pedido, use_container_width=True, hide_index=True)

        excel_buffer = generar_excel_pedido(df_pedido)
        nombre_archivo = f"pedido_taller_{pd.Timestamp.today().strftime('%Y-%m-%d')}.xlsx"

        st.download_button(
            label="Generar y descargar Pedido en Excel (.xlsx)",
            data=excel_buffer,
            file_name=nombre_archivo,
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            type="primary",
        )


# ==========================================
# PESTAÑA 3: ALTAS DE PIEZAS Y PROVEEDORES
# ==========================================
with tab_altas:
    if "msg_alta_pieza" in st.session_state:
        st.success(st.session_state.pop("msg_alta_pieza"))
    if "msg_alta_prov" in st.session_state:
        st.success(st.session_state.pop("msg_alta_prov"))

    col_pieza, col_prov = st.columns(2)

    with col_pieza:
        st.subheader("Añadir nueva pieza al catálogo")
        with st.form("form_pieza", clear_on_submit=True):
            ref_input = st.text_input("Referencia (ej: BUJ-006)")
            desc_input = st.text_input("Descripción")
            cat_input = st.text_input("Categoría (ej: Encendido, Frenos, Lunas)")
            min_input = st.number_input("Stock mínimo de alerta", min_value=0, value=5, step=1)
            enviar_pieza = st.form_submit_button("Guardar pieza", type="primary")

        if enviar_pieza:
            ref = ref_input.strip().upper()
            desc = desc_input.strip()
            cat = cat_input.strip().title() if cat_input.strip() else "General"

            if not ref or not desc:
                st.error("La referencia y la descripción son obligatorias.")
            else:
                try:
                    with engine.begin() as conn:
                        conn.execute(
                            text(
                                """
                                INSERT INTO catalogo_piezas (referencia, descripcion, categoria, stock_minimo)
                                VALUES (:ref, :desc, :cat, :min)
                                """
                            ),
                            {"ref": ref, "desc": desc, "cat": cat, "min": int(min_input)},
                        )
                    st.session_state["msg_alta_pieza"] = f"Pieza '{ref}' añadida correctamente."
                    st.rerun()
                except IntegrityError:
                    st.error(f"La referencia '{ref}' ya existe en el catálogo.")
                except Exception as e:
                    st.error(f"Error al guardar la pieza: {e}")

        st.markdown("**Catálogo actual**")
        df_cat_actual = pd.read_sql(
            text("SELECT referencia, descripcion, categoria, stock_minimo FROM catalogo_piezas ORDER BY referencia"),
            engine,
        )
        st.dataframe(df_cat_actual, use_container_width=True, hide_index=True)

    with col_prov:
        st.subheader("Añadir nuevo proveedor")
        with st.form("form_prov", clear_on_submit=True):
            nombre_prov_input = st.text_input("Nombre del proveedor")
            plazo_input = st.number_input("Plazo de entrega (días)", min_value=1, value=3, step=1)
            enviar_prov = st.form_submit_button("Guardar proveedor", type="primary")

        if enviar_prov:
            nombre_prov = nombre_prov_input.strip().title()
            if not nombre_prov:
                st.error("El nombre del proveedor es obligatorio.")
            else:
                try:
                    with engine.begin() as conn:
                        conn.execute(
                            text(
                                """
                                SELECT setval(
                                    pg_get_serial_sequence('proveedores', 'id_proveedor'),
                                    COALESCE((SELECT MAX(id_proveedor) FROM proveedores), 0) + 1,
                                    false
                                );
                                """
                            )
                        )
                        nuevo_id = conn.execute(
                            text(
                                """
                                INSERT INTO proveedores (nombre, plazo_entrega_dias)
                                VALUES (:nombre, :plazo)
                                RETURNING id_proveedor
                                """
                            ),
                            {"nombre": nombre_prov, "plazo": int(plazo_input)},
                        ).scalar()

                    st.session_state["msg_alta_prov"] = (
                        f"Proveedor '{nombre_prov}' añadido con ID {nuevo_id}."
                    )
                    st.rerun()
                except Exception as e:
                    st.error(f"Error al guardar el proveedor: {e}")

        st.markdown("**Proveedores registrados (consulta el ID para tus Excels)**")
        df_prov_actual = pd.read_sql(
            text("SELECT id_proveedor, nombre, plazo_entrega_dias FROM proveedores ORDER BY id_proveedor"),
            engine,
        )
        st.dataframe(df_prov_actual, use_container_width=True, hide_index=True)