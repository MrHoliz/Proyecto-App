# Proyecto-App

Gestor de precios, inventario y ventas para Windows. El programa se entrega como un único archivo: **Proyecto-App.exe**, con Python y las dependencias incluidos.

## Descargar y usar

Abre [la última versión](https://github.com/MrHoliz/Proyecto-App/releases/latest) y descarga **Proyecto-App.exe**. Guárdalo en una carpeta donde puedas escribir, por ejemplo Descargas o Documentos, y ábrelo con doble clic. No hace falta instalar Python.

La base de datos se guarda en `%LOCALAPPDATA%\\Proyecto-App\\inventario.db` y los reportes en `%LOCALAPPDATA%\\Proyecto-App\\Reportes`. Si había una base de datos junto a una versión anterior del ejecutable, se copia automáticamente al primer inicio.

Cuando se publica una versión nueva, al abrir la app aparece una pregunta para instalarla. Puedes aceptar o rechazarla; si la rechazas, volverá a preguntarte en la próxima apertura. La descarga se verifica con SHA-256 antes de reemplazar el ejecutable. Las actualizaciones necesitan conexión a Internet y que el repositorio y sus versiones sean públicos.

## Publicar una actualización

Haz los cambios en `main` y aumenta `VERSION` en [version.py](version.py), por ejemplo de `1.0.0` a `1.0.1`. GitHub Actions construye el ejecutable para Windows y publica una nueva versión con el archivo y su SHA-256. Si el número de versión ya existe, el flujo no reemplaza la versión publicada.

## Compilar manualmente en Windows

Con Python 3.12 instalado, abre PowerShell en la raíz del repositorio y ejecuta:

```powershell
.\\build.ps1
```

El resultado estará en `dist\\Proyecto-App.exe`. El archivo se puede copiar y ejecutar por sí solo.

## Desarrollo local

Con Python 3.12:

```powershell
python -m venv .venv
.\\.venv\\Scripts\\python.exe -m pip install -r requirements.txt
.\\.venv\\Scripts\\python.exe app.py
```

Las listas del proveedor pueden ser XLSX, CSV o PDF tabular y deben incluir columnas de código y costo o precio.
