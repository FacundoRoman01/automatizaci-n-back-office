# Limpieza de ventas

Automatización de datos para preparar archivos de ventas para revisión e importación. Se carga un Excel, se normalizan nombres, fechas y montos; después se muestran los totales de neto e IVA y se descarga un libro con **Resumen**, **Listo para facturar** y **Revisar errores**.

La app clasifica CUIT, CUIL y DNI; también permite ventas a Consumidor Final sin documento por debajo del tope configurado. La condición del receptor puede venir en `condicion_iva` o completarse con la opción de la barra lateral. Las filas duplicadas y las que no cumplen los controles van a revisión. El CUIT/CUIL se valida matemáticamente, sin consultar existencia o estado en ARCA. El cálculo de IVA al 21% es una regla de ejemplo.

## Cómo ejecutarlo

Desde la carpeta del proyecto, en Windows:

```powershell
py -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe -m streamlit run app.py
```

## Pruebas

Para ejecutar las pruebas automáticas en desarrollo:

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

GitHub Actions también ejecuta la suite en cada push y pull request.

La app acepta `.xlsx` con `id_venta`, `fecha`, `cliente`, `metodo_pago`, `monto_total` y `estado`, más una columna de identificación (`cuit`, `cuil` o `documento`). `tipo_documento` y `condicion_iva` son opcionales. El ejemplo usa identificadores sintéticos y está en `data/ventas_sucias.xlsx`.




## Estructura

- `app.py`: pantalla de carga, totales y descarga.
- `ventas/`: limpieza, validaciones y creación del Excel.
- `data/`: archivo de entrada de ejemplo.
- `salidas/`: ejemplo de archivo procesado.



<img width="1125" height="538" alt="image" src="https://github.com/user-attachments/assets/efb75437-6b71-4690-9d86-ea260226b07d" />

