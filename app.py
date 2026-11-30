from datetime import date

import pandas as pd
import streamlit as st

from ventas import crear_excel_limpio, procesar_ventas


st.set_page_config(
    page_title="Limpieza de ventas",
    page_icon="🧾",
    layout="centered",
)

st.title("🧾 Limpieza de ventas")
st.write("Subí el Excel de ventas para validar los datos y preparar el archivo para facturación.")

archivo = st.file_uploader(
    "Arrastrá el Excel sucio aquí",
    type=["xlsx"],
    help="El archivo debe contener id_venta, fecha, cliente, cuit, metodo_pago, monto_total y estado.",
)

if archivo is not None:
    try:
        with st.spinner("Validando ventas y preparando el Excel…"):
            validas, errores = procesar_ventas(archivo)
            excel_limpio = crear_excel_limpio(validas, errores)

        st.success("Archivo procesado. Revisá los totales antes de descargarlo.")
        st.subheader("Vista previa de totales")
        total_neto = float(validas["neto_gravado"].sum()) if not validas.empty else 0.0
        total_iva = float(validas["iva_21"].sum()) if not validas.empty else 0.0
        c1, c2, c3 = st.columns(3)
        c1.metric("Neto gravado", f"$ {total_neto:,.2f}")
        c2.metric("IVA 21%", f"$ {total_iva:,.2f}")
        c3.metric("Filas para revisar", f"{len(errores)}")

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
        st.caption("El archivo descargado incluye las pestañas Resumen, Listo para facturar y Revisar errores.")
    except Exception as exc:
        st.error(f"No se pudo procesar el archivo: {exc}")
else:
    st.info("Elegí o arrastrá un archivo Excel para comenzar.")
