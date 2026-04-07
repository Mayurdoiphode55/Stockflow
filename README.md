# StockFlow — B2B SaaS Inventory Management (Case Study Solution)

StockFlow is a B2B SaaS inventory management platform designed for small businesses to track their products across multiple geographic warehouses, manage complex supplier interactions, and proactively forecast low-stock supply events using an audit-grade inventory history.

This repository is the fully realized solution to a comprehensive backend engineering case study split into three practical parts: Debugging Production APIs, Database Schema Design, and Efficient API Implementation.

## Case Study Overview

The case study acts as a multi-stage production simulation evaluating practical competencies:
1. **Part 1 (Code Review & Debugging):** Identifying bugs, vulnerabilities, and edge cases in junior-grade code, explaining their production impacts, and presenting a hardened, transaction-safe correction.
2. **Part 2 (PostgreSQL Data Modeling):** Generating the core Data Definition Language (DDL) for a SaaS platform while making calculated design decisions regarding normalisation, constraints, audit logs, and clarifying key business logic ambiguities.
3. **Part 3 (API Implementation & Analytics):** Delivering a complex, efficient endpoint that computes real-time `days_until_stockout` velocity metrics while proactively avoiding typical ORM pitfalls (like the N+1 problem) through an intricate single SQL join.

---

## System Architecture

### High-Level API Flow

Below is the API architecture illustrating how requests traverse the system to compute the low-stock alert metrics securely:

```mermaid
graph TD
    Client["API Client / Web User"] -->|1. GET /alerts/low-stock| Auth["Auth Layer \n(get_current_user)"]
    Auth -->|2. Validate Token & RBAC| API["Flask Application"]
    
    API -->|3. Complex Aggregation Query| ORM["SQLAlchemy ORM"]
    
    ORM -->|4. Single Transaction Run| DB[("PostgreSQL Database")]
    
    DB -->|5. Raw Joined Data| ORM
    
    API -->|6. Calculate days_until_stockout| Compute["Velocity Calculation \n& Business Logic"]
    
    Compute -->|7. JSON Response| Client
```

### Database Entity-Relationship Diagram (ERD)

The database relies on strong constraints and UUIDs to support multi-tenant scaling and a precise audit trail:

```mermaid
erDiagram
    COMPANIES ||--o{ WAREHOUSES : owns
    COMPANIES ||--o{ PRODUCTS : owns
    WAREHOUSES ||--o{ INVENTORY : stores
    PRODUCTS ||--o{ INVENTORY : stocked_in
    INVENTORY ||--o{ INVENTORY_LOG : logs_changes
    SUPPLIERS ||--o{ PRODUCT_SUPPLIERS : links_to
    PRODUCTS ||--o{ PRODUCT_SUPPLIERS : sourced_from
    PRODUCTS ||--o{ PRODUCT_BUNDLES : contains
    
    COMPANIES {
        UUID id PK
        TEXT name
    }
    PRODUCTS {
        UUID id PK
        UUID company_id FK
        TEXT sku UK
        NUMERIC price
        TEXT type
    }
    WAREHOUSES {
        UUID id PK
        UUID company_id FK
        TEXT name
    }
    INVENTORY {
        UUID id PK
        UUID product_id FK
        UUID warehouse_id FK
        INTEGER quantity
        INTEGER threshold
    }
    SUPPLIERS {
        UUID id PK
        TEXT name
        TEXT contact_email UK
    }
```

---

## Detailed Part Breakdown

### Part 1: Production API Debugging (`part1/`)
- Identified 13 critical technical and business-logic flaws in a legacy endpoint, ranging from unverified `KeyError` crashes to broken database atomicity (orphan product rows).
- Handled edge cases by adding UUID verification, checking authorization constraints, rolling back on unhandled DB failures, and securely injecting HTTP standards (400, 403, 404, 409).
- See: [`part1/REVIEW.md`](part1/REVIEW.md) and [`part1/routes.py`](part1/routes.py).

### Part 2: Database Schema & Justifications (`part2/`)
- Crafted 8 core tables complete with partial indexes to speed up "quantity < threshold" scans.
- Detailed the justification for global UUID primary keys, the decision logic for specific constraints, and listed 10 priority clarifying questions needed before finalizing the model schema.
- See: [`part2/SCHEMA.md`](part2/SCHEMA.md) and [`part2/schema.sql`](part2/schema.sql).

### Part 3: Low-Stock Predictive Endpoint (`part3/`)
- Created an elegant, high-performance Flask endpoint using a singular, sophisticated database query. Data points—recent sales velocity, threshold matching, product and supplier info—are pulled at once.
- Evaluates stock burnout based on historic 30-day transactional metadata safely avoiding division by zero logic.
- Documented clear assumptions regarding pagination and empty-table routing scenarios.
- See: [`part3/IMPLEMENTATION.md`](part3/IMPLEMENTATION.md) and [`part3/routes.py`](part3/routes.py).

---

## Tech Stack

- **Python** (Core Business Logic)
- **Flask** (API Server)
- **SQLAlchemy** (Object Relational Mapper)
- **PostgreSQL** (Relational Database system using `gen_random_uuid()` and `TIMESTAMPTZ`)

---

## How to Run Locally

To spin up a local verification test of the application layout, run the following:

```bash
git clone <repo>
cd stockflow
pip install -r requirements.txt
flask db upgrade
flask run
```

## Folder Structure

- `part1/` — Code review findings and corrected product creation endpoint.
- `part2/` — Database schema DDL and deep-dive design documentation.
- `part3/` — Low-stock alert endpoint implementation and design notes.
