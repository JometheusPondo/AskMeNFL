#!/usr/bin/env python3
"""
FastAPI Backend for NFL Natural Language Query System
Refactored with OOP architecture
"""
import os
import sqlite3

from fastapi import FastAPI, HTTPException, Depends, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
import logging
from contextlib import asynccontextmanager
from database.userDB import UserDatabase
from models.user import User
from utils.authDependencies import setUserDatabase, getCurrentUser, getOptionalUser
from utils.jwt import createAccessToken
from utils.password import hashPassword, verifyPassword
from query_engine.backend import NflDataBackend
from query_engine.contract import QueryError, QueryRequest, QueryResponse
from query_engine.engine import QueryEngine
from query_engine.llm import client_from_env
from query_engine.ratelimit import RateLimiter, limits_from_env

# GLOBAL VARIABLES

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
userDb: Optional[UserDatabase] = None

# DB NAMES

DATA_DIR = os.getenv('DATA_DIR', '/app/data')
USER_DB = os.path.join(DATA_DIR, 'user_database.db')

# Rate limits for /query: anonymous callers by IP, signed-in callers by user id
ANON_LIMITS = limits_from_env("QUERY_LIMIT_ANON", per_minute = 5, per_day = 50)
USER_LIMITS = limits_from_env("QUERY_LIMIT_USER", per_minute = 15, per_day = 500)
TRUST_PROXY_HEADERS = os.getenv("TRUST_PROXY_HEADERS", "false").lower() == "true"
ALLOWED_ORIGINS = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "*").split(",") if o.strip()]

# Pydantic Models (API Layer)

# db status endpoint class
class DatabaseStatus(BaseModel):
    connected: bool
    latestSeason: Optional[int] = None
    latestCompletedWeek: Optional[int] = None
    error: Optional[str] = None


# AUTH REQUEST CLASSES

class RegisterRequest(BaseModel):
    username: str = Field(..., min_length = 3, max_length = 50, description = "Username")
    email: str = Field(..., description = "Email address")
    password: str = Field(..., min_length = 8, description = "Password (minimum 8 characters)")


class LoginRequest(BaseModel):
    username: str = Field(..., description = "Username")
    password: str = Field(..., description = "Password"

                          )
class AuthResponse(BaseModel):
    success: bool
    message: str
    token: Optional[str] = None
    user: Optional[Dict[str, Any]] = None


class UpdateProfileRequest(BaseModel):
    username: Optional[str] = Field(None, min_length = 3, max_length = 50, description = "Username")
    email: Optional[str] = Field(None)


class ChangePasswordRequest(BaseModel):
    currentPassword: str = Field(..., description = "Verify your current password")
    newPassword: str = Field(..., min_length = 8, description = "New password (minimum 8 characters)")


class MessageResponse(BaseModel):
    success: bool
    message: str


# SAVED QUERY REQUEST CLASSES
class SaveQueryRequest(BaseModel):
    queryText: str = Field(..., description = "Query text")
    queryName: Optional[str] = Field(None, description = "Query name")


class SavedQueryResponse(BaseModel):
    success: bool
    message: str
    query: Optional[Dict[str, Any]] = None


class SavedQueriesListResponse(BaseModel):
    success: bool
    queries: List[Dict[str, Any]] = Field(default_factory = list)
    count: int = 0


# ====================================================================


# Initialization

nflBackend: Optional[NflDataBackend] = None
queryEngine: Optional[QueryEngine] = None
rateLimiter = RateLimiter()

@asynccontextmanager
async def lifespan(app: FastAPI):

    global nflBackend, queryEngine, userDb

    logger.info("Initializing Ask me NFL...")

    try:
        userDb = UserDatabase(USER_DB)
        userDb.createTable()
        setUserDatabase(userDb)
        logger.info('User database initialized')

        llm = client_from_env()
        nflBackend = NflDataBackend()
        queryEngine = await QueryEngine.create(nflBackend, llm)
        logger.info(f"✓ Query engine ready ({llm.name})")

    except Exception as e:
        logger.error(f"Failed to initialize system: {e}")
        raise

    yield

    logger.info("Shutting down Ask Me NFL...")
    if nflBackend:
        nflBackend.store.close()


# ==========
# Main App
# ==========

app = FastAPI(
    title="🏈 Ask me NFL",
    description="Natural language interface for granular NFL statistics",
    version="2.0.0",
    lifespan=lifespan
)

# CORS connector to React front
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =============
# API Endpoints
# =============

@app.get("/", summary="Root endpoint")
async def root():
    return {
        "message": "🏈 Ask me NFL v2.0",
        "architecture": "Object-Oriented Design",
        "version": "2.0.0",
        "endpoints": {
            "/query": "POST - Execute request queries",
            "/status": "GET - Check database status",
            "/models": "GET - Get available LLM models",
            "/health": "GET - Health check",
            "/examples": "GET - Get example queries"
        }
    }


@app.get("/health", summary="Health check")
async def health_check():
    return {
        "status": "healthy",
        "databaseConnected": nflBackend is not None and nflBackend.store.is_available()
    }


