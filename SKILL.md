---
name: telegram-bot-builder
description: >-
  Build production-ready Telegram bots with aiogram 3.x using proven patterns.
  Covers: project scaffolding, async SQLAlchemy + aiosqlite, Telegram Stars payments,
  premium subscriptions with middleware, knowledge bases, quiz systems, image management,
  AI integration, and deployment.
  Use when user asks to: create a new Telegram bot, add payments or premium,
  build a learning/quiz module, or structure a bot with database and handlers.
---

# Telegram Bot Builder

One-stop guide for building Telegram bots using aiogram 3.x, aioworker SQLAlchemy, and Python. Based on real production bots: Tarot Master (complex, 14+ modules, payments, AI) and Hydrobot (simpler CRUD bot).

## Architecture Decision

### Project Structure

```
bot-name/
├── bot.py              # Entry point: create bot, register routers, start polling
├── config.py           # Environment config via .env + dataclass
├── models.py           # SQLAlchemy ORM models (one class per table)
├── database.py         # Async DB functions (crud wrappers per model)
├── handlers/           # aiogram routers by domain
│   ├── __init__.py
│   ├── start.py        # /start, /help, main menu navigation
│   ├── cards.py        # Card-specific handlers
│   ├── spread.py       # Spread/session handlers
│   ├── learning.py     # Lessons, quizzes
│   ├── games.py        # Mini-games
│   ├── profile.py      # User profile, settings
│   ├── premium.py      # Subscriptions, payment
│   ├── admin.py        # Admin panel
│   └── masters.py      # Consultant booking, payments
├── knowledge/          # Read-only data (no DB)
│   ├── __init__.py     # DECKS dict, card definitions
│   ├── lessons.py      # Lesson content + questions
│   └── masters.py      # Tarot masters profiles
├── utils/              # Helpers
│   ├── keyboards.py    # All InlineKeyboardMarkup + ReplyKeyboardMarkup builders
│   ├── formatters.py   # Text formatters, image path resolvers
│   ├── md_sanitize.py  # Markdown safe-text helper
│   └── image_generator.py # Pillow-based image generation
├── middleware/          # aiogram Middleware
│   └── premium_middleware.py  # Gate free/premium features
├── assets/              # Static media by module
│   └── rider-waite/    # Images by category
├── scripts/            # Dev utilities (download, check, migrate)
├── ai/                 # AI prompt templates
│   └── prompts.py
├── data/               # SQLite DB (auto-created, gitignored)
│   └── bot.db
└── .env                # LOCAL ONLY — secrets
```

## Core Patterns

### 1. Entry Point (bot.py)

**Structure:**
- Import all routers
- Create Bot and Dispatcher
- Register routers via `dp.include_routers()`
- Register middleware
- Call `init_db()` before polling
- Handle DNS/proxy for restricted regions

Key patterns:
```
# DNS resolver override (for api.telegram.org blocking)
class TelegramDNSResolver:
    def __init__(self, ip: str): self._real = AsyncResolver(); self._ip = ip
    async def resolve(self, host, port, family):
        if host == "api.telegram.org": return [{"hostname": host, "host": self._ip, "port": port, "family": socket.AF_INET, "proto": 0}]
        return await self._real.resolve(host, port, family)

# Router registration pattern
dp.include_routers(start_router, spread_router, cards_router, ...)

# Graceful shutdown
try: await dp.start_polling(bot)
finally: await bot.session.close(); await engine.dispose()
```

See [PROJECT_SETUP.md](references/project-setup.md) for full bot.py template.

### 2. Config (config.py)

Use `@dataclass` with env loading via `python-dotenv`:
- `bot_token` — required
- `database_url` — defaults to `sqlite+aiosqlite:///data/bot.db`
- Admin IDs from comma-separated env var
- Free/premium daily limits (spreads, games)
- AI model settings (key, model name, temperature, token limits)
- Proxy and DNS settings for blocked regions
- Singleton: `config = Config()`

### 3. Models (models.py)

Use SQLAlchemy 2.0 async with `Mapped` annotations:
```
class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    telegram_id: Mapped[int] = mapped_column(Integer, unique=True, nullable=False, index=True)
    username: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    # ...
    # Relationships
    spreads: Mapped[List["SpreadHistory"]] = relationship("SpreadHistory", back_populates="user", lazy="selectin")
```

Key patterns:
- Always use `lazy="selectin"` for relationships to avoid N+1
- `user` relationship on every child model with `back_populates`
- Use `datetime.utcnow` as default for timestamps
- `Optional[str]` with `nullable=True` for nullable fields

### 4. Database Layer (database.py)

**Engine + Session management:**
```
_engine = None
_session_maker = None

async def init_db():
    global _engine, _session_maker
    _engine = create_async_engine(config.database_url, echo=False)
    async with _engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)  # auto-create tables
    _session_maker = async_sessionmaker(_engine, class_=AsyncSession, expire_on_commit=False)

@asynccontextmanager
async def get_session() -> AsyncIterator[AsyncSession]:
    async with _session_maker() as session:
        try:
            yield session
            await session.commit()
        except:
            await session.rollback()
            raise
        finally:
            await session.close()
```

