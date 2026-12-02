"""Normaliza y valida ventas con CUIT, CUIL, DNI o Consumidor Final."""

from datetime import date
import re

import pandas as pd


COLUMNAS_BASE_REQUERIDAS = [
    "id_venta", "fecha", "cliente", "metodo_pago", "monto_total", "estado"
]
COLUMNAS_DOCUMENTO = ("documento", "cuit", "cuil")
COLUMNAS_TIPO_DOCUMENTO = ("tipo_documento", "tipo_doc")
MESES = {
    "enero": "01", "febrero": "02", "marzo": "03", "abril": "04",
    "mayo": "05", "junio": "06", "julio": "07", "agosto": "08",
    "septiembre": "09", "octubre": "10", "noviembre": "11", "diciembre": "12",
}
PESOS_CUIT = (5, 4, 3, 2, 7, 6, 5, 4, 3, 2)
PREFIJOS_CUIT_VALIDOS = {"20", "23", "24", "27", "30", "33", "34"}
PREFIJOS_CDI_VALIDOS = {"50", "55"}
CODIGOS_TIPO_DOCUMENTO = {
    "80": "80", "CUIT": "80",
    "86": "86", "CUIL": "86",
    "87": "87", "CDI": "87",
    "96": "96", "DNI": "96",
    "99": "99", "CF": "99", "CONSUMIDOR FINAL": "99",
}


def _es_vacio(valor):
    if valor is None or pd.isna(valor):
        return True
    if isinstance(valor, (int, float)) and valor == 0:
        return False
    return not str(valor).strip()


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


def _normalizar_tipo_documento(valor):
    if _es_vacio(valor):
        return None
    texto = str(valor).strip().upper()
    if isinstance(valor, (int, float)) and float(valor).is_integer():
        texto = str(int(valor))
    return CODIGOS_TIPO_DOCUMENTO.get(texto)


def _normalizar_condicion_iva(valor):
    if _es_vacio(valor):
        return ""
    texto = " ".join(str(valor).strip().split())
    if texto.casefold() in {"cf", "consumidor final"}:
        return "Consumidor Final"
    return texto.title()


def _convertir_a_texto_documento(valor):
    if _es_vacio(valor):
        return ""
    if isinstance(valor, (int, float)) and float(valor).is_integer():
        return str(int(valor))
    return str(valor).strip()


def _digitos_documento(texto):
    """Devuelve dígitos solo si el texto no contiene letras ni símbolos extraños."""
    if not texto or not re.fullmatch(r"[0-9.\-\s]+", texto):
        return None
    return re.sub(r"\D", "", texto)


def _identificador_anonimo(texto):
    return texto.strip().casefold() in {"", "0", "cf", "consumidor final"}


def _cuit_tiene_digito_verificador_valido(documento, prefijos=PREFIJOS_CUIT_VALIDOS):
    """Comprueba la forma y el módulo 11; no consulta existencia ni estado en ARCA."""
    if len(documento) != 11 or not documento.isdigit() or documento[:2] not in prefijos:
        return False

    suma = sum(int(digito) * peso for digito, peso in zip(documento[:10], PESOS_CUIT))
    digito_esperado = 11 - (suma % 11)
    if digito_esperado == 11:
        digito_esperado = 0
    elif digito_esperado == 10:
        return False
    return int(documento[-1]) == digito_esperado


def _leer_documento(fila):
    presentes = []
    for columna in COLUMNAS_DOCUMENTO:
        if columna in fila.index and not _es_vacio(fila[columna]):
            presentes.append((columna, _convertir_a_texto_documento(fila[columna])))

    if len(presentes) > 1:
        return "", None, "Más de un campo de documento informado"
    if not presentes:
        return "", None, ""

    columna, texto = presentes[0]
    tipo_por_columna = "86" if columna == "cuil" else None
    return texto, tipo_por_columna, ""


