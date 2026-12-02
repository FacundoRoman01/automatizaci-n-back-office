from io import BytesIO

import pandas as pd


def fila_venta(**cambios):
    fila = {
        "id_venta": "V-TEST-1",
        "fecha": "30/11/2026",
        "cliente": "Cliente de prueba",
        "metodo_pago": "Transferencia",
        "monto_total": "$ 12.100,00",
        "estado": "Pagado",
        "documento": "20-00000000-1",
        "cuit": None,
        "cuil": None,
        "condicion_iva": "Responsable Inscripto",
    }
    fila.update(cambios)
    return fila


def archivo_excel(filas):
    buffer = BytesIO()
    pd.DataFrame(filas).to_excel(buffer, index=False)
    buffer.seek(0)
    return buffer
