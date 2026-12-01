from datetime import date
from io import BytesIO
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


def _activar_ejemplo():
    st.session_state["usar_ejemplo"] = True


def _usar_archivo_subido():
    st.session_state["usar_ejemplo"] = False


if "usar_ejemplo" not in st.session_state:
    st.session_state["usar_ejemplo"] = False

st.title("🧾 Limpieza de ventas")
st.write("Subí tu Excel o probá la demo con los datos de ejemplo.")

columna_carga, columna_acciones = st.columns([2, 1])
with columna_carga:
    archivo_subido = st.file_uploader(
        "Arrastrá el Excel de ventas aquí",
        type=["xlsx"],
        key="archivo_usuario",
        on_change=_usar_archivo_subido,
        help="Debe incluir id_venta, fecha, cliente, cuit, metodo_pago, monto_total y estado.",
    )

with columna_acciones:
    st.button(
        "⚡ Probar con datos de ejemplo",
        on_click=_activar_ejemplo,
        type="primary",
        use_container_width=True,
        disabled=not ARCHIVO_EJEMPLO.is_file(),
    )
    if ARCHIVO_EJEMPLO.is_file():
        st.download_button(
            "📥 Descargar Excel crudo de ejemplo",
            data=ARCHIVO_EJEMPLO.read_bytes(),
            file_name="ventas_sucias.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )
    else:
        st.caption("El archivo de ejemplo no está disponible.")


usar_ejemplo = st.session_state["usar_ejemplo"]
if usar_ejemplo and ARCHIVO_EJEMPLO.is_file():
    archivo_a_procesar = BytesIO(ARCHIVO_EJEMPLO.read_bytes())
    st.info("Estás viendo resultados con el archivo de ejemplo; sus datos son ficticios.")
elif archivo_subido is not None:
    archivo_a_procesar = archivo_subido
else:
    archivo_a_procesar = None


if archivo_a_procesar is not None:
    try:
        with st.spinner("Validando ventas y preparando el Excel…"):
            validas, errores = procesar_ventas(archivo_a_procesar)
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
    st.info("Elegí un archivo .xlsx o probá la demo con los datos de ejemplo.")
