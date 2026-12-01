from datetime import date
from pathlib import Path

import streamlit as st

from ventas import crear_excel_limpio, procesar_ventas


BASE_DIR = Path(__file__).resolve().parent
ARCHIVO_EJEMPLO = BASE_DIR / "data" / "ventas_sucias.xlsx"

st.set_page_config(
    page_title="Limpieza de ventas",
    page_icon="🧾",
    layout="centered",
)

st.title("🧾 Limpieza de ventas")
st.write("Descargá el Excel de ejemplo o subí un archivo para procesarlo.")

with st.sidebar.expander("Opciones de validación (opcional)"):
    st.caption(
        "Para la mayoría de los archivos podés dejar estos valores como están. "
        "Cambialos solo si tu contador te indica otra regla."
    )
    tope_consumidor_final = st.number_input(
        "Importe máximo sin documento ($)",
        min_value=0,
        value=10_000_000,
        step=100_000,
        help=(
            "Si una venta no tiene CUIT, CUIL ni DNI y llega a este importe, "
            "se envía a Revisar errores."
        ),
    )
    asumir_consumidor_final = st.checkbox(
        "Completar como Consumidor Final cuando falta la condición de IVA",
        value=True,
        help=(
            "Activado: completa las condiciones de IVA vacías como Consumidor Final. "
            "Desactivado: esas filas se envían a Revisar errores. "
            "No cambia las condiciones informadas en el archivo."
        ),
    )

if ARCHIVO_EJEMPLO.is_file():
    st.download_button(
        "📥 Descargar Excel crudo de ejemplo",
        data=ARCHIVO_EJEMPLO.read_bytes(),
        file_name="ventas_sucias.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
else:
    st.warning("No se encontró el archivo de ejemplo en data/ventas_sucias.xlsx.")

archivo_subido = st.file_uploader(
    "Subí el Excel de ventas que querés procesar",
    type=["xlsx"],
    help="Debe incluir id_venta, fecha, cliente, metodo_pago, monto_total y estado, más una columna cuit, cuil o documento. condicion_iva y tipo_documento son opcionales.",
)

if archivo_subido is not None:
    archivo_a_procesar = archivo_subido
else:
    archivo_a_procesar = None


if archivo_a_procesar is not None:
    try:
        with st.spinner("Validando ventas y preparando el Excel…"):
            validas, errores = procesar_ventas(
                archivo_a_procesar,
                tope_consumidor_final=tope_consumidor_final,
                asumir_consumidor_final=asumir_consumidor_final,
            )
            excel_limpio = crear_excel_limpio(validas, errores)

        st.success("Archivo procesado. Revisá los totales antes de descargarlo.")
        st.subheader("Vista previa de totales")
        total_neto = float(validas["neto_gravado"].sum()) if not validas.empty else 0.0
        total_iva = float(validas["iva_21"].sum()) if not validas.empty else 0.0
        columna_neto, columna_iva, columna_errores = st.columns(3)
        columna_neto.metric("Neto gravado", f"$ {total_neto:,.2f}")
        columna_iva.metric("IVA 21%", f"$ {total_iva:,.2f}")
        columna_errores.metric("Filas para revisar", f"{len(errores)}")

        with st.expander("Ver ventas válidas", expanded=False):
            st.dataframe(validas, use_container_width=True, hide_index=True)
        with st.expander("Ver filas con errores", expanded=False):
            st.dataframe(errores, use_container_width=True, hide_index=True)

        st.download_button(
            "Descargar Excel limpio",
            data=excel_limpio,
            file_name=f"reporte_para_contador_{date.today():%Y%m%d}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            type="primary",
            use_container_width=True,
        )
        st.caption("Incluye las pestañas Resumen, Listo para facturar y Revisar errores.")
    except Exception as exc:
        st.error(f"No se pudo procesar el archivo: {exc}")
else:
    st.info("Descargá el ejemplo para ver el formato esperado. El procesamiento empieza cuando subís un archivo .xlsx.")
