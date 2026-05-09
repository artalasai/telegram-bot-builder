#!/usr/bin/env python3
"""
Generate a Telegram bot project scaffold from templates.

Usage:
    python scripts/scaffold_bot.py my-new-bot /path/to/projects

This creates:
    my-new-bot/
    ├── bot.py, config.py, models.py, database.py
    ├── handlers/ (start.py, profile.py)
    ├── utils/ (keyboards.py, md_sanitize.py)
    ├── middleware/ (premium_middleware.py)
    ├── knowledge/ (__init__.py)
    ├── assets/
    ├── scripts/
    ├── data/
    └── .env.example
"""

import os
import sys
import shutil

BOT_PY = '''"""Bot entry point."""
import asyncio, logging, socket
from aiohttp.resolver import AsyncResolver
from aiohttp.abc import AbstractResolver
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ParseMode
from config import config
from database import init_db

logger = logging.getLogger(__name__)

class TelegramDNSResolver(AbstractResolver):
    def __init__(self, ip: str):
        self._real = AsyncResolver(); self._ip = ip
    async def resolve(self, host, port, family):
        if host == "api.telegram.org":
            return [{"hostname": host, "host": self._ip, "port": port, "family": socket.AF_INET, "proto": 0}]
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
        session._connector_type = lambda **kw: ProxyConnector.from_url(config.proxy_url)
    return session

async def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    logger.info("Starting bot...")

    bot = Bot(token=config.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.MARKDOWN), session=create_session())
    dp = Dispatcher()

    from handlers.start import start_router
    from handlers.profile import profile_router

    dp.include_routers(start_router, profile_router)

    await init_db()
    await bot.delete_webhook(drop_pending_updates=True)
    logger.info("Bot is running!")
    try:
        await dp.start_polling(bot, timeout=30, none_stop=True)
    finally:
        await bot.session.close()
        logger.info("Bot stopped.")

if __name__ == "__main__":
    asyncio.run(main())
'''

CONFIG_PY = '''import os
from dataclasses import dataclass
from dotenv import load_dotenv
load_dotenv()

@dataclass
class Config:
    bot_token: str = os.getenv("BOT_TOKEN", "")
    database_url: str = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///data/bot.db")
    admin_ids_raw: str = os.getenv("ADMIN_IDS", "")
    telegram_api_ip: str = os.getenv("TELEGRAM_API_IP", "")
    proxy_url: str = os.getenv("PROXY_URL", "")

    @property
    def admin_ids(self):
        if not self.admin_ids_raw: return []
        return [int(x.strip()) for x in self.admin_ids_raw.split(",") if x.strip()]

config = Config()
'''

MODELS_PY = '''from datetime import datetime
from typing import Optional, List
from sqlalchemy import Integer, String, Text, Boolean, DateTime, ForeignKey
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

class Base(DeclarativeBase): pass

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    telegram_id: Mapped[int] = mapped_column(Integer, unique=True, nullable=False, index=True)
    username: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    first_name: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    subscription_status: Mapped[str] = mapped_column(String(16), default="free")
    subscription_until: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    @property
    def is_premium_active(self) -> bool:
        if self.subscription_status != "premium" or not self.subscription_until: return False
        return self.subscription_until.replace(tzinfo=None) > datetime.utcnow()
'''

DATABASE_PY = '''import os, logging
from contextlib import asynccontextmanager
from typing import Optional, AsyncIterator
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy import select
from models import Base, User

logger = logging.getLogger(__name__)
_engine = None
_session_maker = None

def ensure_data_dir():
    d = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
    os.makedirs(d, exist_ok=True)

async def init_db():
    global _engine, _session_maker
    ensure_data_dir()
    from config import config
    _engine = create_async_engine(config.database_url, echo=False)
    async with _engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    _session_maker = async_sessionmaker(_engine, class_=AsyncSession, expire_on_commit=False)
    logger.info(f"DB: {config.database_url}")
    return _engine

@asynccontextmanager
async def get_session() -> AsyncIterator[AsyncSession]:
    if _session_maker is None: raise RuntimeError("DB not initialized")
    async with _session_maker() as session:
        try:
            yield session; await session.commit()
        except:
            await session.rollback(); raise
        finally:
            await session.close()

async def get_user(telegram_id: int) -> User:
    async with get_session() as session:
        r = await session.execute(select(User).where(User.telegram_id == telegram_id))
        user = r.scalar_one_or_none()
        if not user:
            user = User(telegram_id=telegram_id)
            session.add(user)
            await session.flush()
            await session.refresh(user)
        return user
'''

