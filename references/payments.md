# Payments & Premium (Telegram Stars)

## Telegram Stars Flow

Telegram Stars (XTR) is Telegram's internal currency. No external payment provider needed.

### 1. Send Invoice

```python
from aiogram.types import LabeledPrice, InlineKeyboardMarkup, InlineKeyboardButton

await message.answer_invoice(
    title="Премиум подписка",
    description="Доступ к премиум-функциям на 30 дней",
    provider_token="",                          # MUST be empty string for Stars
    currency="XTR",                             # Stars currency code
    prices=[LabeledPrice(label="Подписка", amount=30)],  # 30 Stars
    payload=f"subscription:{user.id}",          # Unique payload — use to identify payment
    reply_markup=InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Оплатить 30 ⭐", pay=True)]
    ]),
)
```

### 2. Pre-checkout Query Handler

```python
@router.pre_checkout_query(lambda q: q.invoice_payload.startswith("subscription:"))
async def pre_checkout(pre_checkout_query: PreCheckoutQuery):
    # Optional: verify user exists, check for fraud
    await pre_checkout_query.answer(ok=True)  # Always ok=True to allow payment
```

### 3. Successful Payment Handler

```python
@router.message(F.successful_payment, F.successful_payment.invoice_payload.startswith("subscription:"))
async def payment_success(message: Message):
    payload = message.successful_payment.invoice_payload
    chat_id = int(payload.split(":")[1])
    charge_id = message.successful_payment.telegram_payment_charge_id

    user = await get_user(telegram_id=message.from_user.id)
    await update_user(user.id, subscription_status="premium",
                      subscription_until=datetime.utcnow() + timedelta(days=30))

    await message.answer("✅ *Премиум активирован!* Спасибо за поддержку! 🙌")
```

## Premium Middleware

```python
from aiogram import BaseMiddleware
from database import get_user, update_user
from datetime import datetime

class PremiumMiddleware(BaseMiddleware):
    """Check premium access before handlers run."""

    FREE_FEATURES = {"spread:three_cards", "menu:daily", "menu:learning", "menu:games"}

    async def __call__(self, handler, event, data):
        user = await get_user(telegram_id=event.from_user.id)

        # Auto-expire if past due
        if user.subscription_status == "premium" and user.subscription_until:
            if user.subscription_until.replace(tzinfo=None) < datetime.utcnow():
                await update_user(user.id, subscription_status="free", subscription_until=None)
                user.subscription_status = "free"

        # Determine feature from event
        feature = self._get_feature(event)
        if feature and not self._is_allowed(feature, user):
            await self._block(event)
            return

        data["user"] = user  # Pass user to handler
        return await handler(event, data)

    def _get_feature(self, event):
        if hasattr(event, "data") and event.data:
            return event.data.split(":")[0] + ":" + event.data.split(":")[1] if len(event.data.split(":")) > 1 else event.data
        return None

    def _is_allowed(self, feature, user):
        if user.subscription_status == "premium": return True
        return feature in self.FREE_FEATURES

    async def _block(self, event):
        text = "❌ *Это премиум-функция.*\nОформи подписку через /subscribe"
        if hasattr(event, "message"):
            await event.message.answer(text)
        else:
            await event.answer(text)
```

## Pricing Tiers Pattern

Store daily limits in config:
```python
# config.py
free_daily_spreads: int = 3
free_daily_games: int = 2
premium_daily_spreads: int = 999
premium_daily_games: int = 999
```

Check in handler:
```python
def _get_daily_limit(user, resource="spreads"):
    if user.subscription_status == "premium":
        return config.premium_daily_spreads if resource == "spreads" else config.premium_daily_games
    return config.free_daily_spreads if resource == "spreads" else config.free_daily_games

async def _check_daily_limit(user, resource="spreads"):
    limit = _get_daily_limit(user, resource)
    today_count = await get_daily_count(user.id, resource)
    return today_count < limit
```

## Consultant Booking Payment

Same Stars flow but with dedicated payload prefix:
```
payload = f"consultation:{booking.id}"
```

After payment, user receives master's contact link directly. See [BOOKING.md](booking.md).
