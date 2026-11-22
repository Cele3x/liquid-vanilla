from typing import Optional

from motor.motor_asyncio import AsyncIOMotorClient

from .config import settings

# One client for the whole process. A Motor client owns a connection pool, so building
# one per request paid the TCP and authentication handshake on every call.
_client: Optional[AsyncIOMotorClient] = None


def get_client() -> AsyncIOMotorClient:
    """
    Return the process-wide MongoDB client, creating it on first use.

    Creating the client does not connect; the pool opens connections lazily.

    :returns: Shared Motor client
    """
    global _client
    if _client is None:
        _client = AsyncIOMotorClient(settings.MONGO_URL)
    return _client


def close_client() -> None:
    """
    Close the shared client and its connection pool, if one was created.
    """
    global _client
    if _client is not None:
        _client.close()
        _client = None


async def check_connection():
    """
    Log whether the configured MongoDB server answers.
    """
    try:
        conn = await get_client().server_info()
        # Host and database only: the URL carries the password
        print(f'Connected to MongoDB {conn.get("version")} on '
              f'{settings.MONGO_HOST}:{settings.MONGO_PORT}/{settings.MONGO_DATABASE}!')
    except Exception as e:
        print(f'Could not connect to MongoDB: {e}')


async def get_db():
    """
    Provide a database handle for the duration of a request.

    The handle is bound to the shared client, which stays open across requests.
    Exceptions raised by the route are re-raised so FastAPI can turn them into a
    response; swallowing them here would surface every error as a bare 500.

    :returns: Database handle bound to the configured database
    """
    yield get_client().get_database(settings.MONGO_DATABASE)
