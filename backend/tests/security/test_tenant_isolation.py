
import asyncio
from uuid import uuid4

import pytest
from sqlalchemy import text
from starlette.requests import Request

from app.core.database import admin_engine, app_engine, get_db


def test_get_db_rejects_missing_tenant_context():
    async def run():
        request = Request(
            {
                "type": "http",
                "method": "GET",
                "path": "/test",
                "headers": [],
                "query_string": b"",
                "server": ("testserver", 80),
                "client": ("testclient", 12345),
                "scheme": "http",
            }
        )

        with pytest.raises(
            RuntimeError,
            match="Tenant context is required",
        ):
            await anext(get_db(request))

    asyncio.run(run())


def test_postgres_rls_isolates_tenant_rows():
    async def run():
        table_name = f"rls_test_{uuid4().hex}"
        tenant_a = str(uuid4())
        tenant_b = str(uuid4())

        try:
            async with admin_engine.begin() as connection:
                await connection.execute(
                    text(f"""
                        CREATE TABLE {table_name} (
                            id UUID PRIMARY KEY,
                            tenant_id UUID NOT NULL,
                            value TEXT NOT NULL
                        )
                    """)
                )

                await connection.execute(
                    text(f"SELECT enable_rls('{table_name}'::regclass)")
                )

                await connection.execute(
                    text(f"GRANT SELECT ON {table_name} TO app_user")
                )

                await connection.execute(
                    text(f"""
                        INSERT INTO {table_name} (id, tenant_id, value)
                        VALUES
                            (:id_a, :tenant_a, 'Tenant A record'),
                            (:id_b, :tenant_b, 'Tenant B record')
                    """),
                    {
                        "id_a": str(uuid4()),
                        "tenant_a": tenant_a,
                        "id_b": str(uuid4()),
                        "tenant_b": tenant_b,
                    },
                )

            async with app_engine.connect() as connection, connection.begin():
                await connection.execute(
                    text(
                        "SELECT set_config("
                        "'app.current_tenant_id', :tenant_id, true)"
                    ),
                    {"tenant_id": tenant_a},
                )

                result = await connection.execute(
                    text(f"SELECT value FROM {table_name}")
                )
                tenant_a_rows = result.scalars().all()

            assert tenant_a_rows == ["Tenant A record"]

            async with app_engine.connect() as connection, connection.begin():
                await connection.execute(
                    text(
                        "SELECT set_config("
                        "'app.current_tenant_id', :tenant_id, true)"
                    ),
                    {"tenant_id": tenant_b},
                )

                result = await connection.execute(
                    text(f"SELECT value FROM {table_name}")
                )
                tenant_b_rows = result.scalars().all()

            assert tenant_b_rows == ["Tenant B record"]

        finally:
            async with admin_engine.begin() as connection:
                await connection.execute(
                    text(f"DROP TABLE IF EXISTS {table_name}")
                )

    asyncio.run(run())

