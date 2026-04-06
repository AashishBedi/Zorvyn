#Exaplanation of the below code 
"""
Request comes in
      ↓
CORS Middleware checks if origin is allowed
      ↓
FastAPI routes it to the right endpoint (auth or finance router)
      ↓
Endpoint runs your logic
      ↓
If something crashes → Global Exception Handler catches it
      ↓
Response goes back to client
"""


from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from app.database import create_db_and_tables
from app.api import auth, finance

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Run startup logic: create DB tables if they don't exist"""
    create_db_and_tables()
    yield

app = FastAPI(
    title="Zorvyn Finance Backend",
    description="""
    ## Finance Data Processing & Access Control API

A production-grade backend for managing users and financial transactions
with **Role-Based Access Control (RBAC)**.

### Roles
| Role     | Permissions |
|----------|-------------|
| `viewer`   | Read own transactions, personal dashboard |
| `analyst`  | All viewer perms + create/update transactions, global dashboard |
| `admin`    | Full access: delete transactions, manage users |

### Quick Start
1. **Register** a user via `POST /api/auth/register`
2. **Login** via `POST /api/auth/login` → copy the `access_token`
3. Click **Authorize** (🔒) and paste the token
4. Explore finance endpoints

### Valid Categories
**Income:** `salary`, `freelance`, `investment`, `bonus`, `other_income`

**Expense:** `food`, `rent`, `utilities`, `transport`, `healthcare`, `entertainment`, `education`, `shopping`, `travel`, `other_expense`
    """,
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc"
)


# ── CORS ──────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Global Exception Handler ──────────────────────────────────────────────────
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )

# ── Routers ───────────────────────────────────────────────────────────────────
app.include_router(auth.router)
app.include_router(finance.router)

# ── Health Check ──────────────────────────────────────────────────────────────
@app.get("/health", tags=["System"])
def health_check():
    return {"status": "ok", "service": "Zorvyn Finance Backend", "version": "1.0.0"}

# ── Root ────────────────────────────────────────────────────────────────────────
@app.get("/", tags=["System"])
def root():
    return {"message": "Welcome to the Zorvyn Finance Backend",
            "docs": "/docs",
            "redoc": "/redoc",
            "health": "/health"}
