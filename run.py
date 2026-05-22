"""
run.py — Punto de entrada de la aplicación.

Ejecutar con: python run.py
El servidor quedará disponible en http://127.0.0.1:5000
"""

from app import create_app

# Crear la instancia de la aplicación usando el factory pattern
app = create_app()

if __name__ == '__main__':
    # host='0.0.0.0' permite acceso desde otros dispositivos en la misma red
    app.run(debug=True, host='0.0.0.0', port=5000)
