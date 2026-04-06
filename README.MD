# Zorvyn Finance Backend

A production-grade **Finance Data Processing & Access Control API** built with **FastAPI**, **SQLModel**, and **SQLite**. Features Role-Based Access Control (RBAC), JWT authentication, Pydantic validation, and real-time financial analytics.

---

## Features

| Feature | Details |
|---|---|
| **RBAC** | 3-tier role system: Viewer → Analyst → Admin |
| **JWT Auth** | Secure token-based authentication via Bearer tokens |
| **Validation** | Strict Pydantic v2 schemas with custom error messages |
| **Analytics** | Net balance, category breakdowns, monthly trends |
| **Auto Docs** | Swagger UI at `/docs`, ReDoc at `/redoc` |
| **Persistence** | SQLite via SQLModel (zero-config, file-based) |

---

## Project Structure

```
zorvyn/
├── app/
│   ├── main.py                  # FastAPI app initialization & lifespan
│   ├── database.py              # DB engine, session factory
│   ├── api/
│   │   ├── auth.py              # Register, login, user management routes
│   │   └── finance.py           # Transaction CRUD + dashboard endpoints
│   ├── core/
│   │   ├── config.py            # Roles, enums, constants
│   │   └── security.py          # JWT, password hashing, RBAC dependencies
│   ├── models/
│   │   └── database_models.py   # SQLModel table definitions (User, Transaction)
│   ├── schemas/
│   │   └── request_schemas.py   # Pydantic I/O schemas with validators
│   └── services/
│       └── analytics.py         # Aggregation logic (dashboard, monthly summary)
├── requirements.txt
└── README.md
```

---

## Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

> **Note:** Requires `bcrypt==4.0.1` for passlib compatibility. This is pinned in `requirements.txt`.

### 2. Run the Server

```bash
uvicorn app.main:app --reload
```

The API will be available at `http://127.0.0.1:8000`.

### 3. Explore the Docs

- **Swagger UI:** http://127.0.0.1:8000/docs
- **ReDoc:** http://127.0.0.1:8000/redoc

---

## Authentication Flow

### Register a user

```bash
curl -X POST http://localhost:8000/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username": "john", "email": "john@example.com", "password": "secret123", "role": "analyst"}'
```

### Login

```bash
curl -X POST http://localhost:8000/api/auth/login \
  -d "username=john&password=secret123"
```

Returns:
```json
{
  "access_token": "eyJhbGci...",
  "token_type": "bearer",
  "role": "analyst",
  "username": "john"
}
```

### Use the token

```bash
curl -H "Authorization: Bearer <your_token>" http://localhost:8000/api/finance/dashboard
```

---

## RBAC: Role Permissions

| Endpoint | Viewer | Analyst | Admin |
|---|---|---|---|
| `GET /api/auth/me` | ✅ | ✅ | ✅ |
| `GET /api/finance/transactions` | ✅ (own only) | ✅ (all) | ✅ (all) |
| `POST /api/finance/transactions` | ❌ | ✅ (own) | ✅ |
| `PATCH /api/finance/transactions/:id` | ❌ | ✅ (own) | ✅ (any) |
| `DELETE /api/finance/transactions/:id` | ❌ | ❌ | ✅ |
| `GET /api/finance/dashboard` | ✅ (own) | ✅ (own) | ✅ (own) |
| `GET /api/finance/dashboard/global` | ❌ | ✅ | ✅ |
| `GET /api/auth/users` | ❌ | ❌ | ✅ |
| `PATCH /api/auth/users/:id/role` | ❌ | ❌ | ✅ |

---

## API Reference

### Auth Endpoints

| Method | Path | Role | Description |
|---|---|---|---|
| `POST` | `/api/auth/register` | Public | Register a new user |
| `POST` | `/api/auth/login` | Public | Login, receive JWT token |
| `GET` | `/api/auth/me` | Viewer+ | Get own profile |
| `GET` | `/api/auth/users` | Admin | List all users |
| `PATCH` | `/api/auth/users/{id}/role` | Admin | Update user role |
| `PATCH` | `/api/auth/users/{id}/deactivate` | Admin | Soft-delete a user |