START_PY = '''"""
Start and main menu handlers.
"""
import logging
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import CommandStart, Command
from database import get_user
from utils.keyboards import main_menu_kb, main_menu_inline_kb

logger = logging.getLogger(__name__)
start_router = Router()

@start_router.message(CommandStart())
async def cmd_start(message: Message):
    user = await get_user(message.from_user.id)
    await message.answer(
        f"Hello, {message.from_user.first_name or 'friend'}!",
        reply_markup=main_menu_kb()
    )
    await message.answer("Navigation:", reply_markup=main_menu_inline_kb())

@start_router.message(Command("help"))
async def cmd_help(message: Message):
    await message.answer("Help text here...")

async def _safe_edit(message, text, reply_markup=None):
    try:
        await message.edit_text(text, reply_markup=reply_markup)
    except Exception:
        await message.answer(text, reply_markup=reply_markup)
'''

KEYBOARDS_PY = '''from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton

def main_menu_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(keyboard=[
        [KeyboardButton(text="Profile")],
    ], resize_keyboard=True)

def main_menu_inline_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Profile", callback_data="menu:profile")],
    ])

def back_kb(destination: str = "menu_main") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Back", callback_data=destination)],
    ])
'''

MD_SANITIZE_PY = '''import re

_MD_CHARS = r'_*[]()~`>#+-=|{}.!'

def sanitize_md(text: str) -> str:
    """Escape markdown special characters to prevent parse errors."""
    result = []
    for ch in text:
        if ch in _MD_CHARS:
            result.append("\\\\" + ch)
        else:
            result.append(ch)
    return "".join(result)
'''

PROFILE_PY = '''import logging
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command
from database import get_user

logger = logging.getLogger(__name__)
profile_router = Router()

@profile_router.message(Command("profile"))
async def cmd_profile(message: Message):
    user = await get_user(message.from_user.id)
    await message.answer(f"Profile\\n\\nStatus: {user.subscription_status}")

@profile_router.callback_query(F.data == "menu:profile")
async def callback_profile_menu(callback: CallbackQuery):
    user = await get_user(callback.from_user.id)
    await callback.message.edit_text(f"Profile\\n\\nStatus: {user.subscription_status}")
    await callback.answer()
'''

ENV_EXAMPLE = '''BOT_TOKEN=your_bot_token_here
ADMIN_IDS=123456789,987654321
DATABASE_URL=sqlite+aiosqlite:///data/bot.db
TELEGRAM_API_IP=149.154.167.220
PROXY_URL=
'''

REQUIREMENTS = '''aiogram==3.18.0
aiosqlite==0.21.0
sqlalchemy[asyncio]==2.0.40
python-dotenv==1.1.0
aiohttp-socks==0.10.0
Pillow==11.2.0
'''


def scaffold(project_name: str, parent_dir: str):
    root = os.path.join(parent_dir, project_name)
    if os.path.exists(root):
        print(f"Error: {root} already exists")
        sys.exit(1)

    dirs = [
        root,
        os.path.join(root, "handlers"),
        os.path.join(root, "utils"),
        os.path.join(root, "middleware"),
        os.path.join(root, "knowledge"),
        os.path.join(root, "assets"),
        os.path.join(root, "scripts"),
        os.path.join(root, "data"),
    ]
    for d in dirs:
        os.makedirs(d)

    # Root files
    files = {
        "bot.py": BOT_PY,
        "config.py": CONFIG_PY,
        "models.py": MODELS_PY,
        "database.py": DATABASE_PY,
        ".env.example": ENV_EXAMPLE,
        "requirements.txt": REQUIREMENTS,
    }
    for name, content in files.items():
        with open(os.path.join(root, name), "w", encoding="utf-8") as f:
            f.write(content.lstrip("\n"))

    # Handlers
    handlers = {
        "start.py": START_PY,
        "__init__.py": "",
        "profile.py": PROFILE_PY,
    }
    for name, content in handlers.items():
        with open(os.path.join(root, "handlers", name), "w", encoding="utf-8") as f:
            f.write(content.lstrip("\n"))

    # Utils
    with open(os.path.join(root, "utils", "__init__.py"), "w") as f: pass
    with open(os.path.join(root, "utils", "keyboards.py"), "w", encoding="utf-8") as f:
        f.write(KEYBOARDS_PY.lstrip("\n"))
    with open(os.path.join(root, "utils", "md_sanitize.py"), "w", encoding="utf-8") as f:
        f.write(MD_SANITIZE_PY.lstrip("\n"))

    # Middleware
    with open(os.path.join(root, "middleware", "__init__.py"), "w") as f: pass
    with open(os.path.join(root, "middleware", "premium_middleware.py"), "w", encoding="utf-8") as f:
        f.write('"""Premium middleware stub."""\n')

    # Knowledge
    with open(os.path.join(root, "knowledge", "__init__.py"), "w") as f: pass

    # .gitignore
    with open(os.path.join(root, ".gitignore"), "w") as f:
        f.write(".env\n*.db\n__pycache__\n*.pyc\ndata/\n")

    print(f"[OK] Bot scaffold created at {root}")
    print(f"   cd {root}")
    print(f"   1. cp .env.example .env  # add your token")
    print(f"   2. pip install -r requirements.txt")
    print(f"   3. python bot.py")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python scaffold_bot.py <project_name> <parent_dir>")
        sys.exit(1)
    scaffold(sys.argv[1], sys.argv[2])
