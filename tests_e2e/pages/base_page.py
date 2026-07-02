"""
base_page.py — Clase base del patrón Page Object Model (POM).

Concentra las operaciones comunes a todas las páginas (navegar, buscar
elementos, esperar), de modo que las páginas concretas solo declaren sus
selectores y acciones específicas. Este patrón favorece la reutilización de
código y reduce el mantenimiento cuando la interfaz cambia (Patel & Tyagi, 2025).
"""

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC


class BasePage:
    BASE_URL = "http://localhost:5000"

    def __init__(self, driver, timeout=10):
        self.driver = driver
        self.wait = WebDriverWait(driver, timeout)

    def abrir(self, ruta=""):
        """Navega a una ruta relativa a la URL base."""
        self.driver.get(f"{self.BASE_URL}{ruta}")
        return self

    def buscar(self, locator):
        """Espera y devuelve un elemento visible."""
        return self.wait.until(EC.visibility_of_element_located(locator))

    def clic(self, locator):
        """Espera a que un elemento sea clicable y hace clic."""
        self.wait.until(EC.element_to_be_clickable(locator)).click()

    def escribir(self, locator, texto):
        """Limpia y escribe en un campo de entrada."""
        campo = self.buscar(locator)
        campo.clear()
        campo.send_keys(texto)

    def texto_pagina(self):
        """Devuelve el texto visible del cuerpo de la página.

        Espera a que la página termine de cargar antes de leer el cuerpo,
        para evitar leer un elemento en pleno cambio de página (stale).
        """
        self.wait.until(
            lambda d: d.execute_script("return document.readyState") == "complete"
        )
        return self.buscar((By.TAG_NAME, "body")).text

    def titulo(self):
        return self.driver.title