def _leer_tipo_declarado(fila):
    valores = []
    for columna in COLUMNAS_TIPO_DOCUMENTO:
        if columna in fila.index and not _es_vacio(fila[columna]):
            tipo = _normalizar_tipo_documento(fila[columna])
            if tipo is None:
                return None, "Tipo de documento no reconocido"
            valores.append(tipo)
    if len(set(valores)) > 1:
        return None, "Tipos de documento incompatibles"
    return (valores[0] if valores else None), ""


def _clasificar_documento(fila, asumir_consumidor_final, tope_consumidor_final):
    errores = []
    documento_original, tipo_por_columna, error_documento = _leer_documento(fila)
    tipo_declarado, error_tipo = _leer_tipo_declarado(fila)
    condicion = _normalizar_condicion_iva(fila.get("condicion_iva", ""))

    if error_documento:
        errores.append(error_documento)
    if error_tipo:
        errores.append(error_tipo)
    if tipo_declarado == "99" and not _identificador_anonimo(documento_original):
        errores.append("Tipo 99 requiere una venta sin documento")

    if condicion and tipo_declarado == "99" and condicion != "Consumidor Final":
        errores.append("Tipo 99 solo corresponde a Consumidor Final")

    documento_vacio = _identificador_anonimo(documento_original)
    if tipo_declarado == "99":
        documento_vacio = True
    if documento_vacio and tipo_declarado not in (None, "99"):
        errores.append("Tipo de documento informado sin número")

    tipo_doc = None
    nro_doc = ""
    if not documento_vacio and not error_documento and not error_tipo:
        digitos = _digitos_documento(documento_original)
        if digitos is None:
            errores.append("Documento contiene caracteres no permitidos")
        else:
            tipo_doc = tipo_declarado or tipo_por_columna
            if tipo_doc is None:
                if len(digitos) in (7, 8) and documento_original.isdigit():
                    tipo_doc = "96"
                elif len(digitos) == 11:
                    tipo_doc = "80"
                else:
                    errores.append("Documento con longitud inválida")

            if tipo_doc == "96":
                if not documento_original.isdigit() or len(digitos) not in (7, 8):
                    errores.append("DNI debe tener 7 u 8 dígitos sin separadores")
                else:
                    nro_doc = digitos
            elif tipo_doc in {"80", "86", "87"}:
                prefijos = PREFIJOS_CDI_VALIDOS if tipo_doc == "87" else PREFIJOS_CUIT_VALIDOS
                if len(digitos) != 11:
                    errores.append("CUIT/CUIL/CDI debe tener 11 dígitos")
                elif not _cuit_tiene_digito_verificador_valido(digitos, prefijos):
                    etiqueta = {"80": "CUIT", "86": "CUIL", "87": "CDI"}[tipo_doc]
                    errores.append(f"{etiqueta} con prefijo o dígito verificador inválido")
                else:
                    nro_doc = digitos

    if not condicion and asumir_consumidor_final:
        condicion = "Consumidor Final"

    if tipo_doc == "96" and condicion and condicion != "Consumidor Final":
        errores.append("DNI informado con condición de IVA distinta de Consumidor Final")
    if tipo_doc == "96" and not condicion:
        errores.append("Condición de IVA no informada para DNI")

    if documento_vacio:
        monto = fila["monto_limpio"]
        if not pd.isna(monto) and monto >= tope_consumidor_final:
            errores.append("Supera tope de Consumidor Final sin documento")
        if condicion != "Consumidor Final":
            if not condicion:
                errores.append("Condición de IVA no informada para receptor sin CUIT")
            else:
                errores.append("Venta sin documento debe ser Consumidor Final")
        else:
            tipo_doc = "99"
            nro_doc = "0"

    return pd.Series({
        "tipo_doc": int(tipo_doc) if tipo_doc is not None else None,
        "nro_doc": nro_doc,
        "condicion_iva_limpia": condicion,
        "errores_documento": " | ".join(dict.fromkeys(errores)),
    })


