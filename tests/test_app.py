"""
test_app.py — Smoke tests for the application factory and error handlers.

These do not hit the database: they verify the app builds, registers its
routes, and serves the custom 404 page.
"""

import pytest

from app import create_app


@pytest.fixture
def client():
    app = create_app()
    app.config["TESTING"] = True
    app.config["WTF_CSRF_ENABLED"] = False
    return app.test_client()


def test_app_factory_builds():
    app = create_app()
    assert app is not None
    # The main blueprint must be registered.
    assert "main.index" in app.view_functions or any(
        rule.endpoint == "main.index" for rule in app.url_map.iter_rules()
    )


def test_unknown_route_returns_404(client):
    response = client.get("/ruta/que/no/existe")
    assert response.status_code == 404


def test_known_route_is_registered(client):
    # The dashboard route exists (status may be 200 or 500 depending on DB,
    # but it must not be a 404 "not found").
    response = client.get("/")
    assert response.status_code != 404
