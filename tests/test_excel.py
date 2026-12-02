from datetime import date
from io import BytesIO

from openpyxl import load_workbook

from tests.helpers import archivo_excel, fila_venta
from ventas import crear_excel_limpio, procesar_ventas


def test_reporte_tiene_pestanas_columnas_y_resumen_correctos():
    entrada = archivo_excel([
        fila_venta(id_venta="OK-1"),
        fila_venta(id_venta="ERR-1", documento="20-00000000-9"),
    ])
    validas, errores = procesar_ventas(entrada)
    reporte = crear_excel_limpio(validas, errores, fecha_proceso=date(2026, 12, 2))
    libro = load_workbook(BytesIO(reporte), data_only=True)

    assert libro.sheetnames == ["Resumen", "Listo para facturar", "Revisar errores"]
    resumen = libro["Resumen"]
    assert resumen.max_row == 4
    assert resumen["A1"].value == "Fecha de proceso"
    assert resumen["B1"].value == "02/12/2026"
    assert resumen["B2"].value == 1
    assert resumen["B3"].value == validas["monto_total"].sum()
    assert resumen["B4"].value == 1

    facturar = libro["Listo para facturar"]
    encabezados = [celda.value for celda in facturar[1]]
    assert {"tipo_doc", "nro_doc", "condicion_iva"}.issubset(encabezados)
    assert facturar.max_row == 2
    assert libro["Revisar errores"].max_row == 2
