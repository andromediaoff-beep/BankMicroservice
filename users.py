# users.py
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List

from database import get_db
from models import User, Account
from schemas import UserOut, UserUpdate, UserProfileOut
from security import get_current_user, hash_password

router = APIRouter(
    prefix="/users",
    tags=["Users"]
)


# GET: Получить свой профиль
@router.get("/me", response_model=UserProfileOut, summary="Получить свой профиль")
async def get_my_profile(
        db: AsyncSession = Depends(get_db),
        current_user: User = Depends(get_current_user),
):

    query = select(Account).filter_by(user_id=current_user.id, is_active=True)
    result = await db.execute(query)
    accounts = result.scalars().all()

    return {
        "id": current_user.id,
        "username": current_user.username,
        "is_active": current_user.is_active,
        "accounts": accounts
    }


# GET: Найти пользователя по username
@router.get("/{username}", response_model=UserOut, summary="Найти пользователя по username")
async def get_user_by_username(
        username: str,
        db: AsyncSession = Depends(get_db),
):
    """
    Поиск пользователя по username (публичная информация)
    """
    user = await db.scalar(
        select(User).filter_by(username=username)
    )

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="Пользователь не найден"
        )

    return user


# GET: Список пользователей
@router.get("/", response_model=List[UserOut], summary="Список пользователей")
async def list_users(
        skip: int = Query(0, ge=0, description="Количество пропущенных записей"),
        limit: int = Query(100, ge=1, le=100, description="Лимит записей"),
        db: AsyncSession = Depends(get_db),
        current_user: User = Depends(get_current_user),
):

    query = select(User).offset(skip).limit(limit)
    result = await db.execute(query)
    users = result.scalars().all()

    return users


# PATCH: Обновить свой профиль
@router.patch("/me", response_model=UserOut, summary="Обновить свой профиль")
async def update_my_profile(
        user_data: UserUpdate,
        db: AsyncSession = Depends(get_db),
        current_user: User = Depends(get_current_user),
):

    # Частичное обновление данных пользователя
    update_data = user_data.model_dump(exclude_unset=True)

    if not update_data:
        raise HTTPException(
            status_code=400,
            detail="Нет данных для обновления"
        )

    # Обновляем username если нужно
    if 'username' in update_data and update_data['username'] != current_user.username:
        existing_user = await db.scalar(
            select(User).filter_by(username=update_data['username'])
        )
        if existing_user is not None:
            raise HTTPException(
                status_code=400,
                detail="Пользователь с таким username уже существует"
            )
        current_user.username = update_data['username']

    # Обновляем пароль если нужно
    if 'password' in update_data:
        current_user.hashed_password = hash_password(update_data['password'])

    await db.commit()
    await db.refresh(current_user)

    return current_user


# PUT: Полное обновление профиля
@router.put("/me", response_model=UserOut, summary="Полное обновление профиля")
async def replace_my_profile(
        user_data: UserUpdate,
        db: AsyncSession = Depends(get_db),
        current_user: User = Depends(get_current_user),
):

    # Полное обновление данных пользователя (все поля обязательны)
    if user_data.username is None or user_data.password is None:
        raise HTTPException(
            status_code=422,
            detail="Для PUT запроса оба поля обязательны"
        )

    # Проверяем username
    if user_data.username != current_user.username:
        existing_user = await db.scalar(
            select(User).filter_by(username=user_data.username)
        )
        if existing_user is not None:
            raise HTTPException(
                status_code=400,
                detail="Пользователь с таким username уже существует"
            )

    # Обновляем все поля
    current_user.username = user_data.username
    current_user.hashed_password = hash_password(user_data.password)

    await db.commit()
    await db.refresh(current_user)

    return current_user


# DELETE: Удалить аккаунт
@router.delete("/me", summary="Удалить аккаунт (архивация)")
async def delete_account(
        db: AsyncSession = Depends(get_db),
        current_user: User = Depends(get_current_user),
):
    # Архивируем все счета пользователя
    result = await db.execute(
        select(Account).filter_by(user_id=current_user.id)
    )
    accounts = result.scalars().all()

    for acc in accounts:
        acc.is_active = False

    # Архивируем пользователя
    current_user.is_active = False

    await db.commit()

    return {"message": "Аккаунт и все счета помещены в архив"}