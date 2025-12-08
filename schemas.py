# schemas.py
from pydantic import BaseModel, Field
from typing import Optional, List

# Пользователь
class UserOut(BaseModel):
    id: int
    username: str
    is_active: bool

    class Config:
        from_attributes = True

# Обновление пользователя
class UserUpdate(BaseModel):
    username: Optional[str] = Field(None, min_length=3)
    password: Optional[str] = Field(None, min_length=4)

    class Config:
        from_attributes = True


# Счет

# Схема для создания нового счета
class AccountCreate(BaseModel):
    account_name: Optional[str] = Field(None, description="Название счета")
    account_type: str = Field("savings", description="Тип счета: main/savings/investment")

# Схема для обновления счета
class AccountUpdate(BaseModel):
    account_name: Optional[str] = None
    account_type: Optional[str] = None

class AccountOut(BaseModel):
    id: int
    balance: float
    is_active: bool
    account_name: Optional[str] = None
    account_type: str = "main"
    user_id: int

    class Config:
        from_attributes = True


class DepositRequest(BaseModel):
    amount: float = Field(..., gt=0)


class WithdrawRequest(BaseModel):
    amount: float = Field(..., gt=0)


class TransferRequest(BaseModel):
    target_username: str
    amount: float = Field(..., gt=0)

# Полный вывод пользователя и счетов
class UserProfileOut(BaseModel):
    id: int
    username: str
    is_active: bool
    accounts: Optional[List['AccountOut']] = None  # Можно None

    class Config:
        from_attributes = True