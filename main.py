# main.py
import uvicorn
from fastapi import FastAPI, Request
from contextlib import asynccontextmanager
from fastapi.responses import HTMLResponse, JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from database import engine, Base
from auth import router as auth_router
from accounts import router as accounts_router
from users import router as users_router

# Запуск сервера
#uvicorn main:app --reload --port 8165

# Создать таблицы при старте (SQLite)
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield


app = FastAPI(
    title="Banking API",
    description="Учебная микро-система интернет-банка",
    version="1.0.0",
    lifespan=lifespan
)

@app.exception_handler(StarletteHTTPException)
async def error_404_handler(request: Request, exc: StarletteHTTPException):
    if exc.status_code == 404:
        return JSONResponse(
            status_code=404,
            content={"error": "Not Found", "path": str(request.url.path)}
        )
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail}
    )

# Подключаем все роутеры
app.include_router(auth_router)
app.include_router(accounts_router)
app.include_router(users_router)



# Корневой эндпоинт
@app.get("/", response_class=HTMLResponse, tags=["Info"])
async def root():
    return """
    <html>
        <head>
            <title>Banking API</title>
        </head>
        <body>
            <h1>Banking API</h1>
            <p>Учебная микро-система интернет-банка</p>

            <h2>Разделы</h2>
            <ul>
                <li><a href="/auth/login_page">Login</a></li>
                <li><a href="/auth/register_page">Register</a></li>
                <li><a href="/users/">Users list</a></li>
                <li><a href="/accounts/">Accounts List</a></li>
            </ul>

            <h3>Swagger UI</h3>
            <a href="/docs">/docs</a>

            <h3>ReDoc</h3>
            <a href="/redoc">/redoc</a>
        </body>
    </html>
    """

if __name__ == '__main__':
    uvicorn.run(app)