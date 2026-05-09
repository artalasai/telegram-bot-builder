# Project Setup

## Full bot.py Entry Point

```python
"""
Bot entry point — aiogram 3.x async polling.
"""
import asyncio, logging, socket
from aiohttp.resolver import AsyncResolver
from aiohttp.abc import AbstractResolver
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ParseMode

from config import config
from database import init_db, engine as db_engine

logger = logging.getLogger(__name__)

class TelegramDNSResolver(AbstractResolver):
    """Override DNS for api.telegram.org (bypass blocking in RF/CIS)."""
    def __init__(self, ip: str):
        self._real = AsyncResolver()
        self._ip = ip
    async def resolve(self, host, port, family):
        if host == "api.telegram.org":
            return [{
                "hostname": host, "host": self._ip,
                "port": port, "family": socket.AF_INET, "proto": 0
            }]
        return await self._real.resolve(host, port, family)
    async def close(self): await self._real.close()

def create_session():
    session = AiohttpSession()
    if config.telegram_api_ip:
        session._connector_init["resolver"] = TelegramDNSResolver(config.telegram_api_ip)
        session._connector_init["family"] = socket.AF_INET
        session._connector_init["force_close"] = True
    if config.proxy_url:
        from aiohttp_socks import ProxyConnector
        connector = ProxyConnector.from_url(config.proxy_url)
        session._connector_type = lambda **kw: connector
    return session

async def set_commands(bot: Bot):
    from aiogram.types import BotCommand
    commands = [
        BotCommand(command="start", description="Главное меню"),
        BotCommand(command="help", description="Помощь"),
        BotCommand(command="daily", description="Карта дня"),
        BotCommand(command="profile", description="Мой профиль"),
        BotCommand(command="subscribe", description="Премиум"),
    ]
    await bot.set_my_commands(commands)

async def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    logger.info("Starting bot...")

    bot = Bot(token=config.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.MARKDOWN), session=create_session())
    dp = Dispatcher()

    # Import & register routers
    from handlers.start import start_router
    from handlers.spread import spread_router
    from handlers.cards import cards_router
    from handlers.learning import learning_router
    from handlers.games import games_router
    from handlers.daily import daily_router
    from handlers.profile import profile_router
    from handlers.admin import admin_router
    from handlers.premium import premium_router
    from handlers.masters import masters_router

    dp.include_routers(
        start_router, spread_router, cards_router, learning_router,
        games_router, daily_router, profile_router, admin_router,
        premium_router, masters_router,
    )

    # Middleware
    from middleware.premium_middleware import PremiumMiddleware
    dp.message.middleware(PremiumMiddleware())
    dp.callback_query.middleware(PremiumMiddleware())

    # Init DB
    await init_db()

    # Set commands
    await set_commands(bot)

    # Start polling
    await bot.delete_webhook(drop_pending_updates=True)
    logger.info("Bot is running!")
    try:
        await dp.start_polling(bot, timeout=30, none_stop=True)
    finally:
        await bot.session.close()
        await db_engine.dispose()
        logger.info("Bot stopped.")

if __name__ == "__main__":
    asyncio.run(main())
```

## config.py Template

```python
import os
from dataclasses import dataclass
from typing import List
from dotenv import load_dotenv
load_dotenv()

@dataclass
class Config:
    bot_token: str = os.getenv("BOT_TOKEN", "")
    database_url: str = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///data/bot.db")
    admin_ids_raw: str = os.getenv("ADMIN_IDS", "")
    telegram_api_ip: str = os.getenv("TELEGRAM_API_IP", "")
    proxy_url: str = os.getenv("PROXY_URL", "")

    # Free limits
    free_daily_spreads: int = 3
    free_daily_games: int = 2
    premium_daily_spreads: int = 999
    premium_daily_games: int = 999

    # AI config
    ai_api_key: str = os.getenv("AI_API_KEY", "")
    ai_model: str = "deepseek/deepseek-chat"
    ai_temperature: float = 0.8
    ai_max_tokens_free: int = 800
    ai_max_tokens_premium: int = 2500

    @property
    def admin_ids(self) -> List[int]:
        if not self.admin_ids_raw: return []
        return [int(x.strip()) for x in self.admin_ids_raw.split(",") if x.strip()]

config = Config()
```

## models.py Template

