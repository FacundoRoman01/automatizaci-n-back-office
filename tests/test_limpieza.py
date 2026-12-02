from pathlib import Path

import pandas as pd
import pytest

from tests.helpers import archivo_excel, fila_venta
from ventas import procesar_ventas


def procesar(filas, **opciones):
    return procesar_ventas(archivo_excel(filas), **opciones)


def test_clasifica_cuit_cuil_dni_y_consumidor_final_anonimo():
    filas = [
        fila_venta(id_venta="CUIT"),
        fila_venta(
            id_venta="CUIL", documento=None, cuil="27-00000000-6",
            condicion_iva="Consumidor Final",
        ),
        fila_venta(
            id_venta="DNI8", documento="12345678",
            condicion_iva="Consumidor Final",
        ),
        fila_venta(
            id_venta="DNI7", documento="1234567",
            condicion_iva="Consumidor Final",
        ),
        fila_venta(
            id_venta="ANONIMO", documento="CF", condicion_iva="Consumidor Final",
        ),
    ]

    validas, errores = procesar(filas)

    assert errores.empty
    por_id = validas.set_index("id_venta")
    assert por_id.loc["CUIT", "tipo_doc"] == 80
    assert por_id.loc["CUIL", "tipo_doc"] == 86
    assert por_id.loc["DNI8", "tipo_doc"] == 96
    assert por_id.loc["DNI7", "tipo_doc"] == 96
    assert por_id.loc["ANONIMO", "tipo_doc"] == 99
    assert por_id.loc["ANONIMO", "nro_doc"] == "0"


def test_consumer_final_sin_documento_acepta_debajo_y_revisa_en_el_tope():
    filas = [
        fila_venta(id_venta="DEBAJO", documento=None, monto_total="$ 9.999.999,99",
                   condicion_iva="Consumidor Final"),
        fila_venta(id_venta="EN_TOPE", documento=None, monto_total="$ 10.000.000,00",
                   condicion_iva="Consumidor Final"),
        fila_venta(id_venta="SOBRE", documento=None, monto_total="$ 10.000.000,01",
                   condicion_iva="Consumidor Final"),
    ]

    validas, errores = procesar(filas, tope_consumidor_final=10_000_000)

    assert validas["id_venta"].tolist() == ["DEBAJO"]
    assert set(errores["id_venta"]) == {"EN_TOPE", "SOBRE"}
    assert errores["motivo_error"].str.contains(
        "Supera tope de Consumidor Final sin documento"
    ).all()


@pytest.mark.parametrize(
    ("asumir", "cantidad_validas", "motivo"),
    [
        (True, 1, None),
        (False, 0, "Condición de IVA no informada"),
    ],
)
def test_condicion_iva_faltante_depende_de_la_opcion(asumir, cantidad_validas, motivo):
    validas, errores = procesar(
        [fila_venta(documento="12345678", condicion_iva=None)],
        asumir_consumidor_final=asumir,
    )

    assert len(validas) == cantidad_validas
    if asumir:
        assert validas.iloc[0]["condicion_iva"] == "Consumidor Final"
    else:
        assert motivo in errores.iloc[0]["motivo_error"]


def test_cuit_con_digito_verificador_invalido_va_a_revision():
    validas, errores = procesar([fila_venta(documento="20-00000000-9")])

    assert validas.empty
    assert "CUIT con prefijo o dígito verificador inválido" in errores.iloc[0]["motivo_error"]


def test_todas_las_filas_con_id_duplicado_van_a_revision():
    primera = fila_venta(id_venta=" V-REPETIDO ")
    segunda = fila_venta(id_venta="v-repetido", monto_total="$ 24.200,00")

    validas, errores = procesar([primera, segunda])

    assert validas.empty
    assert len(errores) == 2
    assert errores["motivo_error"].str.contains("ID de venta duplicado").all()


def test_id_vacio_va_a_revision():
    validas, errores = procesar([fila_venta(id_venta="  ")])

    assert validas.empty
    assert "ID de venta vacío" in errores.iloc[0]["motivo_error"]


@pytest.mark.parametrize(
    ("fecha", "monto", "fecha_esperada", "monto_esperado"),
    [
        ("30/11/2026", "$ 1.210.000,00", "2026-11-30", 1_210_000.00),
        ("2026-11-30", "$1,210,000.00", "2026-11-30", 1_210_000.00),
        ("30 de noviembre de 2026", "$ 12.100,50", "2026-11-30", 12_100.50),
    ],
)
def test_normaliza_fechas_y_montos_locales(fecha, monto, fecha_esperada, monto_esperado):
    validas, errores = procesar([fila_venta(fecha=fecha, monto_total=monto)])

    assert errores.empty
    assert validas.iloc[0]["fecha"] == fecha_esperada
    assert validas.iloc[0]["monto_total"] == pytest.approx(monto_esperado)


@pytest.mark.parametrize(
    ("cambios", "motivo"),
    [
        ({"fecha": "fecha imposible"}, "Fecha inválida"),
        ({"monto_total": "$ -100,00"}, "Monto negativo, cero o vacío"),
        ({"monto_total": None}, "Monto negativo, cero o vacío"),
    ],
)
def test_fechas_invalidas_y_montos_no_positivos_van_a_revision(cambios, motivo):
    validas, errores = procesar([fila_venta(**cambios)])

    assert validas.empty
    assert motivo in errores.iloc[0]["motivo_error"]


def test_rechaza_archivo_sin_columnas_requeridas():
    with pytest.raises(ValueError, match="Faltan columnas requeridas"):
        procesar_ventas(archivo_excel([{"id_venta": "V-1"}]))


def test_rechaza_archivo_sin_columna_de_identificacion():
    fila = fila_venta()
    fila.pop("documento")
    fila.pop("cuit")
    fila.pop("cuil")

    with pytest.raises(ValueError, match="Falta una columna de identificación"):
        procesar([fila])


def test_tope_negativo_es_error_de_configuracion():
    with pytest.raises(ValueError, match="no puede ser negativo"):
        procesar([fila_venta()], tope_consumidor_final=-1)


def test_archivo_demo_cubre_escenarios_y_tiene_resultado_esperado():
    raiz = Path(__file__).resolve().parents[1]
    ejemplo = raiz / "data" / "ventas_sucias.xlsx"
    originales = pd.read_excel(ejemplo)

    validas, errores = procesar_ventas(ejemplo)

    assert len(originales) == 31
    assert len(validas) == 26
    assert len(errores) == 5
    assert {
        "Distribuidora Sur S.R.L.", "Martín Gómez", "Lucía Fernández", "Venta Mostrador"
    } <= set(originales["cliente"])
    assert errores["motivo_error"].str.contains("ID de venta duplicado").sum() == 2
    assert errores["motivo_error"].str.contains(
        "Supera tope de Consumidor Final sin documento"
    ).any()
