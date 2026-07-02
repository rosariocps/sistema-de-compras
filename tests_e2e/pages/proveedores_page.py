"""
proveedores_page.py — Page Object del módulo de proveedores.

Declara los selectores y las acciones de las páginas de listado y de
formulario de proveedores. Las pruebas E2E interactúan con estos métodos,
no con selectores directos, de modo que un cambio en la interfaz solo obliga
a actualizar esta clase (patrón Page Object Model).
"""

from selenium.webdriver.common.by import By

from .base_page import BasePage


class ProveedoresPage(BasePage):
    # Localizadores
    NAV_PROVEEDORES = (By.LINK_TEXT, "Proveedores")
    BTN_NUEVO = (By.PARTIAL_LINK_TEXT, "Nuevo")
    IN_NOMBRE = (By.NAME, "nombre")
    IN_RUC = (By.NAME, "ruc")
    IN_TELEFONO = (By.NAME, "telefono")
    IN_EMAIL = (By.NAME, "email")
    BTN_GUARDAR = (By.CSS_SELECTOR, "button[type='submit']")
    IN_BUSCAR = (By.NAME, "search")

    def ir_a_lista(self):
        return self.abrir("/proveedores/")

    def ir_a_nuevo(self):
        return self.abrir("/proveedores/nuevo")

    def crear(self, nombre, ruc, telefono="", email=""):
        """Rellena y envía el formulario de nuevo proveedor."""
        self.ir_a_nuevo()
        self.escribir(self.IN_NOMBRE, nombre)
        self.escribir(self.IN_RUC, ruc)
        if telefono:
            self.escribir(self.IN_TELEFONO, telefono)
        if email:
            self.escribir(self.IN_EMAIL, email)
        self.clic(self.BTN_GUARDAR)
        return self

    def filtrar(self, texto):
        """Usa el filtro de búsqueda del listado."""
        self.ir_a_lista()
        self.escribir(self.IN_BUSCAR, texto)
        self.buscar(self.IN_BUSCAR).submit()
        return self
