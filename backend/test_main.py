"""
Tests use mongomock-motor so no real MongoDB instance is needed.
The mock DB is injected directly into main's module globals before each test.
"""
import pytest
import pytest_asyncio
import mongomock_motor
from httpx import AsyncClient, ASGITransport
import main as app_module
from main import app

# ── Shared mock client (session-scoped) ──────────────────────────────────────
_mock_client = mongomock_motor.AsyncMongoMockClient()
_mock_db = _mock_client["expense_tracker_test"]


@pytest_asyncio.fixture(autouse=True)
async def inject_db():
    """Point the app's module-level _db at the mock before each test."""
    app_module._db = _mock_db
    await _mock_db["expenses"].delete_many({})
    yield
    app_module._db = None


@pytest_asyncio.fixture
async def client():
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as c:
        yield c


# ── Tests ─────────────────────────────────────────────────────────────────────
@pytest.mark.asyncio
async def test_health(client):
    r = await client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_get_categories(client):
    r = await client.get("/categories")
    assert r.status_code == 200
    assert "Food" in r.json()["categories"]


@pytest.mark.asyncio
async def test_create_and_list_expense(client):
    payload = {"title": "Lunch", "amount": 12.5, "category": "Food",
               "date": "2024-05-10", "note": ""}
    r = await client.post("/expenses", json=payload)
    assert r.status_code == 201
    data = r.json()
    assert data["title"] == "Lunch"
    assert data["amount"] == 12.5
    assert "id" in data

    r2 = await client.get("/expenses")
    assert len(r2.json()["expenses"]) == 1


@pytest.mark.asyncio
async def test_filter_by_month(client):
    await client.post("/expenses", json={"title": "A", "amount": 10.0,
        "category": "Food", "date": "2024-05-01", "note": ""})
    await client.post("/expenses", json={"title": "B", "amount": 20.0,
        "category": "Travel", "date": "2024-06-01", "note": ""})

    r = await client.get("/expenses?month=2024-05")
    items = r.json()["expenses"]
    assert len(items) == 1
    assert items[0]["title"] == "A"


@pytest.mark.asyncio
async def test_delete_expense(client):
    r = await client.post("/expenses", json={"title": "Coffee", "amount": 3.0,
        "category": "Food", "date": "2024-05-11", "note": ""})
    eid = r.json()["id"]

    r2 = await client.delete(f"/expenses/{eid}")
    assert r2.status_code == 200

    r3 = await client.delete(f"/expenses/{eid}")
    assert r3.status_code == 404


@pytest.mark.asyncio
async def test_monthly_summary(client):
    await client.post("/expenses", json={"title": "Hotel", "amount": 200.0,
        "category": "Travel", "date": "2024-06-01", "note": ""})
    await client.post("/expenses", json={"title": "Dinner", "amount": 30.0,
        "category": "Food", "date": "2024-06-05", "note": ""})

    r = await client.get("/summary?month=2024-06")
    body = r.json()
    assert body["total"] == 230.0
    assert body["month"] == "2024-06"
    cats = {c["category"] for c in body["by_category"]}
    assert "Travel" in cats and "Food" in cats


@pytest.mark.asyncio
async def test_invalid_category(client):
    r = await client.post("/expenses", json={"title": "X", "amount": 5.0,
        "category": "Gambling", "date": "2024-05-01"})
    assert r.status_code == 400


@pytest.mark.asyncio
async def test_invalid_amount(client):
    r = await client.post("/expenses", json={"title": "X", "amount": -5.0,
        "category": "Food", "date": "2024-05-01"})
    assert r.status_code == 400


@pytest.mark.asyncio
async def test_invalid_id_format(client):
    r = await client.delete("/expenses/not-a-valid-id")
    assert r.status_code == 400