@app.get("/status", response_model=DatabaseStatus, summary="Database status")
async def get_status():
    if not nflBackend:
        raise HTTPException(status_code=503, detail="Service not initialized")

    try:
        freshness = nflBackend.store.freshness()
    except Exception as e:
        logger.error(f"Status check failed: {e}")
        return DatabaseStatus(connected=False, error="Database not available")

    return DatabaseStatus(
        connected=True,
        latestSeason=freshness["latest_season"],
        latestCompletedWeek=freshness["latest_completed_week"]
    )


@app.get("/models", summary="Available LLM models")
async def get_available_models():
    if not queryEngine:
        return {"models": []}

    llm = queryEngine.llm
    return {"models": [{"id": llm.name, "model": getattr(llm, "_model", None), "available": True}]}


def _clientKey(request: Request, user: Optional[User]) -> str:
    if user is not None:
        return f"user:{user.id}"

    if TRUST_PROXY_HEADERS:
        forwarded = request.headers.get("x-real-ip") or request.headers.get("x-forwarded-for", "").split(",")[0].strip()
        if forwarded:
            return f"ip:{forwarded}"

    return f"ip:{request.client.host if request.client else 'unknown'}"


@app.post("/query", response_model = QueryResponse, summary = "Answer a question about NFL stats")
async def execute_query(body: QueryRequest, request: Request, user: Optional[User] = Depends(getOptionalUser)):

    if not queryEngine:
        raise HTTPException(status_code=503, detail="Service not initialized")

    limits = USER_LIMITS if user is not None else ANON_LIMITS
    decision = rateLimiter.check(_clientKey(request, user), limits)
    if not decision.allowed:
        limited = QueryResponse(
            success = False,
            question = body.question,
            error = QueryError(code = "rate_limited", message = f"Too many questions. Try again in {decision.retry_after_s} seconds.")
        )
        return JSONResponse(status_code = 429, content = limited.model_dump(), headers = {"Retry-After": str(decision.retry_after_s)})

    return await queryEngine.answer(body)


@app.get("/examples", summary = "Example queries")
async def get_examples():

    return {
        "examples": [
            "Who leads the league in passing yards this season?",
            "Top 5 QBs by passing yards per attempt in 2025, minimum 200 attempts",
            "Jared Goff vs. Patrick Mahomes passing yards, touchdowns and interceptions by season",
            "When was the last time Jared Goff threw 3 interceptions in a single game?",
            "Which teams have turned the ball over the most on third down since 2020?",
            "What's the highest single game sack count for a defender since 2010?",
            "Show me TJ Watt's total sacks vs. divisional opponents all-time",
            "Josh Allen rushing yards by season"
        ]
    }

# =====================================

# AUTH ENDPOINTS

@app.post("/auth/register", response_model = AuthResponse, summary = "Register new user")
async def register_user(request: RegisterRequest):
    if not userDb:
        raise HTTPException(status_code = 503, detail="Service not initialized")

    if userDb.getUserByUsername(request.username):
        return AuthResponse(success = False, message = "Username already registered")
    if userDb.getUserByEmail(request.email):
        return AuthResponse(success = False, message = "Email already registered")

    encPassword = hashPassword(request.password)

    try:
        newUser = userDb.createUser(request.username, request.email, encPassword)
        token = createAccessToken({"sub": newUser.username})

        return AuthResponse(success = True, message = "User registered successfully",
                            token = token, user = newUser.toDict())

    except sqlite3.IntegrityError as ie:
        return AuthResponse(success = False, message = "Username or email already registered")
    except Exception as ex:
        logger.error(f"Registration failed: ")
        return AuthResponse(success = False, message = str(ex))


@app.post("/auth/login", response_model = AuthResponse, summary = "Login")
async def login_user(request: LoginRequest):
    if not userDb:
        raise HTTPException(status_code = 503, detail="Service not initialized")

    user = userDb.getUserByUsername(request.username)
    if user is None:
        return AuthResponse(success = False, message = "Invalid credentials")

    if not verifyPassword(request.password, user.encPassword):
        return AuthResponse(success = False, message = "Invalid credentials")

    token = createAccessToken({"sub": user.username})
    return AuthResponse(success = True, message = "Login successful", token = token, user = user.toDict())


@app.get("/auth/profile", response_model = Dict[str, Any], summary = "Get user profile")
async def get_profile(currentUser: User = Depends(getCurrentUser)):
    return currentUser.toDict()


@app.put("/auth/profile", response_model = MessageResponse, summary = "Update user profile")
async def update_profile(request: UpdateProfileRequest, currentUser: User = Depends(getCurrentUser)):
    if not userDb:
        raise HTTPException(status_code = 503, detail="Service not initialized")

    if request.username is None and request.email is None:
        return MessageResponse(success = False, message = "No user to update")

    try:
        userDb.updateUser(
            currentUser.id,
            username = request.username,
            email = request.email
        )

        return MessageResponse(success = True, message = "User profile updated successfully")

    except sqlite3.IntegrityError as ie:
        return MessageResponse(success = False, message = "Username or email already exists")
    except Exception as ex:
        logger.error(f"Profile update failed: ")
        return MessageResponse(success = False, message = str(ex))


