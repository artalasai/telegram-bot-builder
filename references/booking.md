# Consultant Booking (Payment-based)

Module for booking paid consultations with experts/masters. Full cycle: browse experts → select service → pay Stars → get contact.

## Data Structure (knowledge/masters.py)

```python
MASTERS = [
    {
        "id": "olga",
        "name": "Ольга",
        "photo": None,                              # Path to photo or None
        "bio": "Practitioner with 8 years exp...",
        "rating": 4.9,                              # 0-5
        "services": [
            {"name": "Express (1 question)", "price_stars": 150, "duration": "15 min"},
            {"name": "Full reading (3 questions)", "price_stars": 350, "duration": "40 min"},
            {"name": "Yearly forecast", "price_stars": 700, "duration": "60 min"},
        ],
        "contact": "username",                      # Telegram username (no @)
        "is_active": True,
    },
]
```

## Database Model

```python
class ConsultationBooking(Base):
    __tablename__ = "consultation_bookings"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    master_id: Mapped[str] = mapped_column(String(64), nullable=False)
    service_name: Mapped[str] = mapped_column(String(128), nullable=False)
    price_stars: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    payload_id: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    master_contact: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    paid_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    user: Mapped["User"] = relationship("User", back_populates="consultations")
```

## DB Functions

```python
async def create_consultation_booking(user_id, master_id, service_name, price_stars, master_contact):
    """Create booking → returns ConsultationBooking with status='pending'."""

async def get_consultation_by_id(booking_id) -> Optional[ConsultationBooking]:
    """Get booking by PK."""

async def pay_consultation_booking(booking_id, payload_id) -> bool:
    """Mark booking as 'paid' — only if was 'pending'."""

async def complete_consultation(booking_id) -> bool:
    """Mark booking as 'completed' — only if was 'paid'."""
```

## Handler Flow

### Step 1: List Masters
```
masters_menu → master_view:{id} → master_booking:{master_id}:{service_idx} → master_pay:{master_id}:{service_idx}
```

### Step 2: Create Invoice (master_pay)

```python
booking = await create_consultation_booking(
    user_id=user.id, master_id=master_id, service_name=service["name"],
    price_stars=service["price_stars"], master_contact=master["contact"],
)

await callback.message.answer_invoice(
    title=f"Consultation: {master['name']}",
    description=service["name"],
    provider_token="",
    currency="XTR",
    prices=[LabeledPrice(label=service["name"], amount=service["price_stars"])],
    payload=f"consultation:{booking.id}",
    reply_markup=InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"Pay {service['price_stars']} ⭐", pay=True)]
    ]),
)
```

### Step 3: Pre-checkout + Payment Success

```python
@masters_router.pre_checkout_query(lambda q: q.invoice_payload.startswith("consultation:"))
async def pre_checkout(q): await q.answer(ok=True)

@masters_router.message(F.successful_payment, F.successful_payment.invoice_payload.startswith("consultation:"))
async def payment_success(message: Message):
    payload = message.successful_payment.invoice_payload
    booking_id = int(payload.split(":")[1])
    charge_id = message.successful_payment.telegram_payment_charge_id

    await pay_consultation_booking(booking_id, charge_id)
    booking = await get_consultation_by_id(booking_id)

    await message.answer(
        f"✅ *Payment successful!*\n\n💬 Contact: @{booking.master_contact}",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=f"Write @{booking.master_contact}", url=f"https://t.me/{booking.master_contact}")],
        ]),
    )
```

## UI in Main Menu

Both reply and inline keyboards get a Masters button:
```python
# Reply
[KeyboardButton(text="👨‍🏫 Мастера")],

# Inline
[InlineKeyboardButton(text="👨‍🏫 Консультации", callback_data="masters_menu")],
```

## Key Rules

1. Booking must be created **before** invoice (booking.id goes into payload)
2. Status lifecycle: `pending → paid → completed`
3. Pre-checkout always `answer(ok=True)` for Stars
4. `provider_token=""` is required for Stars payments
5. Contact is stored at booking time (not looked up at payment success) to preserve historical data
