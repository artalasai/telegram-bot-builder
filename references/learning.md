# Learning & Quizzes Module

The learning module consists of: levels → lessons → content + questions. All data is static (read-only), stored in `knowledge/` as Python dicts. Progress is tracked in DB `lesson_progress` table.

## Data Structure (knowledge/lessons.py)

```python
LESSONS = {
    # Level 1 — Basics
    "l1-01": {
        "level": 1, "order": 1,
        "title": "Что такое Таро",
        "content": "Lesson text here...\n\n## Direction 1\n• Info 1\n• Info 2",
        "questions": [
            {
                "question": "How many cards in a tarot deck?",
                "options": ["72", "78", "80", "56"],
                "correct": 1,  # index of correct option
            },
        ],
    },
}
```

**Naming:** `l{level}-{order:02d}` (e.g., `l1-01`, `l2-03`). Each lesson has 4-8 questions.

## Handler Pattern (handlers/learning.py)

### Session Storage

```python
_quiz_sessions: dict = {}  # In-memory dict

# Lesson test session: {"correct": 0, "total": len(questions)}
# Level test session:  {"correct": 0, "total": N, "questions": [...]}
# Session keys:
#   lvl:{user_id}:{level_id}     — level reduced test (30 questions)
#   full:{user_id}:{level_id}    — level full test (all questions)
#   {user_id}:{lesson_id}        — lesson test
```

### Level Test Init

```python
async def callback_level_test(callback: CallbackQuery):
    level_id = callback.data.split(":")[1]
    all_qs = _get_level_questions(level_id)
    questions = random.sample(all_qs, min(30, len(all_qs)))
    session_key = f"lvl:{callback.from_user.id}:{level_id}"
    _quiz_sessions[session_key] = {
        "correct": 0, "total": len(questions), "questions": questions
    }
    await _show_question(callback.message, session_key, 0, questions)
```

### Answer Handling

```python
@learning_router.callback_query(F.data.startswith("test_answer:"))
async def callback_test_answer(callback: CallbackQuery):
    parts = callback.data.split(":")
    session_key = parts[1]; chosen = int(parts[2]); q_index = int(parts[3])
    session = _quiz_sessions.get(session_key)
    if not session: return await callback.answer("Session expired")

    questions = session["questions"]
    if questions[q_index]["correct"] == chosen:
        session["correct"] += 1

    next_idx = q_index + 1
    if next_idx >= session["total"]:
        score = session["correct"]; total = session["total"]
        del _quiz_sessions[session_key]
        # Show results...
    else:
        await _show_question(callback.message, session_key, next_idx, questions)
```

### Question Display

```python
async def _show_question(message, session_key, q_index, questions):
    q = questions[q_index]
    total = len(questions)
    text = f"*Вопрос {q_index + 1} / {total}*\n\n{q['question']}"
    buttons = []
    for i, opt in enumerate(q["options"]):
        buttons.append([InlineKeyboardButton(text=opt, callback_data=f"test_answer:{session_key}:{i}:{q_index}")])
    await _safe_edit(message, text, reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))

async def _render_test_question(q, q_index, total_qs, session_key):
    text = f"*Вопрос {q_index + 1} / {total_qs}*\n\n{q['question']}"
    buttons = [[InlineKeyboardButton(text=opt, callback_data=f"test_answer:{session_key}:{i}:{q_index}")]
               for i, opt in enumerate(q["options"])]
    return text, InlineKeyboardMarkup(inline_keyboard=buttons)
```

## Keyboards

```python
def lessons_list_kb(level_id: str, lessons: list) -> InlineKeyboardMarkup:
    buttons = []
    for lesson in lessons:
        status = "✅" if lesson["completed"] else "📖"
        buttons.append([InlineKeyboardButton(text=f'{status} {lesson["order"]}. {lesson["title"]}',
                        callback_data=f"lesson_view:{lesson['lesson_id']}")])
    buttons.append([InlineKeyboardButton(text="🧪 Тест уровня (30 вопросов)", callback_data=f"level_test:{level_id}")])
    buttons.append([InlineKeyboardButton(text="🔬 Полный тест (все вопросы)", callback_data=f"level_full_test:{level_id}")])
    buttons.append([InlineKeyboardButton(text="◀️ К уровням", callback_data="learning_menu")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)
```

## Key Rules

1. Session key format: `{type}:{user_id}:{entity_id}`
2. Store full question list in session — don't recalculate on each answer
3. Pass `total_qs` to `_render_test_question` — don't calculate inside renderer
4. Never increment `session["total"]` — bug: `total` set once at creation
5. `del _quiz_sessions[session_key]` after test completes
6. Lesson test: `{"correct": 0, "total": len(questions)}` — NOT `{"total": 0}`!
7. Level test stores `questions` list for question navigation
8. Sample 30 random questions for level tests; full test shows all
