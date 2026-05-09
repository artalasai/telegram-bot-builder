# Hydrobot: Simpler CRUD Bot Patterns

Hydrobot is a simpler bot for hydroponics data management. Key patterns that differ from Tarot Master.

## Architecture

- **No middleware** — no premium system
- **No payments** — 100% free
- **No AI** — no external API calls
- **Flat keyboard structure** — category → item → CRUD
- **Session-based state** — uses aiogram FSM (Finite State Machine) for multi-step forms
- **Inline keyboards** for navigation + list item selection

## Database Structures

### Subscription Model (different from premium — this is plant data)

```python
class Subscription(Base):
    """Растение пользователя (подписка на растение)."""
    __tablename__ = "subscriptions"
    id: int
    user_id: int
    name: str         # plant name
    plant_type: str   # type/category
    settings: str     # JSON with watering schedule, etc.
    created_at: datetime
```

### Action Logs
```python
class Action(Base):
    """Действие пользователя (полив, удобрение, замена воды)."""
    __tablename__ = "actions"
    id: int
    subscription_id: int
    action_type: str    # water, fertilize, etc.
    created_at: datetime
```

## FSM Pattern (Finite State Machine)

Use `aiogram.fsm` for multi-step forms instead of callbacks:

```python
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

class AddPlant(StatesGroup):
    name = State()
    type = State()
    confirm = State()

@start_router.message(Command("add_plant"))
async def cmd_add_plant(message: Message, state: FSMContext):
    await state.set_state(AddPlant.name)
    await message.answer("Введите название растения:")

@start_router.message(AddPlant.name)
async def process_name(message: Message, state: FSMContext):
    await state.update_data(name=message.text)
    await state.set_state(AddPlant.type)
    await message.answer("Выберите тип:", reply_markup=plant_types_kb())

@start_router.message(AddPlant.type)
async def process_type(message: Message, state: FSMContext):
    data = await state.get_data()
    # Save to DB
    await state.clear()
    await message.answer("✅ Растение добавлено!")
```

## Key Differences from Tarot Master

| Feature | Tarot Master | Hydrobot |
|---------|--------------|----------|
| Payments | Telegram Stars | None |
| Premium | Middleware | None |
| AI | DeepSeek API | None |
| Content | 10k+ card definitions | User-generated |
| State mgmt | Callback data | FSM states |
| Complexity | 14 routers, middleware | 3 routers, no middleware |
| Images | 14 decks, 1000+ images | None (static icons) |

## When to Use Which Architecture

**Use Tarot Master patterns when:**
- Building a content-heavy knowledge bot
- Need payments/premium
- Need AI integration
- Complex multi-step navigation with callbacks

**Use Hydrobot patterns when:**
- Building a personal tool/utility bot
- User-generated data (CRUD on user content)
- Multi-step forms (FSM)
- No payments needed
- Simple flat navigation
