"""Lectura y normalización de listas de proveedores y reportes."""
from __future__ import annotations

from pathlib import Path
import re
import pandas as pd


def normalizar_codigo(valor: object) -> str:
    return " ".join(str(valor or "").strip().upper().split())


def _clave(valor: object) -> str:
    return re.sub(r"[^a-z0-9]", "", str(valor).lower().replace("í", "i").replace("ó", "o").replace("á", "a").replace("é", "e").replace("ú", "u"))


def leer_lista(ruta: str | Path) -> pd.DataFrame:
    ruta = Path(ruta)
    ext = ruta.suffix.lower()
    if ext in (".xlsx", ".xls"):
        df = pd.read_excel(ruta, dtype=str)
    elif ext == ".csv":
        try:
            df = pd.read_csv(ruta, dtype=str, sep=None, engine="python", encoding="utf-8-sig")
        except UnicodeDecodeError:
            df = pd.read_csv(ruta, dtype=str, sep=None, engine="python", encoding="latin-1")
    elif ext == ".pdf":
        import pdfplumber
        data = []
        with pdfplumber.open(ruta) as pdf:
            for page in pdf.pages:
                data.extend(page.extract_tables() or [])
        if not data:
            raise ValueError("No se detectaron tablas en el PDF. Prueba con una lista Excel o CSV.")
        rows = [row for table in data for row in table if row and any(cell for cell in row)]
        df = pd.DataFrame(rows[1:], columns=rows[0])
    else:
        raise ValueError("Formato no admitido. Selecciona .xlsx, .csv o .pdf.")
    mapping = {}
    for col in df.columns:
        k = _clave(col)
        if k in {"codigo", "cod", "sku", "codigoproducto"}: mapping[col] = "codigo"
        elif k in {"producto", "descripcion", "articulo", "nombre", "product"}: mapping[col] = "producto"
        elif k in {"costo", "precio", "cost", "precioneto", "costoneto"}: mapping[col] = "costo"
    df = df.rename(columns=mapping)
    if "codigo" not in df or "costo" not in df:
        raise ValueError("La lista debe incluir columnas de código y costo/precio.")
    if "producto" not in df:
        df["producto"] = df["codigo"]
    df["codigo"] = df["codigo"].map(normalizar_codigo)
    df["producto"] = df["producto"].fillna("").astype(str).str.strip()
    df["costo"] = df["costo"].map(_numero)
    df = df[(df.codigo != "") & df.costo.notna()]
    if df.empty:
        raise ValueError("No se encontraron filas válidas con código y precio.")
    return df[["codigo", "producto", "costo"]].drop_duplicates("codigo", keep="last").reset_index(drop=True)


def _numero(valor: object) -> float | None:
    if valor is None or pd.isna(valor): return None
    s = str(valor).strip().replace("$", "").replace("ARS", "").replace(" ", "")
    if not s: return None
    # Interpreta 1.234,56 y 1234.56, además de precios enteros.
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    try: return float(s)
    except ValueError: return None


def procesar_lista(ruta: str | Path, productos_actuales: list[dict], sin_iva: bool, margen: float) -> tuple[pd.DataFrame, dict]:
    if margen < 0: raise ValueError("El margen debe ser igual o mayor que cero.")
    proveedor = leer_lista(ruta)
    actuales = {normalizar_codigo(p["codigo"]): p for p in productos_actuales}
    filas = []
    for row in proveedor.to_dict("records"):
        codigo, nombre = row["codigo"], row["producto"]
        costo = float(row["costo"]) * (1.21 if sin_iva else 1.0)
        viejo = actuales.get(codigo)
        costo_anterior = float(viejo["costo_actual"]) if viejo else None
        nuevo = viejo is None
        diferencia = None if nuevo or not costo_anterior else (costo - costo_anterior) / costo_anterior * 100
        estado = "Producto Nuevo" if nuevo else "Subió" if diferencia > 0.005 else "Bajó" if diferencia < -0.005 else "Sin cambios"
        filas.append({"Codigo": codigo, "Producto": nombre or (viejo["producto"] if viejo else codigo),
                      "Costo anterior": costo_anterior, "Costo nuevo": round(costo, 2),
                      "Precio de venta": round(costo * (1 + margen / 100), 2),
                      "Diferencia_%": round(diferencia, 2) if diferencia is not None else None, "Estado": estado})
    df = pd.DataFrame(filas)
    cambios = df[df.Estado != "Producto Nuevo"]
    resumen = {"actualizados": len(cambios), "aumento_promedio": float(cambios["Diferencia_%"].dropna().mean()) if cambios["Diferencia_%"].notna().any() else 0.0,
               "nuevos": int((df.Estado == "Producto Nuevo").sum())}
    return df, resumen


def exportar_reporte(df: pd.DataFrame, destino: str | Path) -> Path:
    destino = Path(destino)
    with pd.ExcelWriter(destino, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Precios")
        ws = writer.sheets["Precios"]
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        from openpyxl.styles import Font, PatternFill, Alignment
        from openpyxl.utils import get_column_letter
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="17365D")
            cell.alignment = Alignment(horizontal="center")
        for col_idx, col in enumerate(df.columns, start=1):
            width = min(36, max(12, max((len(str(x)) for x in [col, *df[col].fillna("").astype(str).tolist()]), default=12) + 2))
            ws.column_dimensions[get_column_letter(col_idx)].width = width
            if col in {"Costo anterior", "Costo nuevo", "Precio de venta"}:
                for cell in ws[get_column_letter(col_idx)][1:]: cell.number_format = '"$" #,##0.00'
            elif col == "Diferencia_%":
                for cell in ws[get_column_letter(col_idx)][1:]: cell.number_format = '0.00"%"'
    return destino