```python
from datetime import datetime, date
from typing import Optional, List
from sqlalchemy import Integer, String, Text, Boolean, DateTime, Date, ForeignKey, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

class Base(DeclarativeBase): pass

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    telegram_id: Mapped[int] = mapped_column(Integer, unique=True, nullable=False, index=True)
    username: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    first_name: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    language: Mapped[str] = mapped_column(String(8), default="ru")
    preferred_deck: Mapped[str] = mapped_column(String(32), default="rider_waite")
    subscription_status: Mapped[str] = mapped_column(String(16), default="free")  # free | premium
    subscription_until: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    # Relationships (lazy="selectin" for async)
    spreads: Mapped[List["SpreadHistory"]] = relationship("SpreadHistory", back_populates="user", lazy="selectin")
    quiz_results: Mapped[List["QuizResult"]] = relationship("QuizResult", back_populates="user", lazy="selectin")
    lessons: Mapped[List["LessonProgress"]] = relationship("LessonProgress", back_populates="user", lazy="selectin")
    consultations: Mapped[List["ConsultationBooking"]] = relationship("ConsultationBooking", back_populates="user", lazy="selectin")

    @property
    def is_premium_active(self) -> bool:
        if self.subscription_status != "premium" or not self.subscription_until: return False
        return self.subscription_until.replace(tzinfo=None) > datetime.utcnow()

class SpreadHistory(Base):
    __tablename__ = "spread_history"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    spread_name: Mapped[str] = mapped_column(String(64), nullable=False)
    cards_json: Mapped[str] = mapped_column(Text, nullable=False)
    question: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ai_analysis: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    user: Mapped["User"] = relationship("User", back_populates="spreads")

class QuizResult(Base):
    __tablename__ = "quiz_results"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    quiz_type: Mapped[str] = mapped_column(String(32), nullable=False)
    score: Mapped[int] = mapped_column(Integer, default=0)
    total: Mapped[int] = mapped_column(Integer, default=0)
    answers_json: Mapped[str] = mapped_column(Text, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    user: Mapped["User"] = relationship("User", back_populates="quiz_results")

class LessonProgress(Base):
    __tablename__ = "lesson_progress"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    lesson_id: Mapped[str] = mapped_column(String(64), nullable=False)
    completed: Mapped[bool] = mapped_column(Boolean, default=False)
    score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    user: Mapped["User"] = relationship("User", back_populates="lessons")

class ConsultationBooking(Base):
    __tablename__ = "consultation_bookings"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    master_id: Mapped[str] = mapped_column(String(64), nullable=False)
    service_name: Mapped[str] = mapped_column(String(128), nullable=False)
    price_stars: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")  # pending|paid|completed|cancelled
    payload_id: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    master_contact: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    paid_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    user: Mapped["User"] = relationship("User", back_populates="consultations")
```

## database.py Template

```python
import os, logging
from datetime import datetime
from contextlib import asynccontextmanager
from typing import Optional, List, AsyncIterator
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy import select, func
from models import Base, User, SpreadHistory

logger = logging.getLogger(__name__)
_engine = None
_session_maker = None

def ensure_data_dir():
    os.makedirs(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data"), exist_ok=True)

async def init_db():
    global _engine, _session_maker
    ensure_data_dir()
    from config import config
    _engine = create_async_engine(config.database_url, echo=False)
    async with _engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    _session_maker = async_sessionmaker(_engine, class_=AsyncSession, expire_on_commit=False)
    logger.info(f"DB initialized: {config.database_url}")
    return _engine

@asynccontextmanager
async def get_session() -> AsyncIterator[AsyncSession]:
    if _session_maker is None: raise RuntimeError("DB not initialized. Call init_db()")
    async with _session_maker() as session:
        try:
            yield session
            await session.commit()
        except:
            await session.rollback()
            raise
        finally:
            await session.close()

# Get-or-create user
async def get_user(telegram_id: int) -> User:
    async with get_session() as session:
        result = await session.execute(select(User).where(User.telegram_id == telegram_id))
        user = result.scalar_one_or_none()
        if not user:
            user = User(telegram_id=telegram_id)
            session.add(user)
            await session.flush()
            await session.refresh(user)
        return user

async def update_user(user_id: int, **kwargs) -> Optional[User]:
    async with get_session() as session:
        user = await session.get(User, user_id)
        if not user: return None
        for k, v in kwargs.items():
            if hasattr(user, k): setattr(user, k, v)
        await session.flush()
        await session.refresh(user)
        return user
```
