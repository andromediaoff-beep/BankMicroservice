# auth.py
from fastapi import APIRouter, Depends, HTTPException, status, Form
from fastapi.responses import HTMLResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from database import get_db
from models import User, Account
from schemas import UserOut
from security import (
    hash_password,
    verify_password,
    create_access_token
)

router = APIRouter(
    prefix="/auth",
    tags=["Auth"]
)


# Регистрация
@router.get("/register_page", response_class=HTMLResponse, summary="Форма регистрации нового пользователя")
async def register_page():
    return """
    <h1>Register</h1>
    <form action="/auth/register" method="post">
        <label>Username:</label><input name="username"><br>
        <label>Password:</label><input type="password" name="password"><br>
        <button type="submit">Register</button>
    </form>
    """

@router.post("/register", response_model=UserOut, summary="Регистрация нового пользователя")
async def register_user(
        username: str = Form(...),
        password: str = Form(...),
        db: AsyncSession = Depends(get_db)
):
    # Проверяем, существует ли логин
    existing_user = await db.scalar(
        select(User).filter_by(username=username)
    )

    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Пользователь с таким username уже существует"
        )

    # Хешируем пароль
    hashed = hash_password(password)

    # Создаём пользователя
    user = User(
        username=username,
        hashed_password=hashed,
        is_active=True  # Только зарегестрированные
    )

    # Создаём счёт
    account = Account(
        user=user,
        balance=0,
        is_active=True
    )

    db.add(user)
    db.add(account)

    await db.commit()
    await db.refresh(user)

    return user


# Логин
@router.get("/login_page", response_class=HTMLResponse, summary="Форма входа пользователя в систему")
async def login_page():
    return """
    <h1>Login</h1>
    <form action="/auth/login" method="post">
        <label>Username:</label><input name="username"><br>
        <label>Password:</label><input type="password" name="password"><br>
        <button type="submit">Login</button>
    </form>
    """

@router.post("/login", summary="Вход пользователя в систему")
async def login(
        username: str = Form(...),
        password: str = Form(...),
        db: AsyncSession = Depends(get_db)
):

    user = await db.scalar(
        select(User).filter_by(username=username)
    )

    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Неверное имя пользователя"
        )

    if not verify_password(password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Неверный пароль"
        )

    # Генерируем JWT
    token = create_access_token({"sub": user.username})

    return {
        "access_token": token,
        "token_type": "bearer"
    }
