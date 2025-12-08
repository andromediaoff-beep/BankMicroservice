# accounts.py
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List, Optional

from database import get_db
from models import User, Account
from schemas import (
    AccountOut,
    DepositRequest,
    WithdrawRequest,
    TransferRequest,
)
from security import get_current_user

router = APIRouter(
    prefix="/accounts",
    tags=["Accounts"]
)


# Создать новый счет
@router.post("/", response_model=AccountOut, summary="Создать новый счет")
async def create_account(
        account_name: Optional[str] = Query(None, description="Название счета"),
        account_type: str = Query("savings", description="Тип счета: main/savings/investment"),
        db: AsyncSession = Depends(get_db),
        current_user: User = Depends(get_current_user),
):

    # Создаем новый счет
    account = Account(
        user_id=current_user.id,
        balance=0.0,
        is_active=True,
        account_name=account_name,
        account_type=account_type
    )

    db.add(account)
    await db.commit()
    await db.refresh(account)

    return account


# Получить все счета пользователя
@router.get("/", response_model=List[AccountOut], summary="Получить все счета пользователя")
async def get_all_accounts(
        db: AsyncSession = Depends(get_db),
        current_user: User = Depends(get_current_user),
):

    # Получить список всех счетов пользователя

    query = select(Account).filter_by(user_id=current_user.id, is_active=True)
    result = await db.execute(query)
    accounts = result.scalars().all()

    return accounts


# Получить конкретный счет по ID
@router.get("/{account_id}", response_model=AccountOut, summary="Получить счет по ID")
async def get_account_by_id(
        account_id: int,
        db: AsyncSession = Depends(get_db),
        current_user: User = Depends(get_current_user),
):

    # Получить информацию о конкретном счете
    account = await db.scalar(
        select(Account).filter_by(id=account_id, user_id=current_user.id, is_active=True)
    )

    if account is None:
        raise HTTPException(status_code=404, detail="Счёт не найден")

    return account


# Пополнить конкретный счет
@router.post("/{account_id}/deposit", summary="Пополнение счёта")
async def deposit_to_account(
        account_id: int,
        data: DepositRequest,
        db: AsyncSession = Depends(get_db),
        current_user: User = Depends(get_current_user),
):

    account = await db.scalar(
        select(Account).filter_by(id=account_id, user_id=current_user.id, is_active=True)
    )

    if account is None:
        raise HTTPException(404, "Счёт не найден")

    account.balance += data.amount

    await db.commit()
    await db.refresh(account)

    return {"message": "Баланс пополнен", "balance": account.balance}


# Снять с конкретного счета
@router.post("/{account_id}/withdraw", summary="Снятие со счёта")
async def withdraw_from_account(
        account_id: int,
        data: WithdrawRequest,
        db: AsyncSession = Depends(get_db),
        current_user: User = Depends(get_current_user),
):

    account = await db.scalar(
        select(Account).filter_by(id=account_id, user_id=current_user.id, is_active=True)
    )

    if not account:
        raise HTTPException(404, "Счёт не найден")

    if account.balance < data.amount:
        raise HTTPException(400, "Недостаточно средств")

    account.balance -= data.amount

    await db.commit()
    await db.refresh(account)

    return {"message": "Снятие выполнено", "balance": account.balance}


# Перевод между своими счетами
@router.post("/{from_account_id}/transfer-to/{to_account_id}", summary="Перевод между своими счетами")
async def transfer_between_own_accounts(
        from_account_id: int,
        to_account_id: int,
        data: DepositRequest,  # Используем ту же схему для суммы
        db: AsyncSession = Depends(get_db),
        current_user: User = Depends(get_current_user),
):

    # Проверяем что это не один и тот же счет
    if from_account_id == to_account_id:
        raise HTTPException(400, "Нельзя переводить на тот же счет")

    # Получаем счет-отправитель
    account_from = await db.scalar(
        select(Account).filter_by(id=from_account_id, user_id=current_user.id, is_active=True)
    )

    if account_from is None:
        raise HTTPException(404, "Счет-отправитель не найден")

    # Получаем счет-получатель
    account_to = await db.scalar(
        select(Account).filter_by(id=to_account_id, user_id=current_user.id, is_active=True)
    )

    if account_to is None:
        raise HTTPException(404, "Счет-получатель не найден")

    # Проверяем баланс
    if account_from.balance < data.amount:
        raise HTTPException(400, "Недостаточно средств для перевода")

    # Выполняем перевод
    account_from.balance -= data.amount
    account_to.balance += data.amount

    await db.commit()

    return {
        "message": "Перевод выполнен успешно",
        "from_account_balance": account_from.balance,
        "to_account_balance": account_to.balance
    }