@app.put("/auth/password", response_model = MessageResponse, summary = "Change password")
async def change_password(request: ChangePasswordRequest, currentUser: User = Depends(getCurrentUser)):
    if not userDb:
        raise HTTPException(status_code = 503, detail="Service not initialized")

    if not verifyPassword(request.currentPassword, currentUser.encPassword):
        return MessageResponse(success = False, message = "Current password is incorrect")

    encPassword = hashPassword(request.newPassword)

    try:
        userDb.updatePassword(
            currentUser.id,
            encPassword
        )

        return MessageResponse(success = True, message = "Password changed successfully")

    except Exception as ex:
        logger.error(f"Change password failed: ")
        return MessageResponse(success = False, message = str(ex))


@app.delete("/auth/account", response_model = MessageResponse, summary = "Delete account")
async def delete_account(currentUser: User = Depends(getCurrentUser)):
    if not userDb:
        raise HTTPException(status_code = 503, detail = "Service not initialized")

    isDeleted = userDb.deleteUser(currentUser.id)
    if not isDeleted:
        return MessageResponse(success = False, message = "Account could not be deleted")

    return MessageResponse(success = True, message = "Account deleted successfully")


# SAVED QUERY ENDPOINTS

@app.post("/queries/save", response_model = SavedQueryResponse, summary = "Save a query")
async def save_query(request: SaveQueryRequest, currentUser: User = Depends(getCurrentUser)):
    if not userDb:
        raise HTTPException(status_code = 503, detail = "Service not initialized")

    try:
        if request.queryName:
            queryName = request.queryName
        else:
            queryName = "Untitled query"

        savedQuery = userDb.createSavedQuery(
            userID = currentUser.id,
            queryContent = request.queryText,
            queryName = queryName
        )

        return SavedQueryResponse(
            success = True,
            message = "Query saved successfully",
            query = savedQuery.toDict()
        )

    except Exception as e:
        logger.error(f"Failed to save query: {e}")
        return SavedQueryResponse(
            success = False,
            message = "Failed to save query"
        )


@app.get("/queries", response_model = SavedQueriesListResponse, summary = "Get all saved queries")
async def get_saved_queries(currentUser: User = Depends(getCurrentUser)):
    if not userDb:
        raise HTTPException(status_code=503, detail="Service not initialized")

    try:
        queries = userDb.getAllSavedQueries(currentUser.id)
        queriesList = [q.toDict() for q in queries]

        return SavedQueriesListResponse(
            success = True,
            queries = queriesList,
            count = len(queriesList)
        )

    except Exception as e:
        logger.error(f"Failed to get saved queries: {e}")
        return SavedQueriesListResponse(
            success = False,
            queries = [],
            count = 0
        )


@app.put("/queries/{queryId}", response_model = SavedQueryResponse, summary = "Update a saved query")
async def update_saved_query(
        queryId: int,
        request: SaveQueryRequest,
        currentUser: User = Depends(getCurrentUser)
):

    if not userDb:
        raise HTTPException(status_code = 503, detail = "Service not initialized")

    query = userDb.getQueryByID(queryId)

    if query is None:
        return SavedQueryResponse(
            success = False,
            message = "Query not found"
        )

    if query.userID != currentUser.id:
        return SavedQueryResponse(
            success = False,
            message = "Unauthorized to modify this query"
        )

    try:
        updatedQuery = userDb.updateSavedQuery(
            queryID = queryId,
            queryContent = request.queryText,
            queryName = request.queryName
        )

        return SavedQueryResponse(
            success = True,
            message = "Query updated successfully",
            query = updatedQuery.toDict()
        )

    except Exception as e:
        logger.error(f"Failed to update query: {e}")
        return SavedQueryResponse(
            success = False,
            message = "Failed to update query"
        )


@app.delete("/queries/{queryId}", response_model = MessageResponse, summary = "Delete a saved query")
async def delete_saved_query(
        queryId: int,
        currentUser: User = Depends(getCurrentUser)
):

    if not userDb:
        raise HTTPException(status_code = 503, detail = "Service not initialized")

    query = userDb.getQueryByID(queryId)

    if query is None:
        return MessageResponse(
            success = False,
            message = "Query not found"
        )

    if query.userID != currentUser.id:
        return MessageResponse(
            success = False,
            message = "Unauthorized to delete this query"
        )

    try:
        success = userDb.deleteSavedQuery(queryId)

        if not success:
            return MessageResponse(
                success = False,
                message = "Failed to delete query"
            )

        return MessageResponse(
            success = True,
            message = "Query deleted successfully"
        )

    except Exception as e:
        logger.error(f"Failed to delete query: {e}")
        return MessageResponse(
            success = False,
            message = "Failed to delete query"
        )


if __name__ == "__main__":
    import uvicorn
    logger.info("Starting Ask me NFL...")

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )