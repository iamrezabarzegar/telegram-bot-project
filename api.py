import uvicorn
import secrets
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from typing import List

from app.config import settings
from app.db.engine import async_session_factory, init_db
from app.db import crud

# --- Lifecycle Manager ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Runs before the API starts. Ensures DB tables exist.
    """
    await init_db()
    print("✅ API Database Initialized.")
    yield

# --- API Setup ---
app = FastAPI(
    title="Telegram Bot API",
    description="Provides read-only access to bot data.",
    version="1.0.0",
    lifespan=lifespan
)

# --- Security Setup ---
auth_scheme = HTTPBearer()

def check_api_key(creds: HTTPAuthorizationCredentials = Depends(auth_scheme)):
    """
    Dependency to check for a valid API Bearer token.
    """
    if not (creds and secrets.compare_digest(creds.credentials, settings.api_secret_key)):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API Key",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return True

# --- API Endpoints ---

@app.get("/api/v1/all-data",
         summary="Get All Group and User Data",
         dependencies=[Depends(check_api_key)])
async def get_all_data():
    """
    Fetches all groups, scores, and member details.
    """
    try:
        async with async_session_factory() as session:
            data = await crud.get_all_data_for_api(session)

        return {
            "status": "success",
            "data": data
        }
    except Exception as e:
        print(f"❌ API Error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An internal error occurred: {e}"
        )

@app.get("/", summary="API Status")
def read_root():
    return {"status": "ok", "message": "Bot API is running."}

if __name__ == "__main__":
    # Local testing only
    print("Starting API server locally on http://127.0.0.1:8000")
    uvicorn.run(app, host="127.0.0.1", port=8000)