import os
import re
import secrets

import pytest

# app.py won't start without a key so this has to be set before the import
os.environ["SECRET_KEY"] = secrets.token_hex(32)

from app import app
from database import init_db


@pytest.fixture
def demo_password():
    return secrets.token_urlsafe(20)


@pytest.fixture
def client(tmp_path, monkeypatch, demo_password):
    # every test gets a new empty database
    monkeypatch.setitem(app.config, "DATABASE", str(tmp_path / "test.db"))
    monkeypatch.setitem(app.config, "TESTING", True)
    with app.app_context():
        init_db(demo_password)
    return app.test_client()


@pytest.fixture
def post(client):
    # gets the csrf token from a page first and then sends the form with it
    def _post(url, data, token_page=None):
        html = client.get(token_page or url).get_data(as_text=True)
        match = re.search(r'name="csrf_token" value="([^"]+)"', html)
        assert match, "no csrf token on the page"
        form = dict(data)
        form["csrf_token"] = match.group(1)
        return client.post(url, data=form)
    return _post


@pytest.fixture
def login(post, demo_password):
    def _login(username):
        r = post("/login", {"username": username, "password": demo_password})
        assert r.location == "/dashboard"
    return _login
