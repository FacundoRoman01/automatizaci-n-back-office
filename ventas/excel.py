"""Genera el archivo de Excel con el resumen y el detalle del proceso."""

from datetime import date
from io import BytesIO

import pandas as pd
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo


def crear_excel_limpio(validas, errores, fecha_proceso=None):
    """Crea un Excel descargable con Resumen, facturación y filas para revisar."""
    fecha_proceso = fecha_proceso or date.today()
    resumen = [
        ["Fecha de proceso", fecha_proceso.strftime("%d/%m/%Y")],
        ["Total de registros válidos", len(validas)],
        ["Suma total de ventas", float(validas["monto_total"].sum()) if not validas.empty else 0],
        ["Filas enviadas a Revisar errores", len(errores)],
    ]

    salida = BytesIO()
    with pd.ExcelWriter(salida, engine="openpyxl") as writer:
        pd.DataFrame(resumen).to_excel(writer, sheet_name="Resumen", index=False, header=False)
        validas.to_excel(writer, sheet_name="Listo para facturar", index=False)
        errores.to_excel(writer, sheet_name="Revisar errores", index=False)

        resumen_ws = writer.sheets["Resumen"]
        resumen_ws.column_dimensions["A"].width = 38
        resumen_ws.column_dimensions["B"].width = 22
        for cell in resumen_ws["A"]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="1F4E78")
        resumen_ws["B3"].number_format = '"$" #,##0.00'

        for sheet_name, table_name in {
            "Listo para facturar": "TablaFacturar",
            "Revisar errores": "TablaErrores",
        }.items():
            ws = writer.sheets[sheet_name]
            for column in ws.columns:
                width = max(len(str(cell.value or "")) for cell in column) + 4
                ws.column_dimensions[get_column_letter(column[0].column)].width = min(width, 42)
            if ws.max_row > 1:
                table = Table(
                    displayName=table_name,
                    ref=f"A1:{get_column_letter(ws.max_column)}{ws.max_row}",
                )
                table.tableStyleInfo = TableStyleInfo(
                    name="TableStyleMedium2", showFirstColumn=False, showLastColumn=False,
                    showRowStripes=True, showColumnStripes=False,
                )
                ws.add_table(table)

    return salida.getvalue()
