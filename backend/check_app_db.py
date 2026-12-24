import asyncio

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import settings


async def main():
    engine = create_async_engine(settings.database_url_app)
    async with engine.connect() as connection:
        result = await connection.execute(
            text("SELECT current_user, rolsuper FROM pg_roles WHERE rolname = current_user")
        )
        print(result.one())
    await engine.dispose()


asyncio.run(main())