**Per-model CRUD pattern:**
- `get_user(telegram_id)` — get or create
- `update_user(user_id, **kwargs)` — partial update
- One function per DB operation, async with `get_session()`
- Use `select(Model).where(Model.xxx == val)` for queries
- Use `session.execute(select(...))` then `result.scalar_one_or_none()`

### 5. Handlers (handlers/*.py)

Each handler file is an aiogram Router:
```
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery

cards_router = Router()

@cards_router.callback_query(F.data.startswith("prefix:"))
async def handler_name(callback: CallbackQuery):
    parts = callback.data.split(":")
    # ... logic ...
    await _safe_edit(callback.message, text, reply_markup=kb)
    await callback.answer()
```

**Callback data encoding:** Use `:`-separated format: `"action:entity_id:extra_param"`

**_safe_edit pattern** — fallback when message can't be edited:
```
async def _safe_edit(message, text, reply_markup=None):
    try:
        await message.edit_text(text, reply_markup=reply_markup)
    except Exception:
        await message.answer(text, reply_markup=reply_markup)
```

### 6. Keyboards (utils/keyboards.py)

**Structure:**
- One function per keyboard, returns `InlineKeyboardMarkup` or `ReplyKeyboardMarkup`
- Inline callbacks match handler prefixes exactly
- Reply keyboard matches main_menu_nav text exactly
- `back_kb(destination)` — reusable back button
- Menu buttons mirrored between Reply + Inline keyboards
- Use `from knowledge import DECKS` to dynamically build deck selection buttons

### 7. Payments & Premium (handlers/premium.py)

**Telegram Stars (XTR) flow:**
1. User clicks "Subscribe" → invoice with `LabeledPrice`
2. Pre-checkout query: verify user, always `answer(ok=True)`
3. On `message.successful_payment`: activate subscription, update DB
4. PremiumMiddleware checks subscription status on each request

**Subscription model columns:**
```
subscription_status: str = "free"  # free | premium
subscription_until: Optional[datetime]
```

**Premium middleware pattern:**
```
class PremiumMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        user = await get_user(telegram_id=event.from_user.id)
        await check_premium_status(user)  # auto-expire if past due
        state = await _check_feature_access(feature, user)
        if not state["allowed"]:
            await event.answer(f"❌ Premium only: {state['reason']}")
            return
        return await handler(event, data)
```

See [PAYMENTS.md](references/payments.md) for full payment flow.

### 8. Markdown Safety

**ALWAYS sanitize user-generated text before sending:** `from utils.md_sanitize import sanitize_md`

Wrap any message that contains special characters (`_`, `*`, `[`, `]`, `(`, `)`, `~`, `` ` ``, `>`, `#`, `+`, `-`, `=`, `|`, `{`, `}`, `.`, `!`):
```
await message.answer(sanitize_md(text_raw))
```

Without this, Telegram will crash with `TelegramBadRequest: can't parse entities`.

### 9. AI Integration

For bot features that need AI analysis (spreads, card meanings, lessons):
- Use async OpenAI-compatible API via `httpx` or `openai` library
- Store prompts in `ai/prompts.py` as separate module
- Free users get fewer tokens, premium users get more
- Markdown safety applies to AI output too
- Use streaming responses for long AI text to avoid timeout

### 10. Static Assets

For bots with image/media assets:
- Store in `assets/<deck-or-category>/` folder
- Create a `formatters.py` function to resolve paths: `get_card_image_path(card_id, deck)`
- Use a `_FILENAME_GENERATORS` dict mapping deck → function that returns filename
- Use `_DECK_DIR_MAP` to map deck codes to directory names
- ALWAYS return `None` for unknown decks (don't silently fall back)

### 11. Learning & Quizzes

See [LEARNING.md](references/learning.md) for full implementation.

### 12. Consultant Booking

See [BOOKING.md](references/booking.md) for the full consultation flow.

## Common Pitfalls

- **Markdown crashes**: Always use `sanitize_md()` on any text with special chars
- **Silent image fallback**: Never default to a different deck's image — return `None` and show text-only
- **Callback collisions**: Ensure callback prefixes don't overlap between routers
- **Middleware blocking new users**: Always create user before checking premium
- **Table not found**: Stop/reset the bot; `create_all` auto-creates new tables from model definitions
- **aiosqlite sync**: All DB operations must be async (`await session.execute(...)`)
- **DNS blocks**: In RF/CIS, hardcode `api.telegram.org` IP in config
- **Large media**: Send photos with `FSInputFile(path)`, not file IDs (which expire)

## References

- [PROJECT_SETUP.md](references/project-setup.md) — Full bot.py template, DNS, proxy
- [PAYMENTS.md](references/payments.md) — Telegram Stars, Premium, middleware
- [LEARNING.md](references/learning.md) — Lessons, quizzes, progress tracking
- [BOOKING.md](references/booking.md) — Consultant booking with payment
- [ASSETS.md](references/assets.md) — Card/deck image management
- [HYDROBOT_PATTERNS.md](references/hydrobot-patterns.md) — Simpler CRUD bot patterns
