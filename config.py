"""
config.py — Configuración central de la aplicación.

Los valores se leen primero desde variables de entorno para facilitar
el despliegue en diferentes ambientes (desarrollo, producción).
Si no existe la variable de entorno, se usa el valor por defecto.
"""

import os


class Config:
    # Clave secreta para firmar sesiones y tokens CSRF de Flask
    SECRET_KEY = os.environ.get('SECRET_KEY', 'compras_ucsm_2024_secret_key')

    # Configuración de conexión a MySQL (Flask-MySQLdb)
    MYSQL_HOST     = os.environ.get('MYSQL_HOST',     'localhost')
    MYSQL_USER     = os.environ.get('MYSQL_USER',     'root')
    MYSQL_PASSWORD = os.environ.get('MYSQL_PASSWORD', '1234')
    MYSQL_DB       = os.environ.get('MYSQL_DB',       'sistema_compras')
    MYSQL_PORT     = int(os.environ.get('MYSQL_PORT', 3306))

    # Activa la protección CSRF en todos los formularios (Flask-WTF)
    WTF_CSRF_ENABLED = True

    # Activa el modo debug de Flask (recarga automática y mensajes de error detallados)
    DEBUG = True
