"""Persistencia local para Gestor de Precios y Stock Pro."""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Iterable

DB_PATH = Path(__file__).resolve().parent / "inventario.db"


class _Connection(sqlite3.Connection):
    """Cierra también la conexión al salir de un bloque ``with``."""
    def __exit__(self, exc_type, exc_value, traceback):
        try:
            return super().__exit__(exc_type, exc_value, traceback)
        finally:
            self.close()


def _normalizar_codigo(codigo: object) -> str:
    return " ".join(str(codigo or "").strip().upper().split())


def conectar() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, factory=_Connection)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def inicializar_db() -> None:
    with conectar() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS productos (
                codigo TEXT PRIMARY KEY,
                producto TEXT NOT NULL,
                costo_actual REAL NOT NULL DEFAULT 0 CHECK(costo_actual >= 0),
                precio_venta REAL NOT NULL DEFAULT 0 CHECK(precio_venta >= 0),
                stock_actual INTEGER NOT NULL DEFAULT 0 CHECK(stock_actual >= 0),
                stock_minimo INTEGER NOT NULL DEFAULT 5 CHECK(stock_minimo >= 0)
            );
            CREATE TABLE IF NOT EXISTS ventas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fecha_hora TEXT NOT NULL,
                codigo_producto TEXT NOT NULL,
                cantidad INTEGER NOT NULL CHECK(cantidad > 0),
                precio_unitario REAL NOT NULL,
                total REAL NOT NULL,
                FOREIGN KEY(codigo_producto) REFERENCES productos(codigo)
            );
            CREATE INDEX IF NOT EXISTS idx_ventas_fecha ON ventas(fecha_hora);
        """)


def importar_maestro(filas: Iterable[dict], reemplazar: bool = False) -> int:
    """Importa un maestro. Si el código ya existe, conserva el stock salvo al reemplazar."""
    inicializar_db()
    n = 0
    with conectar() as conn:
        if reemplazar:
            conn.execute("DELETE FROM ventas")
            conn.execute("DELETE FROM productos")
        for f in filas:
            codigo = _normalizar_codigo(f.get("codigo", f.get("Codigo")))
            producto = str(f.get("producto", f.get("Producto", ""))).strip()
            if not codigo or not producto:
                continue
            costo = max(0.0, float(f.get("costo_actual", f.get("Costo", 0)) or 0))
            precio = max(0.0, float(f.get("precio_venta", f.get("Precio de Venta", costo)) or 0))
            stock = max(0, int(float(f.get("stock_actual", f.get("Stock Actual", 0)) or 0)))
            minimo = max(0, int(float(f.get("stock_minimo", f.get("Stock Minimo", 5)) or 0)))
            conn.execute("""INSERT INTO productos(codigo,producto,costo_actual,precio_venta,stock_actual,stock_minimo)
                VALUES(?,?,?,?,?,?) ON CONFLICT(codigo) DO UPDATE SET producto=excluded.producto,
                costo_actual=excluded.costo_actual, precio_venta=excluded.precio_venta,
                stock_actual=CASE WHEN ? THEN excluded.stock_actual ELSE productos.stock_actual END,
                stock_minimo=excluded.stock_minimo""", (codigo, producto, costo, precio, stock, minimo, int(reemplazar)))
            n += 1
    return n


def buscar_productos(consulta: str = "") -> list[dict]:
    inicializar_db()
    q = f"%{consulta.strip()}%"
    with conectar() as conn:
        rows = conn.execute("SELECT * FROM productos WHERE codigo LIKE ? OR producto LIKE ? ORDER BY producto", (q, q)).fetchall()
    return [dict(r) for r in rows]


def obtener_producto(codigo: str) -> dict | None:
    with conectar() as conn:
        row = conn.execute("SELECT * FROM productos WHERE codigo=?", (_normalizar_codigo(codigo),)).fetchone()
    return dict(row) if row else None


def actualizar_precio(codigo: str, producto: str, costo: float, precio: float) -> None:
    codigo = _normalizar_codigo(codigo)
    with conectar() as conn:
        conn.execute("""INSERT INTO productos(codigo,producto,costo_actual,precio_venta,stock_actual,stock_minimo)
            VALUES(?,?,?,?,0,5) ON CONFLICT(codigo) DO UPDATE SET producto=excluded.producto,
            costo_actual=excluded.costo_actual, precio_venta=excluded.precio_venta""",
            (codigo, producto.strip() or codigo, float(costo), float(precio)))


def agregar_producto(codigo: str, producto: str, costo: float = 0, precio: float = 0, stock_minimo: int = 5) -> None:
    codigo = _normalizar_codigo(codigo)
    with conectar() as conn:
        conn.execute("INSERT INTO productos(codigo,producto,costo_actual,precio_venta,stock_actual,stock_minimo) VALUES(?,?,?,?,0,?)",
                     (codigo, producto.strip(), costo, precio, stock_minimo))


def reponer_stock(codigo: str, cantidad: int) -> int:
    if cantidad <= 0:
        raise ValueError("La cantidad de reposición debe ser mayor que cero.")
    with conectar() as conn:
        cur = conn.execute("UPDATE productos SET stock_actual=stock_actual+? WHERE codigo=?", (cantidad, _normalizar_codigo(codigo)))
        if not cur.rowcount:
            raise ValueError("No se encontró el producto.")
        return conn.execute("SELECT stock_actual FROM productos WHERE codigo=?", (_normalizar_codigo(codigo),)).fetchone()[0]


def actualizar_stock_minimo(codigo: str, minimo: int) -> None:
    if minimo < 0:
        raise ValueError("El stock mínimo no puede ser negativo.")
    with conectar() as conn:
        cur = conn.execute("UPDATE productos SET stock_minimo=? WHERE codigo=?", (minimo, _normalizar_codigo(codigo)))
        if not cur.rowcount:
            raise ValueError("No se encontró el producto.")


def registrar_venta(codigo: str, cantidad: int) -> float:
    if cantidad <= 0:
        raise ValueError("La cantidad debe ser mayor que cero.")
    codigo = _normalizar_codigo(codigo)
    from datetime import datetime
    with conectar() as conn:
        producto = conn.execute("SELECT precio_venta,stock_actual FROM productos WHERE codigo=?", (codigo,)).fetchone()
        if not producto:
            raise ValueError("No se encontró el producto.")
        if producto["stock_actual"] < cantidad:
            raise ValueError(f"Stock insuficiente. Disponible: {producto['stock_actual']}.")
        precio = float(producto["precio_venta"])
        total = round(precio * cantidad, 2)
        conn.execute("UPDATE productos SET stock_actual=stock_actual-? WHERE codigo=?", (cantidad, codigo))
        conn.execute("INSERT INTO ventas(fecha_hora,codigo_producto,cantidad,precio_unitario,total) VALUES(?,?,?,?,?)",
                     (datetime.now().isoformat(timespec="seconds"), codigo, cantidad, precio, total))
    return total


def resumen_ventas_hoy() -> tuple[int, float]:
    from datetime import date
    with conectar() as conn:
        row = conn.execute("SELECT COALESCE(SUM(cantidad),0),COALESCE(SUM(total),0) FROM ventas WHERE date(fecha_hora)=?", (date.today().isoformat(),)).fetchone()
    return int(row[0]), float(row[1])

