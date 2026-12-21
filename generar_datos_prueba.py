import os
import pandas as pd

os.makedirs("datos_crudos", exist_ok=True)

# 1. Proveedores (con espacios y minúsculas mezcladas a propósito)
proveedores = pd.DataFrame([
    {"id_proveedor": 1, "nombre": "  Recambios Madrid S.L. ", "plazo_entrega_dias": 2},
    {"id_proveedor": 2, "nombre": "cristales auto express", "plazo_entrega_dias": 1},
    {"id_proveedor": 3, "nombre": "Distribuciones Norte", "plazo_entrega_dias": 5},
])
proveedores.to_csv("datos_crudos/proveedores.csv", index=False)

# 2. Catálogo de piezas
catalogo = pd.DataFrame([
    {"referencia": "FIL-001", "descripcion": "Filtro de aceite estándar", "categoria": "Filtros", "stock_minimo": 10},
    {"referencia": " pas-002 ", "descripcion": "Pastillas de freno delanteras", "categoria": "Frenos", "stock_minimo": 6},
    {"referencia": "LUN-003", "descripcion": "Parabrisas delantero genérico", "categoria": "Lunas", "stock_minimo": 3},
    {"referencia": "ACE-004", "descripcion": "Garrafa Aceite 5W30 5L", "categoria": "Lubricantes", "stock_minimo": 8},
    {"referencia": "BAT-005", "descripcion": "Batería 12V 70Ah", "categoria": "Electricidad", "stock_minimo": 4},
])
catalogo.to_csv("datos_crudos/catalogo.csv", index=False)

# 3. Movimientos de stock (incluye subida de precio en FIL-001 y un duplicado)
movimientos = pd.DataFrame([
    {"fecha": "2026-01-10", "referencia": "FIL-001", "tipo": "ENTRADA", "cantidad": 20, "coste_unitario": 6.50, "id_proveedor": 1},
    {"fecha": "2026-01-12", "referencia": "pas-002", "tipo": "ENTRADA", "cantidad": 10, "coste_unitario": 28.00, "id_proveedor": 1},
    {"fecha": "2026-01-15", "referencia": "LUN-003", "tipo": "ENTRADA", "cantidad": 5, "coste_unitario": 110.00, "id_proveedor": 2},
    {"fecha": "2026-01-20", "referencia": "ACE-004", "tipo": "ENTRADA", "cantidad": 15, "coste_unitario": 24.50, "id_proveedor": 3},
    {"fecha": "2026-01-22", "referencia": "BAT-005", "tipo": "ENTRADA", "cantidad": 6, "coste_unitario": 75.00, "id_proveedor": 3},
    {"fecha": "2026-02-01", "referencia": " fil-001 ", "tipo": "SALIDA", "cantidad": 14, "coste_unitario": 6.50, "id_proveedor": 1},
    {"fecha": "2026-02-05", "referencia": "PAS-002", "tipo": "SALIDA", "cantidad": 6, "coste_unitario": 28.00, "id_proveedor": 1},
    {"fecha": "2026-02-10", "referencia": "LUN-003", "tipo": "SALIDA", "cantidad": 4, "coste_unitario": 110.00, "id_proveedor": 2},
    {"fecha": "2026-02-14", "referencia": "ACE-004", "tipo": "SALIDA", "cantidad": 10, "coste_unitario": 24.50, "id_proveedor": 3},
    {"fecha": "2026-03-01", "referencia": "FIL-001", "tipo": "ENTRADA", "cantidad": 10, "coste_unitario": 7.80, "id_proveedor": 1},
    {"fecha": "2026-03-01", "referencia": "FIL-001", "tipo": "ENTRADA", "cantidad": 10, "coste_unitario": 7.80, "id_proveedor": 1},
])
movimientos.to_csv("datos_crudos/movimientos.csv", index=False)

# 4. Archivo extra para probar la subida incremental (web o Google Drive)
compra_nueva = pd.DataFrame([
    {"fecha": "2026-03-15", "referencia": " lun-003 ", "tipo": "ENTRADA", "cantidad": 10, "coste_unitario": 125.00, "id_proveedor": 2},
])
compra_nueva.to_csv("datos_crudos/compra_nueva_ejemplo.csv", index=False)

print("Archivos CSV de prueba generados en la carpeta 'datos_crudos'.")