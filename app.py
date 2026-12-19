"""Interfaz dashboard para Gestor de Precios y Stock Pro."""
from __future__ import annotations

import os
import subprocess
import sys
import tkinter as tk
from datetime import date
from pathlib import Path
from tkinter import filedialog, messagebox
import threading

import customtkinter as ctk

import database as db
from processor import procesar_lista, exportar_reporte
from paths import REPORT_DIR
from updates import check_for_update, install_update

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

BG = "#0f172a"
SIDEBAR = "#111827"
CARD = "#1e293b"
CARD_ALT = "#202c3d"
BORDER = "#334155"
TEXT = "#f1f5f9"
MUTED = "#94a3b8"
BLUE = "#4f46e5"
BLUE_HOVER = "#4338ca"
GREEN = "#059669"
GREEN_HOVER = "#047857"
AMBER = "#d97706"
RED = "#dc2626"


class GestorApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        db.inicializar_db()
        self.title("Gestor Pro | Precios y Stock")
        self.geometry("1200x760")
        self.minsize(1000, 650)
        self._centrar_ventana()
        self.configure(fg_color=BG)
        self.archivo: str | None = None
        self.reporte_dir = REPORT_DIR
        self.resultados: list[dict] = []
        self.producto_stock: str | None = None
        self.producto_caja: dict | None = None
        self.solo_stock_bajo = False
        self._montar_shell()
        self._crear_vistas()
        self.mostrar_vista("Actualizar Precios")
        self.refrescar_stock()
        self.refrescar_resumen()
        self.after(800, self._buscar_actualizacion)

    def _buscar_actualizacion(self):
        threading.Thread(target=self._consultar_actualizacion, daemon=True).start()

    def _consultar_actualizacion(self):
        try:
            release = check_for_update()
        except Exception:
            return
        if release:
            self.after(0, lambda: self._ofrecer_actualizacion(release))

    def _ofrecer_actualizacion(self, release):
        if messagebox.askyesno(
            "Actualización disponible",
            f"Hay una nueva versión de Proyecto-App ({release['version']}).\n"
            "¿Quieres descargarla e instalarla ahora?\n\n"
            "Si eliges No, volveré a recordártelo la próxima vez que abras la app.",
            parent=self,
        ):
            threading.Thread(target=self._instalar_actualizacion, args=(release,), daemon=True).start()

    def _instalar_actualizacion(self, release):
        try:
            install_update(release)
        except Exception as exc:
            self.after(0, lambda: messagebox.showerror("Actualización fallida", str(exc), parent=self))
            return
        self.after(0, self.destroy)

    def _centrar_ventana(self):
        self.update_idletasks()
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry(f"1200x760+{max(0,(sw-1200)//2)}+{max(0,(sh-760)//2)}")

    def _montar_shell(self):
        self.grid_columnconfigure(0, weight=0, minsize=220)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.sidebar = ctk.CTkFrame(self, width=220, corner_radius=0, fg_color=SIDEBAR)
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)
        self.sidebar.grid_rowconfigure(5, weight=1)
        brand = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        brand.grid(row=0, column=0, sticky="ew", padx=18, pady=(26, 32))
        icon = ctk.CTkLabel(brand, text="G", width=40, height=40, corner_radius=12, fg_color=BLUE,
                            text_color="white", font=ctk.CTkFont(size=22, weight="bold"))
        icon.grid(row=0, column=0, rowspan=2, padx=(0, 11))
        ctk.CTkLabel(brand, text="Gestor Pro", text_color=TEXT,
                     font=ctk.CTkFont(size=18, weight="bold")).grid(row=0, column=1, sticky="sw")
        ctk.CTkLabel(brand, text="PRECIOS Y STOCK", text_color=MUTED,
                     font=ctk.CTkFont(size=10, weight="bold")).grid(row=1, column=1, sticky="nw", pady=(2, 0))
        ctk.CTkLabel(self.sidebar, text="MENÚ PRINCIPAL", text_color="#64748b",
                     font=ctk.CTkFont(size=10, weight="bold")).grid(row=1, column=0, sticky="w", padx=20, pady=(0, 9))
        self.nav_buttons = {}
        for row, (name, glyph) in enumerate((("Actualizar Precios", "↻"), ("Inventario y Stock", "▦"), ("Caja Rápida", "$")), start=2):
            btn = ctk.CTkButton(self.sidebar, text=f"  {glyph}    {name}", anchor="w", height=45,
                                corner_radius=10, border_spacing=12, fg_color="transparent",
                                hover_color="#1f2937", text_color="#cbd5e1",
                                font=ctk.CTkFont(size=13, weight="bold"),
                                command=lambda n=name: self.mostrar_vista(n))
            btn.grid(row=row, column=0, sticky="ew", padx=12, pady=4)
            self.nav_buttons[name] = btn
        foot = ctk.CTkFrame(self.sidebar, fg_color="#172033", corner_radius=12, border_width=1, border_color="#263449")
        foot.grid(row=6, column=0, sticky="ew", padx=12, pady=(10, 18))
        ctk.CTkLabel(foot, text="ESTADO DEL INVENTARIO", text_color=MUTED,
                     font=ctk.CTkFont(size=9, weight="bold")).pack(anchor="w", padx=12, pady=(11, 3))
        self.sidebar_total = ctk.CTkLabel(foot, text="0 productos", text_color=TEXT,
                                          font=ctk.CTkFont(size=13, weight="bold"))
        self.sidebar_total.pack(anchor="w", padx=12)
        self.sidebar_alertas = ctk.CTkLabel(foot, text="0 stock bajo", text_color="#fca5a5",
                                            font=ctk.CTkFont(size=11))
        self.sidebar_alertas.pack(anchor="w", padx=12, pady=(1, 11))
        self.main = ctk.CTkFrame(self, fg_color=BG, corner_radius=0)
        self.main.grid(row=0, column=1, sticky="nsew")
        self.main.grid_rowconfigure(1, weight=1)
        self.main.grid_columnconfigure(0, weight=1)
        self.header = ctk.CTkFrame(self.main, fg_color="transparent", height=86)
        self.header.grid(row=0, column=0, sticky="ew", padx=28, pady=(16, 2))
        self.header.grid_columnconfigure(0, weight=1)
        self.page_title = ctk.CTkLabel(self.header, text="", text_color=TEXT,
                                       font=ctk.CTkFont(size=24, weight="bold"))
        self.page_title.grid(row=0, column=0, sticky="sw")
        self.page_subtitle = ctk.CTkLabel(self.header, text="", text_color=MUTED,
                                          font=ctk.CTkFont(size=13))
        self.page_subtitle.grid(row=1, column=0, sticky="nw", pady=(3, 0))
        self.page_body = ctk.CTkFrame(self.main, fg_color="transparent")
        self.page_body.grid(row=1, column=0, sticky="nsew", padx=22, pady=(0, 20))
        self.page_body.grid_columnconfigure(0, weight=1)
        self.page_body.grid_rowconfigure(0, weight=1)

    def _crear_vistas(self):
        self.views = {}
        self._crear_precios()
        self._crear_stock()
        self._crear_caja()

    def mostrar_vista(self, nombre):
        for key, view in self.views.items():
            if key == nombre:
                view.grid(row=0, column=0, sticky="nsew")
                self.nav_buttons[key].configure(fg_color="#312e81", hover_color="#3730a3", text_color="white")
            else:
                view.grid_forget()
                self.nav_buttons[key].configure(fg_color="transparent", hover_color="#1f2937", text_color="#cbd5e1")
        subtitles = {
            "Actualizar Precios": "Importa la lista del proveedor y revisa el impacto antes de actualizar.",
            "Inventario y Stock": "Consulta existencias, identifica alertas y administra reposiciones.",
            "Caja Rápida": "Registra ventas con disponibilidad y total siempre a la vista.",
        }
        self.page_title.configure(text=nombre)
        self.page_subtitle.configure(text=subtitles[nombre])

    def _card(self, parent, **kwargs):
        return ctk.CTkFrame(parent, fg_color=CARD, corner_radius=12, border_width=1,
                            border_color=BORDER, **kwargs)

    def _section_title(self, parent, title, detail=""):
        ctk.CTkLabel(parent, text=title, text_color=TEXT,
                     font=ctk.CTkFont(size=15, weight="bold")).pack(anchor="w", padx=18, pady=(16, 0))
        if detail:
            ctk.CTkLabel(parent, text=detail, text_color=MUTED,
                         font=ctk.CTkFont(size=11)).pack(anchor="w", padx=18, pady=(3, 8))

    def _crear_precios(self):
        view = ctk.CTkScrollableFrame(self.page_body, fg_color="transparent", corner_radius=0)
        view.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="kpi")
        self.views["Actualizar Precios"] = view
        kpi_info = [("Total productos", "0", "En catálogo", BLUE),
                    ("Actualizados", "—", "En este proceso", "#38bdf8"),
                    ("Aumento promedio", "—", "Variación de costo", AMBER),
                    ("Productos nuevos", "—", "Se agregarán al catálogo", GREEN)]
        self.kpi_values = {}
        for col, (label, initial, hint, accent) in enumerate(kpi_info):
            card = self._card(view)
            card.grid(row=0, column=col, sticky="ew", padx=5, pady=(1, 12))
            ctk.CTkLabel(card, text=label, text_color=MUTED, font=ctk.CTkFont(size=11, weight="bold")).pack(anchor="w", padx=15, pady=(13, 2))
            number = ctk.CTkLabel(card, text=initial, text_color=accent, font=ctk.CTkFont(size=24, weight="bold"))
            number.pack(anchor="w", padx=15)
            ctk.CTkLabel(card, text=hint, text_color="#64748b", font=ctk.CTkFont(size=10)).pack(anchor="w", padx=15, pady=(0, 12))
            self.kpi_values[label] = number
        config = self._card(view)
        config.grid(row=1, column=0, columnspan=4, sticky="ew", padx=5, pady=5)
        config.grid_columnconfigure((0, 1), weight=1, uniform="setup")
        ctk.CTkLabel(config, text="Preparar actualización", text_color=TEXT,
                     font=ctk.CTkFont(size=15, weight="bold")).grid(row=0, column=0, columnspan=2, sticky="w", padx=18, pady=(16, 0))
        ctk.CTkLabel(config, text="Sigue los pasos para cargar y aplicar la lista del proveedor.", text_color=MUTED,
                     font=ctk.CTkFont(size=11)).grid(row=0, column=0, columnspan=2, sticky="w", padx=18, pady=(39, 0))
        left = ctk.CTkFrame(config, fg_color="transparent")
        left.grid(row=1, column=0, sticky="nsew", padx=(18, 8), pady=(13, 12))
        ctk.CTkLabel(left, text="PASO 1  ·  ARCHIVO DEL PROVEEDOR", text_color="#cbd5e1",
                     font=ctk.CTkFont(size=10, weight="bold")).pack(anchor="w", pady=(0, 8))
        drop = ctk.CTkFrame(left, fg_color="#172033", corner_radius=10, border_width=1, border_color=BORDER)
        drop.pack(fill="x")
        self.archivo_label = ctk.CTkLabel(drop, text="Aún no seleccionaste una lista", text_color=MUTED,
                                          anchor="w", font=ctk.CTkFont(size=12))
        self.archivo_label.pack(fill="x", padx=13, pady=(12, 7))
        ctk.CTkButton(drop, text="Elegir archivo (.xlsx, .csv, .pdf)", command=self.seleccionar_archivo,
                      height=35, fg_color="#334155", hover_color="#475569").pack(anchor="w", padx=10, pady=(0, 10))
        right = ctk.CTkFrame(config, fg_color="transparent")
        right.grid(row=1, column=1, sticky="nsew", padx=(8, 18), pady=(13, 12))
        ctk.CTkLabel(right, text="PASO 2  ·  REGLAS DE PRECIO", text_color="#cbd5e1",
                     font=ctk.CTkFont(size=10, weight="bold")).pack(anchor="w", pady=(0, 8))
        rulebox = ctk.CTkFrame(right, fg_color="#172033", corner_radius=10)
        rulebox.pack(fill="x")
        self.sin_iva = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(rulebox, text="El precio viene sin IVA  ·  sumar 21%", variable=self.sin_iva,
                        checkbox_width=18, checkbox_height=18).pack(anchor="w", padx=13, pady=(12, 8))
        marginrow = ctk.CTkFrame(rulebox, fg_color="transparent")
        marginrow.pack(fill="x", padx=13, pady=(1, 12))
        ctk.CTkLabel(marginrow, text="Margen de ganancia", text_color="#cbd5e1").pack(side="left")
        self.margen = ctk.CTkEntry(marginrow, width=70, height=32, justify="center")
        self.margen.insert(0, "35")
        self.margen.pack(side="right")
        ctk.CTkLabel(marginrow, text="%", text_color=MUTED).pack(side="right", padx=5)
        ctk.CTkLabel(config, text="PASO 3  ·  PROCESAR Y REVISAR", text_color="#cbd5e1",
                     font=ctk.CTkFont(size=10, weight="bold")).grid(row=2, column=0, sticky="w", padx=18, pady=(2, 8))
        actions = ctk.CTkFrame(config, fg_color="transparent")
        actions.grid(row=3, column=0, columnspan=2, sticky="ew", padx=18, pady=(0, 16))
        ctk.CTkButton(actions, text="Procesar y Actualizar Precios", height=42, fg_color=BLUE,
                      hover_color=BLUE_HOVER, font=ctk.CTkFont(size=13, weight="bold"),
                      command=self.procesar).pack(side="left")
        self.abrir_reporte = ctk.CTkButton(actions, text="Abrir carpeta del reporte", height=42,
                                           fg_color="#334155", hover_color="#475569",
                                           command=self.abrir_carpeta, state="disabled")
        self.abrir_reporte.pack(side="left", padx=9)
        self.estado_proceso = ctk.CTkLabel(actions, text="", text_color=MUTED, anchor="e")
        self.estado_proceso.pack(side="right", fill="x", expand=True)
        preview = self._card(view)
        preview.grid(row=2, column=0, columnspan=4, sticky="ew", padx=5, pady=(5, 1))
        self._section_title(preview, "Vista previa de resultados", "Los cambios procesados más recientes aparecen aquí.")
        self.preview_scroll = ctk.CTkScrollableFrame(preview, fg_color="#172033", corner_radius=9, height=190)
        self.preview_scroll.pack(fill="both", expand=True, padx=12, pady=(1, 13))
        self._dibujar_preview([])

    def seleccionar_archivo(self):
        ruta = filedialog.askopenfilename(filetypes=[("Listas de proveedor", "*.xlsx *.csv *.pdf"), ("Todos los archivos", "*.*")])
        if ruta:
            self.archivo = ruta
            self.archivo_label.configure(text=Path(ruta).name, text_color=TEXT)

    def procesar(self):
        if not self.archivo:
            messagebox.showwarning("Falta archivo", "Selecciona una lista de proveedor primero.")
            return
        try:
            margen = float(self.margen.get().strip().replace(",", "."))
            existentes = db.buscar_productos()
            df, resumen = procesar_lista(self.archivo, existentes, self.sin_iva.get(), margen)
            self.resultados = df.to_dict("records")
            for r in self.resultados:
                db.actualizar_precio(r["Codigo"], r["Producto"], r["Costo nuevo"], r["Precio de venta"])
            salida = self.reporte_dir / f"Lista_Actualizada_{date.today().isoformat()}.xlsx"
            exportar_reporte(df, salida)
            self.kpi_values["Total productos"].configure(text=str(len(db.buscar_productos())))
            self.kpi_values["Actualizados"].configure(text=str(resumen["actualizados"]))
            self.kpi_values["Aumento promedio"].configure(text=f"{resumen['aumento_promedio']:.1f}%")
            self.kpi_values["Productos nuevos"].configure(text=str(resumen["nuevos"]))
            self._dibujar_preview(self.resultados)
            self.estado_proceso.configure(text=f"Reporte · {salida.name}", text_color="#86efac")
            self.abrir_reporte.configure(state="normal")
            self.refrescar_stock()
            messagebox.showinfo("Actualización finalizada", f"Se actualizaron los precios.\nReporte guardado en:\n{salida}")
        except Exception as exc:
            messagebox.showerror("No se pudo procesar", str(exc))

    def _dibujar_preview(self, rows):
        for w in self.preview_scroll.winfo_children(): w.destroy()
        cols = [("Código", 0.9), ("Producto", 2.1), ("Costo anterior", 1.2), ("Costo nuevo", 1.2), ("Diferencia %", 1), ("Estado", 1.1)]
        for i, (label, weight) in enumerate(cols):
            self.preview_scroll.grid_columnconfigure(i, weight=max(1, int(weight * 10)))
            ctk.CTkLabel(self.preview_scroll, text=label.upper(), text_color=MUTED,
                         font=ctk.CTkFont(size=9, weight="bold"), anchor="w").grid(row=0, column=i, sticky="ew", padx=8, pady=8)
        for rownum, row in enumerate(rows[-40:], start=1):
            if rownum % 2 == 0:
                bg = ctk.CTkFrame(self.preview_scroll, fg_color="#1b2738", corner_radius=5)
                bg.grid(row=rownum, column=0, columnspan=6, sticky="ew", padx=2, pady=1)
            estado = row["Estado"]
            color = AMBER if estado == "Subió" else GREEN if estado == "Bajó" else BLUE if estado == "Producto Nuevo" else "#64748b"
            values = [row["Codigo"], row["Producto"], "—" if row["Costo anterior"] is None else f"${row['Costo anterior']:,.2f}",
                      f"${row['Costo nuevo']:,.2f}", "—" if row["Diferencia_%"] is None else f"{row['Diferencia_%']:+.2f}%", estado]
            for col, value in enumerate(values):
                ctk.CTkLabel(self.preview_scroll, text=value, text_color=color if col == 5 else TEXT,
                             font=ctk.CTkFont(size=11, weight="bold" if col == 5 else "normal"),
                             anchor="w").grid(row=rownum, column=col, sticky="ew", padx=8, pady=6)
        if not rows:
            ctk.CTkLabel(self.preview_scroll, text="Selecciona una lista para ver aquí los productos y sus variaciones.",
                         text_color="#64748b").grid(row=1, column=0, columnspan=6, sticky="w", padx=8, pady=12)

    def abrir_carpeta(self):
        try:
            if sys.platform == "win32": os.startfile(str(self.reporte_dir))
            elif sys.platform == "darwin": subprocess.Popen(["open", str(self.reporte_dir)])
            else: subprocess.Popen(["xdg-open", str(self.reporte_dir)])
        except Exception as exc:
            messagebox.showerror("Error", f"No se pudo abrir la carpeta.\n{exc}")

    def _crear_stock(self):
        view = ctk.CTkFrame(self.page_body, fg_color="transparent")
        view.grid_columnconfigure(0, weight=1)
        view.grid_rowconfigure(1, weight=1)
        self.views["Inventario y Stock"] = view
        top = self._card(view)
        top.grid(row=0, column=0, sticky="ew", padx=5, pady=(1, 9))
        row = ctk.CTkFrame(top, fg_color="transparent")
        row.pack(fill="x", padx=13, pady=12)
        self.busqueda = ctk.CTkEntry(row, placeholder_text="Buscar por código o nombre de producto…", height=38)
        self.busqueda.pack(side="left", fill="x", expand=True, padx=(0, 9))
        self.busqueda.bind("<KeyRelease>", lambda _e: self.refrescar_stock())
        self.stock_filter_btn = ctk.CTkButton(row, text="Solo stock bajo", height=38, fg_color="#334155",
                                              hover_color="#475569", command=self.alternar_filtro_stock)
        self.stock_filter_btn.pack(side="left")
        tablecard = self._card(view)
        tablecard.grid(row=1, column=0, sticky="nsew", padx=5, pady=5)
        tablecard.grid_rowconfigure(2, weight=1)
        tablecard.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(tablecard, text="Productos", text_color=TEXT,
                     font=ctk.CTkFont(size=15, weight="bold")).grid(row=0, column=0, sticky="w", padx=18, pady=(16, 0))
        ctk.CTkLabel(tablecard, text="Selecciona una fila para editar stock o su nivel mínimo.", text_color=MUTED,
                     font=ctk.CTkFont(size=11)).grid(row=1, column=0, sticky="w", padx=18, pady=(3, 8))
        self.stock_table = ctk.CTkScrollableFrame(tablecard, fg_color="#172033", corner_radius=9)
        self.stock_table.grid(row=2, column=0, sticky="nsew", padx=12, pady=(2, 12))
        self.stock_table.grid_columnconfigure(1, weight=1)
        controls = self._card(view)
        controls.grid(row=2, column=0, sticky="ew", padx=5, pady=(9, 1))
        self.stock_selection = ctk.CTkLabel(controls, text="Selecciona un producto de la tabla", text_color=MUTED,
                                              font=ctk.CTkFont(size=12, weight="bold"))
        self.stock_selection.pack(side="left", padx=16, pady=14, fill="x", expand=True)
        self.reponer_cant = ctk.CTkEntry(controls, width=90, placeholder_text="Cantidad", height=34)
        self.reponer_cant.pack(side="left", padx=5)
        ctk.CTkButton(controls, text="＋ Reponer", width=105, height=34, fg_color=GREEN,
                      hover_color=GREEN_HOVER, command=self.reponer).pack(side="left", padx=5)
        self.minimo = ctk.CTkEntry(controls, width=90, placeholder_text="Mínimo", height=34)
        self.minimo.pack(side="left", padx=5)
        ctk.CTkButton(controls, text="Guardar mínimo", width=125, height=34, fg_color="#334155",
                      hover_color="#475569", command=self.guardar_minimo).pack(side="left", padx=(5, 12))

    def alternar_filtro_stock(self):
        self.solo_stock_bajo = not self.solo_stock_bajo
        self.stock_filter_btn.configure(text="Ver todos" if self.solo_stock_bajo else "Solo stock bajo",
                                        fg_color=AMBER if self.solo_stock_bajo else "#334155")
        self.refrescar_stock()

    def refrescar_stock(self):
        if not hasattr(self, "stock_table"): return
        for widget in self.stock_table.winfo_children(): widget.destroy()
        headers = ["Código", "Producto", "Costo", "Precio venta", "Stock", "Stock mín.", "Estado"]
        for col, label in enumerate(headers):
            ctk.CTkLabel(self.stock_table, text=label.upper(), text_color=MUTED,
                         font=ctk.CTkFont(size=9, weight="bold"), anchor="w").grid(row=0, column=col, sticky="ew", padx=8, pady=9)
        q = self.busqueda.get() if hasattr(self, "busqueda") else ""
        products = db.buscar_productos(q)
        if self.solo_stock_bajo:
            products = [p for p in products if p["stock_actual"] <= p["stock_minimo"]]
        for i, p in enumerate(products, start=1):
            low = p["stock_actual"] <= p["stock_minimo"]
            bg = "#1e293b" if i % 2 else "#223047"
            vals = [p["codigo"], p["producto"], f"${p['costo_actual']:,.2f}", f"${p['precio_venta']:,.2f}",
                    str(p["stock_actual"]), str(p["stock_minimo"]), "Stock Bajo" if low else "OK"]
            for col, val in enumerate(vals):
                fg = RED if low and col == 6 else GREEN if col == 6 else bg
                btn = ctk.CTkButton(self.stock_table, text=val, anchor="w", height=34, corner_radius=5,
                                    fg_color=fg, hover_color="#334155" if col == 6 else "#334155",
                                    text_color="white" if col == 6 else TEXT,
                                    font=ctk.CTkFont(size=11, weight="bold" if col == 6 else "normal"),
                                    command=lambda prod=p: self.seleccionar_stock(prod))
                btn.grid(row=i, column=col, sticky="ew", padx=2, pady=1)
        if not products:
            ctk.CTkLabel(self.stock_table, text="No hay productos para mostrar.", text_color=MUTED).grid(row=1, column=0, columnspan=7, padx=10, pady=20)
        for col in (0, 2, 3, 4, 5, 6): self.stock_table.grid_columnconfigure(col, weight=0)
        self.stock_table.grid_columnconfigure(1, weight=1)
        if hasattr(self, "sidebar_total"):
            allp = db.buscar_productos()
            alerts = sum(p["stock_actual"] <= p["stock_minimo"] for p in allp)
            self.sidebar_total.configure(text=f"{len(allp)} productos")
            self.sidebar_alertas.configure(text=f"{alerts} en stock bajo")
        if hasattr(self, "kpi_values"):
            self.kpi_values["Total productos"].configure(text=str(len(db.buscar_productos())))

    def seleccionar_stock(self, prod):
        self.producto_stock = prod["codigo"]
        self.stock_selection.configure(text=f"{prod['codigo']}  ·  {prod['producto']}  ·  Stock {prod['stock_actual']}", text_color=TEXT)
        self.minimo.delete(0, "end")
        self.minimo.insert(0, str(prod["stock_minimo"]))

    def reponer(self):
        try:
            if not self.producto_stock: raise ValueError("Selecciona un producto de la tabla.")
            db.reponer_stock(self.producto_stock, int(self.reponer_cant.get()))
            self.reponer_cant.delete(0, "end")
            self.refrescar_stock()
            self.seleccionar_stock(db.obtener_producto(self.producto_stock))
        except Exception as exc: messagebox.showerror("No se pudo reponer", str(exc))

    def guardar_minimo(self):
        try:
            if not self.producto_stock: raise ValueError("Selecciona un producto de la tabla.")
            db.actualizar_stock_minimo(self.producto_stock, int(self.minimo.get()))
            self.refrescar_stock()
            self.seleccionar_stock(db.obtener_producto(self.producto_stock))
        except Exception as exc: messagebox.showerror("No se pudo guardar", str(exc))

    def _crear_caja(self):
        view = ctk.CTkFrame(self.page_body, fg_color="transparent")
        view.grid_columnconfigure((0, 1), weight=1, uniform="checkout")
        view.grid_rowconfigure(0, weight=1)
        self.views["Caja Rápida"] = view
        left = self._card(view)
        left.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)
        left.grid_rowconfigure(2, weight=1)
        left.grid_columnconfigure(0, weight=1)
        self._section_title(left, "Agregar productos", "Busca por nombre o código y selecciona un artículo.")
        self.caja_busqueda = ctk.CTkEntry(left, placeholder_text="Buscar producto…", height=39)
        self.caja_busqueda.pack(fill="x", padx=16, pady=(4, 10))
        self.caja_busqueda.bind("<KeyRelease>", self.buscar_caja)
        self.caja_resultados = ctk.CTkScrollableFrame(left, fg_color="#172033", corner_radius=9)
        self.caja_resultados.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self._dibujar_resultados_caja([])
        right = ctk.CTkFrame(view, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew", padx=5, pady=5)
        right.grid_columnconfigure(0, weight=1)
        ticket = self._card(right)
        ticket.pack(fill="x", pady=(0, 10))
        self._section_title(ticket, "Resumen de venta", "Ticket actual")
        self.caja_producto_label = ctk.CTkLabel(ticket, text="Selecciona un producto", text_color=MUTED,
                                                font=ctk.CTkFont(size=12))
        self.caja_producto_label.pack(anchor="w", padx=18, pady=(11, 4))
        row = ctk.CTkFrame(ticket, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=5)
        ctk.CTkLabel(row, text="Cantidad", text_color="#cbd5e1").pack(side="left")
        self.cantidad_venta = ctk.CTkEntry(row, width=82, justify="center", height=34)
        self.cantidad_venta.insert(0, "1")
        self.cantidad_venta.pack(side="right")
        self.cantidad_venta.bind("<KeyRelease>", lambda _e: self.actualizar_total_venta())
        self.precio_label = ctk.CTkLabel(ticket, text="Precio unitario  —", text_color=MUTED)
        self.precio_label.pack(anchor="w", padx=18, pady=(7, 2))
        ctk.CTkLabel(ticket, text="TOTAL A COBRAR", text_color=MUTED,
                     font=ctk.CTkFont(size=10, weight="bold")).pack(anchor="w", padx=18, pady=(17, 0))
        self.total_label = ctk.CTkLabel(ticket, text="$0,00", text_color=TEXT,
                                        font=ctk.CTkFont(size=32, weight="bold"))
        self.total_label.pack(anchor="w", padx=18, pady=(0, 13))
        ctk.CTkButton(ticket, text="✓  Confirmar Venta", height=46, fg_color=GREEN,
                      hover_color=GREEN_HOVER, font=ctk.CTkFont(size=14, weight="bold"),
                      command=self.confirmar_venta).pack(fill="x", padx=16, pady=(0, 16))
        summary = self._card(right)
        summary.pack(fill="x")
        self._section_title(summary, "Resumen de hoy")
        metrics = ctk.CTkFrame(summary, fg_color="transparent")
        metrics.pack(fill="x", padx=18, pady=(9, 17))
        self.ventas_hoy = ctk.CTkLabel(metrics, text="0 unidades", text_color=TEXT,
                                       font=ctk.CTkFont(size=17, weight="bold"))
        self.ventas_hoy.pack(side="left")
        self.total_hoy = ctk.CTkLabel(metrics, text="$0,00", text_color="#34d399",
                                      font=ctk.CTkFont(size=17, weight="bold"))
        self.total_hoy.pack(side="right")

    def _dibujar_resultados_caja(self, products):
        for w in self.caja_resultados.winfo_children(): w.destroy()
        if not products:
            ctk.CTkLabel(self.caja_resultados, text="Los productos coincidentes aparecerán aquí.",
                         text_color="#64748b").pack(anchor="w", padx=10, pady=12)
        for p in products[:50]:
            available = p["stock_actual"] > 0
            card = ctk.CTkFrame(self.caja_resultados, fg_color=CARD_ALT if available else "#291d2a", corner_radius=8)
            card.pack(fill="x", padx=3, pady=3)
            ctk.CTkButton(card, text=f"{p['producto']}\n{p['codigo']}  ·  ${p['precio_venta']:,.2f}",
                          anchor="w", height=54, fg_color="transparent", hover_color="#334155",
                          text_color=TEXT if available else "#94a3b8",
                          command=lambda prod=p: self.seleccionar_caja(prod)).pack(side="left", fill="x", expand=True, padx=(5, 0), pady=3)
            ctk.CTkLabel(card, text=f"Stock\n{p['stock_actual']}", text_color="#34d399" if available else "#f87171",
                         font=ctk.CTkFont(size=11, weight="bold"), width=58).pack(side="right", padx=8)

    def buscar_caja(self, _event=None):
        query = self.caja_busqueda.get().strip()
        self._dibujar_resultados_caja(db.buscar_productos(query) if query else [])

    def seleccionar_caja(self, prod):
        self.producto_caja = prod
        self.caja_producto_label.configure(text=f"{prod['codigo']}  ·  {prod['producto']}", text_color=TEXT)
        self.precio_label.configure(text=f"Precio unitario  ${prod['precio_venta']:,.2f}    ·    Disponible {prod['stock_actual']}")
        self.actualizar_total_venta()

    def actualizar_total_venta(self):
        if not self.producto_caja: return
        try:
            quantity = int(self.cantidad_venta.get())
            self.total_label.configure(text=f"${quantity * self.producto_caja['precio_venta']:,.2f}" if quantity > 0 else "$0,00")
        except ValueError:
            self.total_label.configure(text="$0,00")

    def confirmar_venta(self):
        try:
            if not self.producto_caja: raise ValueError("Busca y selecciona un producto.")
            total = db.registrar_venta(self.producto_caja["codigo"], int(self.cantidad_venta.get()))
            messagebox.showinfo("Venta registrada", f"Venta confirmada por ${total:,.2f}.")
            self.producto_caja = db.obtener_producto(self.producto_caja["codigo"])
            self.seleccionar_caja(self.producto_caja)
            self.refrescar_stock()
            self.refrescar_resumen()
        except Exception as exc:
            messagebox.showerror("No se pudo registrar la venta", str(exc))

    def refrescar_resumen(self):
        if not hasattr(self, "ventas_hoy"): return
        units, total = db.resumen_ventas_hoy()
        self.ventas_hoy.configure(text=f"{units} unidades")
        self.total_hoy.configure(text=f"${total:,.2f}")


if __name__ == "__main__":
    GestorApp().mainloop()