# Перевод другому пользователю
@router.post("/{account_id}/transfer-to-user", summary="Перевод другому пользователю")
async def transfer_to_other_user(
        account_id: int,
        data: TransferRequest,
        db: AsyncSession = Depends(get_db),
        current_user: User = Depends(get_current_user),
):
    # Получаем счет-отправитель
    account_from = await db.scalar(
        select(Account).filter_by(id=account_id, user_id=current_user.id, is_active=True)
    )

    if account_from is None:
        raise HTTPException(404, "Ваш счёт не найден")

    if account_from.balance < data.amount:
        raise HTTPException(400, "Недостаточно средств для перевода")

    # Получатель
    target_user = await db.scalar(
        select(User).filter_by(username=data.target_username, is_active=True)
    )

    if target_user is None:
        raise HTTPException(404, "Получатель не найден или аккаунт заблокирован")

    # Ищем активный счет получателя (например, основной)
    account_to = await db.scalar(
        select(Account).filter_by(user_id=target_user.id, is_active=True, account_type="main")
    )

    # Если у получателя нет основного счета, берем первый активный
    if account_to is None:
        account_to = await db.scalar(
            select(Account).filter_by(user_id=target_user.id, is_active=True)
        )

    if account_to is None:
        raise HTTPException(404, "У получателя нет активных счетов")

    # Выполняем перевод
    account_from.balance -= data.amount
    account_to.balance += data.amount

    await db.commit()

    return {"message": "Перевод выполнен успешно"}


# Обновить информацию о счете
@router.patch("/{account_id}", response_model=AccountOut, summary="Обновить информацию о счете")
async def update_account(
        account_id: int,
        account_name: Optional[str] = Query(None),
        account_type: Optional[str] = Query(None),
        db: AsyncSession = Depends(get_db),
        current_user: User = Depends(get_current_user),
):
    # Обновить информацию о счете (название, тип)

    account = await db.scalar(
        select(Account).filter_by(id=account_id, user_id=current_user.id, is_active=True)
    )

    if account is None:
        raise HTTPException(404, "Счёт не найден")

    if account_name is not None:
        account.account_name = account_name

    if account_type is not None:
        account.account_type = account_type

    await db.commit()
    await db.refresh(account)

    return account


# Закрыть счет (мягкое удаление)
@router.delete("/{account_id}", summary="Архивировать счёт")
async def archive_account(
        account_id: int,
        db: AsyncSession = Depends(get_db),
        current_user: User = Depends(get_current_user),
):
    account = await db.scalar(
        select(Account).filter_by(id=account_id, user_id=current_user.id, is_active=True)
    )

    if account is None:
        raise HTTPException(404, "Счёт не найден")

    account.is_active = False
    await db.commit()
    return {"message": "Счёт помещен в архив"}

# Восстановить счет
@router.post("/{account_id}/restore", summary="Восстановить счёт из архива")
async def restore_account(
        account_id: int,
        db: AsyncSession = Depends(get_db),
        current_user: User = Depends(get_current_user),
):
    account = await db.scalar(
        select(Account).filter_by(id=account_id, user_id=current_user.id, is_active=False)  # is_active=False!
    )

    if account is None:
        raise HTTPException(404, "Счёт не найден в архиве")

    account.is_active = True
    await db.commit()
    return {"message": "Счёт восстановлен", "account": account}