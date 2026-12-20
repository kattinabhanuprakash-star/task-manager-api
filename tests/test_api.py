import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import Base, get_db

# Test kosam separate database
TEST_DB_URL = "sqlite:///./test.db"
test_engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(bind=test_engine, autoflush=False)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)


@pytest.fixture(autouse=True)
def setup_database():
    Base.metadata.create_all(bind=test_engine)
    yield
    Base.metadata.drop_all(bind=test_engine)


def get_token(username="ravi", password="secret123"):
    client.post("/register", json={"username": username, "password": password})
    response = client.post("/login", data={"username": username, "password": password})
    return response.json()["access_token"]


def test_register_user():
    response = client.post("/register", json={"username": "ravi", "password": "secret123"})
    assert response.status_code == 201
    assert response.json()["username"] == "ravi"


def test_duplicate_username_fails():
    client.post("/register", json={"username": "ravi", "password": "secret123"})
    response = client.post("/register", json={"username": "ravi", "password": "other"})
    assert response.status_code == 400


def test_login_success():
    get_token()
    response = client.post("/login", data={"username": "ravi", "password": "secret123"})
    assert response.status_code == 200
    assert "access_token" in response.json()


def test_wrong_password_fails():
    get_token()
    response = client.post("/login", data={"username": "ravi", "password": "wrong"})
    assert response.status_code == 401


def test_create_and_get_task():
    token = get_token()
    headers = {"Authorization": f"Bearer {token}"}

    response = client.post("/tasks", json={"title": "Learn FastAPI"}, headers=headers)
    assert response.status_code == 201
    task_id = response.json()["id"]

    response = client.get(f"/tasks/{task_id}", headers=headers)
    assert response.status_code == 200
    assert response.json()["title"] == "Learn FastAPI"


def test_update_task():
    token = get_token()
    headers = {"Authorization": f"Bearer {token}"}
    task_id = client.post("/tasks", json={"title": "Old"}, headers=headers).json()["id"]

    response = client.put(f"/tasks/{task_id}", json={"completed": True}, headers=headers)
    assert response.status_code == 200
    assert response.json()["completed"] is True


def test_delete_task():
    token = get_token()
    headers = {"Authorization": f"Bearer {token}"}
    task_id = client.post("/tasks", json={"title": "Delete me"}, headers=headers).json()["id"]

    response = client.delete(f"/tasks/{task_id}", headers=headers)
    assert response.status_code == 204

    response = client.get(f"/tasks/{task_id}", headers=headers)
    assert response.status_code == 404


def test_tasks_need_login():
    response = client.get("/tasks")
    assert response.status_code == 401
