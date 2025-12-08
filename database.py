# database.py
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import declarative_base

DATABASE_URL = "sqlite+aiosqlite:///./bank.db"

# Создаем движок, или же объект, который управляет подключением к базе
engine = create_async_engine(
    DATABASE_URL,
    echo=True,
    future=True
)

# Фабрика сессий — через нее создаются объекты сессии для запросов
async_session = async_sessionmaker(
    engine,
    expire_on_commit=False,
    class_=AsyncSession
)

# Базовый класс для моделей
Base = declarative_base()


# Функция зависимость для эндпоинтов — FastAPI будет выдавать сессию
async def get_db():
    async with async_session() as session:
        yield session
