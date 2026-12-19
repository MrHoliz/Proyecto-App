# Gestor de Precios y Stock Pro

Aplicación de escritorio para Windows para administrar listas de proveedor, inventario, reposiciones y ventas. Los archivos de datos se crean en la misma carpeta que la aplicación.

## Requisitos

Python 3.10 o posterior instalado y disponible como `python` en la terminal.

## Instalación y uso

Abre PowerShell en esta carpeta y ejecuta:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python generate_samples.py
python app.py
```

El generador crea `inventario.db` con 15 productos de ferretería y `lista_proveedor_nueva.xlsx` con variaciones de precios y dos códigos nuevos. Si PowerShell bloquea la activación del entorno virtual, puedes instalar y ejecutar con `python -m pip install -r requirements.txt` y `python app.py` directamente.

## Crear ejecutable de Windows

Con el entorno virtual activado, ejecuta:

```powershell
pyinstaller --noconfirm --clean --windowed --name "Gestor de Precios y Stock Pro" --collect-all customtkinter app.py
```

El ejecutable estará en `dist\Gestor de Precios y Stock Pro\Gestor de Precios y Stock Pro.exe`. La base de datos se genera en la carpeta del ejecutable cuando se ejecuta por primera vez. Para llevar datos de prueba, copia `inventario.db` junto al ejecutable. Conserva la carpeta completa creada por PyInstaller.

Para construir un único archivo ejecutable, puedes usar `--onefile` en el comando. En ese caso, guarda `inventario.db` junto al `.exe` para mantener los datos entre ejecuciones.

## Formato de listas proveedor

Las listas XLSX, CSV y PDF tabular deben tener encabezados para código (`Codigo`, `SKU` o equivalente) y costo (`Costo` o `Precio`). El nombre del producto es opcional. Los PDF se leen mediante tablas detectables, por lo que la extracción puede depender de la calidad y disposición del documento.

