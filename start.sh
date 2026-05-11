#!/bin/bash
set -e

export PATH="/opt/venv/bin:$PATH"

echo "Starting PostgreSQL service..."
service postgresql start

echo "Waiting for PostgreSQL to be ready..."
for i in {1..30}; do
    if su - postgres -c "psql -c 'SELECT 1'" > /dev/null 2>&1; then
        break
    fi
    echo "Waiting... ($i/30)"
    sleep 1
done

echo "Setting up database..."
su - postgres -c "psql -c \"CREATE USER closing_user WITH PASSWORD 'closing_password'\"" 2>/dev/null || true
su - postgres -c "psql -c \"CREATE DATABASE closing_system\"" 2>/dev/null || true
su - postgres -c "psql -c \"GRANT ALL PRIVILEGES ON DATABASE closing_system TO closing_user\"" 2>/dev/null || true
su - postgres -c "psql -d closing_system -c \"GRANT ALL ON SCHEMA public TO closing_user\"" 2>/dev/null || true

echo "Creating enum types..."
su - postgres -c "psql -d closing_system -c \"
DO \\\$\\$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'user_role') THEN
        CREATE TYPE user_role AS ENUM ('accountant', 'finance_manager', 'auditor', 'admin');
    END IF;
END
\\\$\\$;
\""

su - postgres -c "psql -d closing_system -c \"
DO \\\$\\$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'periodstatus') THEN
        CREATE TYPE periodstatus AS ENUM ('open', 'checking', 'ready_to_close', 'closed');
    END IF;
END
\\\$\\$;
\""

su - postgres -c "psql -d closing_system -c \"
DO \\\$\\$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'checkstatus') THEN
        CREATE TYPE checkstatus AS ENUM ('not_run', 'passed', 'failed', 'confirmed');
    END IF;
END
\\\$\\$;
\""

su - postgres -c "psql -d closing_system -c \"
DO \\\$\\$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'auditaction') THEN
        CREATE TYPE auditaction AS ENUM ('login', 'create_period', 'start_precheck', 'confirm_anomaly', 'execute_close', 'submit_adjustment', 'view_report', 'config_check_items');
    END IF;
END
\\\$\\$;
\""

echo "Running database migrations..."
cd /app
export DATABASE_URL="postgresql+asyncpg://closing_user:closing_password@localhost:5432/closing_system"
export SECRET_KEY="your-super-secret-key-change-in-production"
export ALGORITHM="HS256"
export ACCESS_TOKEN_EXPIRE_MINUTES="30"

alembic upgrade head

echo "Running seed data..."
python -m app.init_db

echo "Starting API server..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
