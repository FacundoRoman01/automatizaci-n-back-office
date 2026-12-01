# Limpieza de ventas

Automatización de datos para preparar archivos de ventas para facturación. Se carga un Excel, se normalizan nombres, fechas, CUIT y montos; después se muestran los totales de neto e IVA y se descarga un nuevo libro con tres pestañas: **Resumen**, **Listo para facturar** y **Revisar errores**.

El proceso envía a revisión todas las filas que compartan un `id_venta`, verifica formato, prefijo y dígito de control del CUIT, y marca fechas inválidas o montos vacíos, cero o negativos. La verificación del CUIT es matemática; no consulta su existencia o estado en ARCA. El IVA se calcula al 21% sobre las ventas válidas.

## Cómo ejecutarlo

Desde la carpeta del proyecto, en Windows:

```powershell
py -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe -m streamlit run app.py
```

La app acepta archivos `.xlsx` con las columnas `id_venta`, `fecha`, `cliente`, `cuit`, `metodo_pago`, `monto_total` y `estado`. El archivo de ejemplo usa datos ficticios y está en `data/ventas_sucias.xlsx`.




## Estructura

- `app.py`: pantalla de carga, totales y descarga.
- `ventas/`: limpieza, validaciones y creación del Excel.
- `data/`: archivo de entrada de ejemplo.
- `salidas/`: ejemplo de archivo procesado.



<img width="1125" height="538" alt="image" src="https://github.com/user-attachments/assets/efb75437-6b71-4690-9d86-ea260226b07d" />