### Finance Endpoints

| Method | Path | Role | Description |
|---|---|---|---|
| `POST` | `/api/finance/transactions` | Analyst+ | Create a transaction |
| `GET` | `/api/finance/transactions` | Viewer+ | List transactions (filtered) |
| `GET` | `/api/finance/transactions/{id}` | Viewer+ | Get a single transaction |
| `PATCH` | `/api/finance/transactions/{id}` | Analyst+ | Update a transaction |
| `DELETE` | `/api/finance/transactions/{id}` | Admin | Delete a transaction |
| `GET` | `/api/finance/dashboard` | Viewer+ | Personal financial summary |
| `GET` | `/api/finance/dashboard/global` | Analyst+ | Platform-wide summary |
| `GET` | `/api/finance/dashboard/monthly` | Viewer+ | Personal monthly summary |
| `GET` | `/api/finance/dashboard/monthly/global` | Analyst+ | Global monthly summary |

---

## Transaction Schema

```json
{
  "title": "Monthly Salary",
  "amount": 5000.00,
  "type": "income",
  "category": "salary",
  "description": "Optional note",
  "transaction_date": "2026-04-01T00:00:00"
}
```

### Valid Categories

| Type | Categories |
|---|---|
| `income` | `salary`, `freelance`, `investment`, `bonus`, `other_income` |
| `expense` | `food`, `rent`, `utilities`, `transport`, `healthcare`, `entertainment`, `education`, `shopping`, `travel`, `other_expense` |

> **Validation rule:** Income categories cannot be used with `expense` type transactions and vice versa.

---

## Dashboard Summary Response

```json
{
  "total_income": 5800.0,
  "total_expense": 1395.5,
  "net_balance": 4404.5,
  "transaction_count": 6,
  "income_count": 2,
  "expense_count": 4,
  "largest_expense": 1200.0,
  "largest_income": 5000.0,
  "category_breakdown": [
    {"category": "salary", "total": 5000.0, "count": 1, "percentage": 69.49},
    {"category": "rent",   "total": 1200.0, "count": 1, "percentage": 16.68}
  ],
  "monthly_trends": [
    {"year": 2026, "month": 4, "month_label": "April 2026",
     "total_income": 5800.0, "total_expense": 1395.5, "net": 4404.5}
  ]
}
```

---

## Validation Rules

| Field | Rule |
|---|---|
| `username` | 3–50 chars, alphanumeric + underscores only |
| `password` | Minimum 8 characters |
| `email` | Valid email format, must be unique |
| `amount` | Must be > 0, max 1,000,000,000, rounded to 2 decimal places |
| `title` | 1–100 characters, cannot be blank |
| `category` | Must be from the allowed list AND match the transaction type |
| `type` | `income` or `expense` only |

All validation errors return `HTTP 422` with descriptive messages:

```json
{
  "detail": [
    {
      "loc": ["body", "amount"],
      "msg": "Amount must be a positive number greater than zero.",
      "type": "value_error"
    }
  ]
}
```

---

## Error Responses

| Code | Meaning |
|---|---|
| `400` | Bad request (duplicate email/username) |
| `401` | Missing or invalid JWT token |
| `403` | Insufficient role permissions |
| `404` | Resource not found |
| `422` | Validation error (invalid input data) |
| `500` | Unexpected server error |

---

## Tech Stack

- **FastAPI** 0.111 — Web framework
- **SQLModel** 0.0.19 — ORM (SQLAlchemy + Pydantic bridge)
- **SQLite** — Embedded relational database
- **python-jose** — JWT encoding/decoding
- **passlib + bcrypt** — Password hashing
- **Pydantic v2** — Data validation
- **Uvicorn** — ASGI server
