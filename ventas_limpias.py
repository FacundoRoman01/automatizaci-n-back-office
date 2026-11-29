import pandas as pd
from openpyxl.worksheet.table import Table, TableStyleInfo
from openpyxl.utils import get_column_letter

# 1. Leemos el archivo crudo
df = pd.read_excel("ventas_sucias.xlsx")
print(f"Filas originales: {len(df)}")

# 2. Eliminamos filas duplicadas mirando el id_venta
df = df.drop_duplicates(subset=["id_venta"], keep="first")
print(f"Filas sin duplicados: {len(df)}")

# 3. Limpiamos textos (espacios extra y capitalización)
df["cliente"] = (
    df["cliente"]
    .astype(str)
    .str.split()
    .str.join(" ")
    .str.title()
)
df["estado"] = df["estado"].astype(str).str.strip().str.capitalize()
df["metodo_pago"] = df["metodo_pago"].astype(str).str.strip().str.capitalize()

# 4. Limpiamos el CUIT (dejamos solo los dígitos)
df["cuit_limpio"] = (
    df["cuit"]
    .fillna("")
    .astype(str)
    .str.replace(r"\D", "", regex=True)
)

# 5. Normalizamos montos en formato argentino o inglés
def limpiar_monto(valor):
    if pd.isna(valor):
        return None
    texto = str(valor).replace("$", "").strip()
    if texto == "" or texto.lower() == "nan":
        return None

    if "." in texto and "," in texto:
        if texto.rfind(",") > texto.rfind("."):
            texto = texto.replace(".", "").replace(",", ".")
        else:
            texto = texto.replace(",", "")
    elif "," in texto:
        texto = texto.replace(",", ".")

    return pd.to_numeric(texto, errors="coerce")

df["monto_limpio"] = df["monto_total"].apply(limpiar_monto)

# 6. Normalizamos fechas (ISO, DD/MM/YYYY y texto en español)
MESES = {
    "enero": "01", "febrero": "02", "marzo": "03", "abril": "04",
    "mayo": "05", "junio": "06", "julio": "07", "agosto": "08",
    "septiembre": "09", "octubre": "10", "noviembre": "11", "diciembre": "12"
}

def limpiar_fecha(valor):
    if pd.isna(valor):
        return pd.NaT
    texto = str(valor).strip().lower()

    if len(texto) == 10 and texto[4] == "-" and texto[7] == "-":
        return pd.to_datetime(texto, format="%Y-%m-%d", errors="coerce")

    for nombre_mes, num_mes in MESES.items():
        if f" de {nombre_mes} de " in texto:
            texto = texto.replace(f" de {nombre_mes} de ", f"/{num_mes}/")
            break

    return pd.to_datetime(texto, dayfirst=True, errors="coerce")

df["fecha_limpia"] = df["fecha"].apply(limpiar_fecha)

# 7. Validaciones de negocio
def validar_fila(fila):
    errores = []
    if pd.isna(fila["fecha_limpia"]):
        errores.append("Fecha inválida")
    if len(fila["cuit_limpio"]) != 11:
        errores.append("CUIT incompleto o vacío")
    if pd.isna(fila["monto_limpio"]) or fila["monto_limpio"] <= 0:
        errores.append("Monto negativo, cero o vacío")
    return " | ".join(errores)

df["motivo_error"] = df.apply(validar_fila, axis=1)

# 8. Separamos válidas vs errores y calculamos IVA (21%)
df_validas = df[df["motivo_error"] == ""].copy()
df_errores = df[df["motivo_error"] != ""].copy()

df_validas["fecha_limpia"] = df_validas["fecha_limpia"].dt.strftime("%Y-%m-%d")
df_validas["neto_gravado"] = (df_validas["monto_limpio"] / 1.21).round(2)
df_validas["iva_21"] = (df_validas["monto_limpio"] - df_validas["neto_gravado"]).round(2)

columnas_validas = [
    "id_venta", "fecha_limpia", "cliente", "cuit_limpio",
    "metodo_pago", "estado", "neto_gravado", "iva_21", "monto_limpio"
]
df_validas = df_validas[columnas_validas].rename(columns={
    "fecha_limpia": "fecha",
    "cuit_limpio": "cuit",
    "monto_limpio": "monto_total"
})

columnas_errores = [
    "id_venta", "fecha", "cliente", "cuit",
    "metodo_pago", "monto_total", "estado", "motivo_error"
]
df_errores = df_errores[columnas_errores]

# 9. Exportamos a Excel con dos pestañas, autoajuste de ancho y formato Tabla oficial
with pd.ExcelWriter("reporte_para_contador.xlsx", engine="openpyxl") as writer:
    df_validas.to_excel(writer, sheet_name="Listo para facturar", index=False)
    df_errores.to_excel(writer, sheet_name="Revisar errores", index=False)

    tablas = {
        "Listo para facturar": "TablaFacturar",
        "Revisar errores": "TablaErrores"
    }

    for sheet_name, nombre_tabla in tablas.items():
        ws = writer.sheets[sheet_name]
        max_row = ws.max_row
        max_col = ws.max_column

        # Autoajustamos el ancho de cada columna
        for col in ws.columns:
            max_len = max(len(str(cell.value or "")) for cell in col) + 4
            ws.column_dimensions[col[0].column_letter].width = max_len

        # Aplicamos el formato Tabla de Excel si hay filas de datos
        if max_row > 1:
            rango = f"A1:{get_column_letter(max_col)}{max_row}"
            tabla = Table(displayName=nombre_tabla, ref=rango)
            estilo = TableStyleInfo(
                name="TableStyleMedium2",
                showFirstColumn=False,
                showLastColumn=False,
                showRowStripes=True,
                showColumnStripes=False
            )
            tabla.tableStyleInfo = estilo
            ws.add_table(tabla)

print("\nProceso terminado con éxito:")
print(f"- Ventas listas para facturar: {len(df_validas)}")
print(f"- Filas enviadas a revisar errores: {len(df_errores)}")