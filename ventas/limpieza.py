"""Normaliza y valida los datos de ventas recibidos en un Excel."""

from datetime import date
import re

import pandas as pd


COLUMNAS_REQUERIDAS = [
    "id_venta", "fecha", "cliente", "cuit", "metodo_pago", "monto_total", "estado"
]
MESES = {
    "enero": "01", "febrero": "02", "marzo": "03", "abril": "04",
    "mayo": "05", "junio": "06", "julio": "07", "agosto": "08",
    "septiembre": "09", "octubre": "10", "noviembre": "11", "diciembre": "12",
}
PESOS_CUIT = (5, 4, 3, 2, 7, 6, 5, 4, 3, 2)
PREFIJOS_CUIT_VALIDOS = {"20", "23", "24", "27", "30", "33", "34"}


def _limpiar_monto(valor):
    if pd.isna(valor):
        return None
    texto = str(valor).replace("$", "").strip()
    if not texto or texto.lower() == "nan":
        return None

    if "." in texto and "," in texto:
        if texto.rfind(",") > texto.rfind("."):
            texto = texto.replace(".", "").replace(",", ".")
        else:
            texto = texto.replace(",", "")
    elif "," in texto:
        texto = texto.replace(",", ".")
    return pd.to_numeric(texto, errors="coerce")


def _limpiar_fecha(valor):
    if pd.isna(valor):
        return pd.NaT
    if isinstance(valor, (pd.Timestamp, date)):
        return pd.to_datetime(valor, errors="coerce")

    texto = str(valor).strip().lower()
    if len(texto) == 10 and texto[4] == "-" and texto[7] == "-":
        return pd.to_datetime(texto, format="%Y-%m-%d", errors="coerce")

    for nombre_mes, numero_mes in MESES.items():
        patron = rf"\s+de\s+{nombre_mes}\s+de\s+"
        if re.search(patron, texto):
            texto = re.sub(patron, f"/{numero_mes}/", texto)
            break
    return pd.to_datetime(texto, dayfirst=True, errors="coerce")


def _limpiar_cuit(valor):
    if pd.isna(valor):
        return ""
    if isinstance(valor, (int, float)) and float(valor).is_integer():
        valor = int(valor)
    return re.sub(r"\D", "", str(valor))


def _cuit_tiene_digito_verificador_valido(cuit):
    """Valida longitud numérica y dígito de control módulo 11; no consulta ARCA."""
    if len(cuit) != 11 or not cuit.isdigit():
        return False

    suma = sum(int(digito) * peso for digito, peso in zip(cuit[:10], PESOS_CUIT))
    digito_esperado = 11 - (suma % 11)
    if digito_esperado == 11:
        digito_esperado = 0
    elif digito_esperado == 10:
        return False
    return int(cuit[-1]) == digito_esperado


def _motivo_error(fila):
    errores = []
    if fila["id_duplicado"]:
        errores.append("ID de venta duplicado")
    if pd.isna(fila["fecha_limpia"]):
        errores.append("Fecha inválida")
    if len(fila["cuit_limpio"]) != 11:
        errores.append("CUIT incompleto o vacío")
    elif fila["cuit_limpio"][:2] not in PREFIJOS_CUIT_VALIDOS:
        errores.append("Prefijo de CUIT inválido")
    elif not _cuit_tiene_digito_verificador_valido(fila["cuit_limpio"]):
        errores.append("Dígito verificador de CUIT inválido")
    if pd.isna(fila["monto_limpio"]) or fila["monto_limpio"] <= 0:
        errores.append("Monto negativo, cero o vacío")
    return " | ".join(errores)


def procesar_ventas(archivo):
    """Devuelve dos tablas: ventas válidas y filas que requieren revisión."""
    df = pd.read_excel(archivo)
    faltantes = [columna for columna in COLUMNAS_REQUERIDAS if columna not in df.columns]
    if faltantes:
        raise ValueError("Faltan columnas requeridas: " + ", ".join(faltantes))

    df = df[COLUMNAS_REQUERIDAS].copy()
    ids_venta = df["id_venta"].fillna("").astype(str).str.strip().str.casefold()
    df["id_duplicado"] = ids_venta.ne("") & ids_venta.duplicated(keep=False)
    df["cliente"] = df["cliente"].fillna("").astype(str).str.split().str.join(" ").str.title()
    df["estado"] = df["estado"].fillna("").astype(str).str.strip().str.capitalize()
    df["metodo_pago"] = df["metodo_pago"].fillna("").astype(str).str.strip().str.title()
    df["cuit_limpio"] = df["cuit"].apply(_limpiar_cuit)
    df["monto_limpio"] = df["monto_total"].apply(_limpiar_monto)
    df["fecha_limpia"] = df["fecha"].apply(_limpiar_fecha)
    df["motivo_error"] = df.apply(_motivo_error, axis=1)

    validas = df[df["motivo_error"] == ""].copy()
    errores = df[df["motivo_error"] != ""].copy()
    validas["fecha_limpia"] = validas["fecha_limpia"].dt.strftime("%Y-%m-%d")
    validas["neto_gravado"] = (validas["monto_limpio"] / 1.21).round(2)
    validas["iva_21"] = (validas["monto_limpio"] - validas["neto_gravado"]).round(2)

    validas = validas[[
        "id_venta", "fecha_limpia", "cliente", "cuit_limpio", "metodo_pago", "estado",
        "neto_gravado", "iva_21", "monto_limpio",
    ]].rename(columns={
        "fecha_limpia": "fecha", "cuit_limpio": "cuit", "monto_limpio": "monto_total"
    })
    errores = errores[[
        "id_venta", "fecha", "cliente", "cuit", "metodo_pago", "monto_total", "estado",
        "motivo_error",
    ]]
    return validas, errores