def _motivo_error(fila):
    errores = []
    if pd.isna(fila["id_venta"]) or not str(fila["id_venta"]).strip():
        errores.append("ID de venta vacío")
    if fila["id_duplicado"]:
        errores.append("ID de venta duplicado")
    if pd.isna(fila["fecha_limpia"]):
        errores.append("Fecha inválida")
    if fila["errores_documento"]:
        errores.extend(fila["errores_documento"].split(" | "))
    if pd.isna(fila["monto_limpio"]) or fila["monto_limpio"] <= 0:
        errores.append("Monto negativo, cero o vacío")
    return " | ".join(dict.fromkeys(errores))


def procesar_ventas(
    archivo,
    tope_consumidor_final=10_000_000,
    asumir_consumidor_final=True,
):
    """Separa ventas válidas y filas para revisar, sin descartar registros."""
    if tope_consumidor_final < 0:
        raise ValueError("El tope de Consumidor Final no puede ser negativo")

    df = pd.read_excel(archivo)
    df.columns = [str(columna).strip().casefold() for columna in df.columns]
    faltantes = [columna for columna in COLUMNAS_BASE_REQUERIDAS if columna not in df.columns]
    if faltantes:
        raise ValueError("Faltan columnas requeridas: " + ", ".join(faltantes))

    columnas_documento = [columna for columna in COLUMNAS_DOCUMENTO if columna in df.columns]
    if not columnas_documento:
        raise ValueError("Falta una columna de identificación: cuit, cuil o documento")
    columnas_origen = list(df.columns)

    ids_venta = df["id_venta"].fillna("").astype(str).str.strip().str.casefold()
    df["id_duplicado"] = ids_venta.ne("") & ids_venta.duplicated(keep=False)
    df["cliente"] = df["cliente"].fillna("").astype(str).str.split().str.join(" ").str.title()
    df["estado"] = df["estado"].fillna("").astype(str).str.strip().str.capitalize()
    df["metodo_pago"] = df["metodo_pago"].fillna("").astype(str).str.strip().str.title()
    df["monto_limpio"] = df["monto_total"].apply(_limpiar_monto)
    df["fecha_limpia"] = df["fecha"].apply(_limpiar_fecha)

    clasificacion = df.apply(
        _clasificar_documento,
        axis=1,
        asumir_consumidor_final=asumir_consumidor_final,
        tope_consumidor_final=tope_consumidor_final,
    )
    df[["tipo_doc", "nro_doc", "condicion_iva", "errores_documento"]] = clasificacion.rename(
        columns={"condicion_iva_limpia": "condicion_iva"}
    )[["tipo_doc", "nro_doc", "condicion_iva", "errores_documento"]]
    df["tipo_doc"] = df["tipo_doc"].astype("Int64")
    df["motivo_error"] = df.apply(_motivo_error, axis=1)

    validas = df[df["motivo_error"] == ""].copy()
    errores = df[df["motivo_error"] != ""].copy()
    validas["fecha_limpia"] = validas["fecha_limpia"].dt.strftime("%Y-%m-%d")
    validas["neto_gravado"] = (validas["monto_limpio"] / 1.21).round(2)
    validas["iva_21"] = (validas["monto_limpio"] - validas["neto_gravado"]).round(2)

    columnas_facturar = [
        "id_venta", "fecha_limpia", "cliente", "tipo_doc", "nro_doc", "condicion_iva",
        "metodo_pago", "estado", "neto_gravado", "iva_21", "monto_limpio",
    ]
    validas = validas[columnas_facturar].rename(columns={
        "fecha_limpia": "fecha", "monto_limpio": "monto_total"
    })
    columnas_error = list(dict.fromkeys([
        *columnas_origen, "tipo_doc", "nro_doc", "condicion_iva", "motivo_error"
    ]))
    errores = errores[columnas_error]
    return validas, errores
