"""Interfaz de escritorio de Gestor de Precios y Stock Pro."""
from __future__ import annotations

import os
import sys
import subprocess
from datetime import date
from pathlib import Path

from paths import REPORT_DIR
from updates import check_for_update, install_update
import tkinter as tk
from tkinter import filedialog, messagebox

import customtkinter as ctk

import database as db
from processor import procesar_lista, exportar_reporte

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class GestorApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        db.inicializar_db()
        self.title("Proyecto-App · Gestor de Precios y Stock")
        self.geometry("1180x760")
        self.minsize(960, 650)
        self.archivo = None
        self.reporte_dir = REPORT_DIR
        self.producto_caja = None
        self._tema()
        self.tabs = ctk.CTkTabview(self, corner_radius=14)
        self.tabs.pack(fill="both", expand=True, padx=18, pady=16)
        self.tab_precios = self.tabs.add("Actualizar Precios")
        self.tab_stock = self.tabs.add("Inventario y Stock")
        self.tab_caja = self.tabs.add("Caja Rápida")
        self._crear_precios()
        self._crear_stock()
        self._crear_caja()
        self.refrescar_stock()
        self.refrescar_resumen()
        self.after(800, self._buscar_actualizacion)

    def _buscar_actualizacion(self):
        import threading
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
            "¿Quieres descargarla e instalarla ahora?\\n\n"
            "Si eliges No, volveré a recordártelo la próxima vez que abras la app.",
            parent=self,
        ):
            import threading
            threading.Thread(target=self._instalar_actualizacion, args=(release,), daemon=True).start()

    def _instalar_actualizacion(self, release):
        try:
            install_update(release)
        except Exception as exc:
            self.after(0, lambda: messagebox.showerror("Actualización fallida", str(exc), parent=self))
            return
        self.after(0, self.destroy)

    def _tema(self):
        self.configure(fg_color="#10151d")

    def _titulo(self, parent, texto, subtitulo):
        ctk.CTkLabel(parent, text=texto, font=ctk.CTkFont(size=23, weight="bold")).pack(anchor="w", padx=18, pady=(18, 2))
        ctk.CTkLabel(parent, text=subtitulo, text_color="#9ba8b8", font=ctk.CTkFont(size=13)).pack(anchor="w", padx=18, pady=(0, 15))

    def _crear_precios(self):
        p = self.tab_precios
        self._titulo(p, "Actualizar precios", "Importa la lista del proveedor y cruza los códigos con tu inventario.")
        box = ctk.CTkFrame(p, corner_radius=12)
        box.pack(fill="x", padx=18, pady=8)
        self.archivo_label = ctk.CTkLabel(box, text="Ningún archivo seleccionado", anchor="w", text_color="#a9b5c5")
        self.archivo_label.pack(side="left", fill="x", expand=True, padx=16, pady=16)
        ctk.CTkButton(box, text="Seleccionar archivo", command=self.seleccionar_archivo).pack(side="right", padx=14, pady=12)
        opts = ctk.CTkFrame(p, fg_color="transparent")
        opts.pack(fill="x", padx=18, pady=8)
        self.sin_iva = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(opts, text="¿El precio del proveedor es SIN IVA? (sumar 21%)", variable=self.sin_iva).pack(side="left", padx=(4, 28), pady=10)
        ctk.CTkLabel(opts, text="Margen de ganancia (%)").pack(side="left", padx=(4, 8))
        self.margen = ctk.CTkEntry(opts, width=90)
        self.margen.insert(0, "35")
        self.margen.pack(side="left", pady=10)
        ctk.CTkButton(p, text="Procesar y Actualizar Precios", height=42, command=self.procesar).pack(anchor="w", padx=22, pady=12)
        self.resumen_precios = ctk.CTkLabel(p, text="", font=ctk.CTkFont(size=15, weight="bold"), text_color="#8bd5a6")
        self.resumen_precios.pack(anchor="w", padx=22, pady=8)
        self.estado_proceso = ctk.CTkLabel(p, text="", text_color="#a9b5c5", justify="left")
        self.estado_proceso.pack(anchor="w", padx=22, pady=4)
        self.abrir_reporte = ctk.CTkButton(p, text="Abrir carpeta del reporte", command=self.abrir_carpeta, state="disabled", fg_color="#34445a")
        self.abrir_reporte.pack(anchor="w", padx=22, pady=12)

    def seleccionar_archivo(self):
        ruta = filedialog.askopenfilename(filetypes=[("Listas de proveedor", "*.xlsx *.csv *.pdf"), ("Todos los archivos", "*.*")])
        if ruta:
            self.archivo = ruta
            self.archivo_label.configure(text=Path(ruta).name, text_color="#e5edf6")

    def procesar(self):
        if not self.archivo:
            messagebox.showwarning("Falta archivo", "Selecciona una lista de proveedor primero.")
            return
        try:
            margen = float(self.margen.get().strip().replace(",", "."))
            df, resumen = procesar_lista(self.archivo, db.buscar_productos(), self.sin_iva.get(), margen)
            for r in df.to_dict("records"):
                db.actualizar_precio(r["Codigo"], r["Producto"], r["Costo nuevo"], r["Precio de venta"])
            salida = self.reporte_dir / f"Lista_Actualizada_{date.today().isoformat()}.xlsx"
            exportar_reporte(df, salida)
            promedio = resumen["aumento_promedio"]
            self.resumen_precios.configure(text=f"Actualizados: {resumen['actualizados']}  |  Aumento promedio: {promedio:.2f}%  |  Productos nuevos: {resumen['nuevos']}")
            self.estado_proceso.configure(text=f"Reporte generado en\n{salida}")
            self.abrir_reporte.configure(state="normal")
            self.refrescar_stock()
            messagebox.showinfo("Proceso finalizado", "Precios actualizados y reporte exportado correctamente.")
        except Exception as exc:
            messagebox.showerror("No se pudo procesar", str(exc))

    def abrir_carpeta(self):
        try:
            if sys.platform == "win32": os.startfile(str(self.reporte_dir))
            elif sys.platform == "darwin": subprocess.Popen(["open", str(self.reporte_dir)])
            else: subprocess.Popen(["xdg-open", str(self.reporte_dir)])
        except Exception as exc: messagebox.showerror("Error", f"No se pudo abrir la carpeta.\n{exc}")

    def _crear_stock(self):
        p = self.tab_stock
        self._titulo(p, "Inventario y stock", "Busca productos, revisa alertas y registra reposiciones.")
        top = ctk.CTkFrame(p, fg_color="transparent")
        top.pack(fill="x", padx=18)
        self.busqueda = ctk.CTkEntry(top, placeholder_text="Buscar por código o nombre…", height=38)
        self.busqueda.pack(side="left", fill="x", expand=True, padx=(0, 10), pady=4)
        self.busqueda.bind("<KeyRelease>", lambda _e: self.refrescar_stock())
        ctk.CTkButton(top, text="Actualizar", width=100, command=self.refrescar_stock).pack(side="right")
        self.tabla_frame = ctk.CTkScrollableFrame(p, corner_radius=10)
        self.tabla_frame.pack(fill="both", expand=True, padx=18, pady=10)
        controles = ctk.CTkFrame(p, corner_radius=12)
        controles.pack(fill="x", padx=18, pady=(2, 16))
        self.stock_seleccion = ctk.CTkLabel(controles, text="Selecciona un producto de la lista", text_color="#a9b5c5")
        self.stock_seleccion.pack(side="left", padx=12, pady=12, fill="x", expand=True)
        self.reponer_cant = ctk.CTkEntry(controles, width=82, placeholder_text="Cantidad")
        self.reponer_cant.pack(side="left", padx=5)
        ctk.CTkButton(controles, text="＋ Reponer", width=105, command=self.reponer).pack(side="left", padx=5)
        self.minimo = ctk.CTkEntry(controles, width=82, placeholder_text="Mínimo")
        self.minimo.pack(side="left", padx=5)
        ctk.CTkButton(controles, text="Guardar mínimo", width=125, fg_color="#34445a", command=self.guardar_minimo).pack(side="left", padx=(5, 10))
        self.stock_seleccionado = None

    def refrescar_stock(self):
        if not hasattr(self, "tabla_frame"): return
        for widget in self.tabla_frame.winfo_children(): widget.destroy()
        headers = ["Código", "Producto", "Costo", "Precio de venta", "Stock actual", "Estado"]
        for col, header in enumerate(headers):
            ctk.CTkLabel(self.tabla_frame, text=header, font=ctk.CTkFont(weight="bold"), text_color="#9fb9d8").grid(row=0, column=col, sticky="w", padx=8, pady=9)
        q = self.busqueda.get() if hasattr(self, "busqueda") else ""
        for i, x in enumerate(db.buscar_productos(q), start=1):
            bajo = x["stock_actual"] <= x["stock_minimo"]
            estado = "Stock Bajo" if bajo else "OK"
            vals = [x["codigo"], x["producto"], f"${x['costo_actual']:,.2f}", f"${x['precio_venta']:,.2f}", str(x["stock_actual"]), estado]
            for col, val in enumerate(vals):
                color = "#ff7777" if bajo and col in (4, 5) else ("#e5edf6" if col != 5 else "#8bd5a6")
                btn = ctk.CTkButton(self.tabla_frame, text=val, anchor="w", fg_color="transparent", hover_color="#263449", text_color=color, height=32,
                                    command=lambda prod=x: self.seleccionar_stock(prod))
                btn.grid(row=i, column=col, sticky="ew", padx=3, pady=1)
        for col in range(len(headers)): self.tabla_frame.grid_columnconfigure(col, weight=1 if col == 1 else 0)

    def seleccionar_stock(self, prod):
        self.stock_seleccionado = prod["codigo"]
        self.stock_seleccion.configure(text=f"{prod['codigo']} · {prod['producto']}  (stock {prod['stock_actual']})")
        self.minimo.delete(0, "end"); self.minimo.insert(0, str(prod["stock_minimo"]))

    def reponer(self):
        try:
            if not self.stock_seleccionado: raise ValueError("Selecciona un producto de la lista.")
            cantidad = int(self.reponer_cant.get())
            nuevo = db.reponer_stock(self.stock_seleccionado, cantidad)
            self.reponer_cant.delete(0, "end")
            self.refrescar_stock()
            p = db.obtener_producto(self.stock_seleccionado)
            self.seleccionar_stock(p)
        except Exception as exc: messagebox.showerror("No se pudo reponer", str(exc))

    def guardar_minimo(self):
        try:
            if not self.stock_seleccionado: raise ValueError("Selecciona un producto de la lista.")
            db.actualizar_stock_minimo(self.stock_seleccionado, int(self.minimo.get()))
            self.refrescar_stock()
            self.seleccionar_stock(db.obtener_producto(self.stock_seleccionado))
        except Exception as exc: messagebox.showerror("No se pudo guardar", str(exc))

    def _crear_caja(self):
        p = self.tab_caja
        self._titulo(p, "Caja rápida", "Registra ventas al instante y consulta el total del día.")
        resumen = ctk.CTkFrame(p, corner_radius=12)
        resumen.pack(fill="x", padx=18, pady=8)
        self.ventas_hoy = ctk.CTkLabel(resumen, text="Ventas hoy\n0 unidades", font=ctk.CTkFont(size=17, weight="bold"))
        self.ventas_hoy.pack(side="left", padx=24, pady=18)
        self.total_hoy = ctk.CTkLabel(resumen, text="Facturación\n$0,00", font=ctk.CTkFont(size=17, weight="bold"), text_color="#8bd5a6")
        self.total_hoy.pack(side="left", padx=24, pady=18)
        form = ctk.CTkFrame(p, corner_radius=12)
        form.pack(fill="x", padx=18, pady=12)
        ctk.CTkLabel(form, text="Buscar producto por código o nombre").grid(row=0, column=0, sticky="w", padx=16, pady=(15, 3))
        self.caja_busqueda = ctk.CTkEntry(form, width=400, placeholder_text="Escribe código o nombre")
        self.caja_busqueda.grid(row=1, column=0, padx=16, pady=(0, 8), sticky="w")
        self.caja_busqueda.bind("<KeyRelease>", self.buscar_caja)
        self.caja_resultados = ctk.CTkScrollableFrame(form, height=150, width=430, fg_color="#151d28")
        self.caja_resultados.grid(row=2, column=0, rowspan=3, padx=16, pady=(0, 16), sticky="nsew")
        self.caja_producto = ctk.CTkLabel(form, text="Selecciona un producto", text_color="#a9b5c5")
        self.caja_producto.grid(row=0, column=1, columnspan=2, sticky="w", padx=20, pady=(15, 8))
        ctk.CTkLabel(form, text="Cantidad").grid(row=1, column=1, sticky="w", padx=20)
        self.cantidad_venta = ctk.CTkEntry(form, width=100)
        self.cantidad_venta.insert(0, "1")
        self.cantidad_venta.grid(row=1, column=2, sticky="w", padx=8)
        self.cantidad_venta.bind("<KeyRelease>", lambda _e: self.actualizar_total_venta())
        self.precio_label = ctk.CTkLabel(form, text="Precio unitario: —")
        self.precio_label.grid(row=2, column=1, columnspan=2, sticky="w", padx=20, pady=8)
        self.total_label = ctk.CTkLabel(form, text="Total a cobrar: —", font=ctk.CTkFont(size=18, weight="bold"), text_color="#8bd5a6")
        self.total_label.grid(row=3, column=1, columnspan=2, sticky="w", padx=20, pady=8)
        ctk.CTkButton(form, text="Confirmar Venta", height=42, command=self.confirmar_venta).grid(row=4, column=1, columnspan=2, sticky="ew", padx=20, pady=(12, 20))
        form.grid_columnconfigure(0, weight=1)

    def buscar_caja(self, _event=None):
        for w in self.caja_resultados.winfo_children(): w.destroy()
        q = self.caja_busqueda.get().strip()
        if not q: return
        for prod in db.buscar_productos(q)[:30]:
            ctk.CTkButton(self.caja_resultados, text=f"{prod['codigo']}  ·  {prod['producto']}  ·  ${prod['precio_venta']:,.2f}  ·  stock {prod['stock_actual']}",
                          anchor="w", fg_color="transparent", hover_color="#263449", command=lambda x=prod: self.seleccionar_caja(x)).pack(fill="x", padx=3, pady=2)

    def seleccionar_caja(self, prod):
        self.producto_caja = prod
        self.caja_producto.configure(text=f"{prod['codigo']} · {prod['producto']} · Disponible {prod['stock_actual']}", text_color="#e5edf6")
        self.precio_label.configure(text=f"Precio unitario: ${prod['precio_venta']:,.2f}")
        self.actualizar_total_venta()

    def actualizar_total_venta(self):
        if not self.producto_caja: return
        try:
            cantidad = int(self.cantidad_venta.get())
            total = cantidad * self.producto_caja["precio_venta"]
            self.total_label.configure(text=f"Total a cobrar: ${total:,.2f}")
        except ValueError: self.total_label.configure(text="Total a cobrar: —")

    def confirmar_venta(self):
        try:
            if not self.producto_caja: raise ValueError("Busca y selecciona un producto.")
            cantidad = int(self.cantidad_venta.get())
            total = db.registrar_venta(self.producto_caja["codigo"], cantidad)
            messagebox.showinfo("Venta registrada", f"Venta confirmada por ${total:,.2f}.")
            self.producto_caja = db.obtener_producto(self.producto_caja["codigo"])
            self.seleccionar_caja(self.producto_caja)
            self.refrescar_stock()
            self.refrescar_resumen()
        except Exception as exc: messagebox.showerror("No se pudo registrar la venta", str(exc))

    def refrescar_resumen(self):
        if not hasattr(self, "ventas_hoy"): return
        unidades, total = db.resumen_ventas_hoy()
        self.ventas_hoy.configure(text=f"Ventas hoy\n{unidades} unidades")
        self.total_hoy.configure(text=f"Facturación\n${total:,.2f}")


if __name__ == "__main__":
    GestorApp().mainloop()

