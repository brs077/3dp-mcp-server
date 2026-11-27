import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import server  # noqa: E402


@pytest.fixture(autouse=True)
def clean_server(tmp_path, monkeypatch):
    """Give every test an empty model store and its own output directory."""
    monkeypatch.setattr(server, "OUTPUT_DIR", str(tmp_path))
    monkeypatch.setattr(server, "_printer", dict(server._PRINTER_PROFILES["bambu_x1c"]))
    server._models.clear()
    yield
    server._models.clear()


@pytest.fixture
def call():
    """Call a tool and return its JSON result as a dict."""
    def _call(fn, *args, **kwargs):
        return json.loads(fn(*args, **kwargs))
    return _call


@pytest.fixture
def box(call):
    """A 40 x 30 x 20 mm box centred on the origin, named "box"."""
    assert call(server.create_model, "box", "result = Box(40, 30, 20)")["success"]
    return "box"
