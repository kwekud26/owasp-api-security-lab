import secrets

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from app.config import Settings, sqlite_file
from app.database import make_engine, sessions
from app.main import create_app
from scripts.seed_database import seed


@pytest.fixture(scope="session")
def baseline(tmp_path_factory):
    path = tmp_path_factory.mktemp("db") / "baseline.sqlite3"
    key = secrets.token_urlsafe(48)
    with pytest.MonkeyPatch.context() as patches:
        patches.setenv("LAB_SIGNING_KEY", key)
        patches.setenv("LAB_DATABASE_URL", sqlite_file(path))
        command.upgrade(Config("alembic.ini"), "head")
    engine = make_engine(Settings(database_url=sqlite_file(path), signing_key=key))
    with sessions(engine)() as db:
        credentials = seed(db)
        db.commit()
    engine.dispose()
    return path, key, credentials


@pytest.fixture
def make_lab(tmp_path, baseline):
    template, key, credentials = baseline
    path = tmp_path / "test.sqlite3"
    path.write_bytes(template.read_bytes())

    def build(**options):
        settings = Settings(database_url=sqlite_file(path), signing_key=key, **options)
        return create_app(settings), credentials

    return build


@pytest.fixture
def lab(make_lab):
    app, credentials = make_lab()
    with TestClient(app) as client:
        yield client, app, credentials


@pytest.fixture
def login(lab):
    client, _, credentials = lab

    def authenticate(role="employee", org="meridian", index=1):
        name = f"{role.replace('_', '-')}-{index}@{org}.example"
        credential = next(row for row in credentials if row["email"] == name)
        response = client.post("/api/v1/auth/login", json=credential)
        assert response.status_code == 200, response.json()
        return response.json()

    return authenticate


@pytest.fixture
def auth(login):
    def header(role="employee", org="meridian", index=1):
        return {"Authorization": "Bearer " + login(role, org, index)["access_token"]}

    return header
