# Database schema and migrations

```mermaid
erDiagram
  PRODUCTS ||--|| PRODUCT_SPECIFICATIONS : has
  PRODUCTS ||--o{ LISTINGS : offered_as
  RETAILERS ||--o{ LISTINGS : supplies
  LISTINGS ||--o{ PRICE_OBSERVATIONS : observed_at
  PRODUCTS {
    string id PK
    string identity_key UK
    string brand
    string model_number
    string category
    string condition
    boolean is_demo
  }
  PRODUCT_SPECIFICATIONS {
    string product_id PK,FK
    json values
  }
  LISTINGS {
    string id PK
    string product_id FK
    string retailer_id FK
    string source_url
    numeric price
    string currency
    string availability
    string quality
    timestamp checked_at
  }
  PRICE_OBSERVATIONS {
    int id PK
    string listing_id FK
    numeric price
    string currency
    timestamp observed_at
  }
```

Specifications are a one-to-one validated JSON record, with category-specific
keys defined by Pydantic. Products and retailer offers remain separate entities.
Retailers store names/domains/demo status. Jobs store source ID, status, start/end
timestamps, imported counts and errors. No search-query or personal-data table is used.

Identity hashes are unique. Listings are unique by retailer, source URL and
canonical product. Observations are unique by listing and timestamp. Price columns
use fixed-point NUMERIC; negative current prices are rejected by schema and input
validation. Indexes cover category, brand, demo mode, listing product IDs and history.

When a source URL changes configuration, ingestion creates a distinct listing
identity and marks the old listing superseded/unknown availability. Old observations
stay attached to their original configuration. Older imports cannot overwrite a
more recent observation. Reimporting a fixture never fabricates history.

Run `python -m app.migrate` from `backend/`. The runner takes a PostgreSQL transaction
advisory lock, creates `schema_versions`, applies ordered unapplied `.sql` files and
records each version within the same transaction. Migrations contain plain DDL,
with no embedded semicolons in strings or procedural bodies. For future procedural
migrations, adopt a full SQL parser or Alembic before extending this runner.

The initial migration was executed against PostgreSQL 18.6 in standalone mode.
The normal networked SQLAlchemy/psycopg migration command remains unverified in this
sandbox. Compose specifies PostgreSQL 17; that container was not runnable here.

Keep applied migration files immutable. Add numbered migrations for changes. Back
up before migrating a real catalog. The first migration creates a new schema;
rollback is restoration of that backup (or discarding an explicitly disposable
development database). No destructive automatic downgrade is provided.
