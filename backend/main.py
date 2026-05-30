from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings
from typing import Optional, List
from contextlib import asynccontextmanager
from datetime import datetime
from bson import ObjectId
import motor.motor_asyncio
import os


# ── Settings ────────────────────────────────────────────────────────────────
class Settings(BaseSettings):
    mongo_uri: str = "mongodb://localhost:27017"
    mongo_db: str = "expense_tracker"

    class Config:
        env_prefix = ""
        env_file = ".env"


settings = Settings()

CATEGORIES = [
    "Food", "Travel", "Housing", "Entertainment",
    "Healthcare", "Shopping", "Utilities", "Other"
]


# ── DB client (module-level, reused across requests) ────────────────────────
_client: motor.motor_asyncio.AsyncIOMotorClient = None
_db = None


def get_collection():
    return _db["expenses"]


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _client, _db
    _client = motor.motor_asyncio.AsyncIOMotorClient(settings.mongo_uri)
    _db = _client[settings.mongo_db]
    # Indexes for fast month-based queries
    await _db["expenses"].create_index("date")
    await _db["expenses"].create_index("category")
    yield
    _client.close()


# ── App ──────────────────────────────────────────────────────────────────────
app = FastAPI(title="Expense Tracker API", version="2.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Helpers ──────────────────────────────────────────────────────────────────
def doc_to_dict(doc: dict) -> dict:
    """Convert a MongoDB document to a JSON-serialisable dict."""
    doc["id"] = str(doc.pop("_id"))
    return doc


# ── Schemas ──────────────────────────────────────────────────────────────────
class ExpenseCreate(BaseModel):
    title: str
    amount: float
    category: str
    date: str          # YYYY-MM-DD
    note: Optional[str] = ""


class ExpenseOut(ExpenseCreate):
    id: str


# ── Routes ───────────────────────────────────────────────────────────────────
@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/categories")
async def get_categories():
    return {"categories": CATEGORIES}


@app.get("/expenses")
async def list_expenses(month: Optional[str] = None):
    col = get_collection()
    query = {}
    if month:
        # month = "YYYY-MM" → match dates that start with that prefix
        query["date"] = {"$regex": f"^{month}"}
    cursor = col.find(query).sort("date", -1)
    expenses = [doc_to_dict(doc) async for doc in cursor]
    return {"expenses": expenses}


@app.post("/expenses", status_code=201)
async def create_expense(expense: ExpenseCreate):
    if expense.category not in CATEGORIES:
        raise HTTPException(status_code=400, detail="Invalid category")
    if expense.amount <= 0:
        raise HTTPException(status_code=400, detail="Amount must be positive")

    col = get_collection()
    doc = expense.model_dump()
    result = await col.insert_one(doc)
    created = await col.find_one({"_id": result.inserted_id})
    return doc_to_dict(created)


@app.delete("/expenses/{expense_id}")
async def delete_expense(expense_id: str):
    try:
        oid = ObjectId(expense_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid expense ID")

    col = get_collection()
    result = await col.delete_one({"_id": oid})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Expense not found")
    return {"message": "Deleted"}


@app.get("/summary")
async def monthly_summary(month: Optional[str] = None):
    if not month:
        month = datetime.now().strftime("%Y-%m")

    col = get_collection()
    pipeline = [
        {"$match": {"date": {"$regex": f"^{month}"}}},
        {"$group": {
            "_id": "$category",
            "total": {"$sum": "$amount"}
        }},
        {"$sort": {"total": -1}}
    ]
    cursor = col.aggregate(pipeline)
    by_category = [
        {"category": r["_id"], "total": round(r["total"], 2)}
        async for r in cursor
    ]
    grand_total = round(sum(c["total"] for c in by_category), 2)
    return {
        "month": month,
        "total": grand_total,
        "by_category": by_category
    }
