import pytest
import os
# Isolate the module-level Flask app and legacy demo fixtures.
os.environ['DEMO_MODE'] = 'true'
os.environ['DATABASE_URL'] = 'sqlite:///:memory:'

from app import create_app
from config import Config
from database import db
from services.demo_generator import generate_all_demo_scenarios


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    WTF_CSRF_ENABLED = False


@pytest.fixture(autouse=True)
def ensure_demo_files():
    generate_all_demo_scenarios()


@pytest.fixture
def app():
    app = create_app(TestConfig)
    with app.app_context():
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def auth_client(client):
    client.post('/login', data={'username': 'admin', 'password': 'admin123'}, follow_redirects=True)
    return client
