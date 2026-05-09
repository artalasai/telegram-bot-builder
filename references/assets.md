# Image Assets Management

For bots with card/deck/image libraries — handling file resolution, deck mapping, and fallback.

## Architecture Overview

```
assets/
├── rider-waite/    # RWS1909_-_00_Fool.jpeg (78+ files)
├── thoth/          # Thot-T-00.jpg (85 files)
├── marseille/      # arcanes_majeurs_00.png (78+ files)
├── golden-dawn/    # GDaw-T-00.jpg (88 files)
└── ...
```

## File Resolution (formatters.py)

### Three-Layer System

1. **DECK_DIR_MAP** — maps deck codes to directory names
2. **FILENAME_GENERATORS** — maps deck codes to functions that produce filenames
3. **DECK_FORMATS** — config dict for standard tarot decks with common patterns

### Standard Deck Pattern

```python
_DECK_FORMATS = {
    "golden_dawn": {"prefix": "GDaw", "ext": ".jpg", "majors": "T-{:02d}", "minors": "{s}{n}", "courts": "{s}{c}"},
    "thoth":       {"prefix": "Thot", "ext": ".jpg", "majors": "T-{:02d}", "minors": "{s}{n}", "courts": "{s}{c}"},
}
```

Build generator from config:
```python
def _build_standard_fn(config):
    def fn(card):
        if card["arcana"] == "major": ...
        elif card["rank"] in ["page","knight","queen","king"]: ...
        else: ...
    return fn
```

### Special Case Decks

Some decks need custom generators:
- **RWS**: `RWS1909_-_{suit}_{rank}.jpeg` (English suit names, flat directory)
- **Marseille**: `arcanes_majeurs_00.png` (French names, `.png`)
- **Lenormand**: 36 cards mapped cyclically from 78 tarot IDs
- **Grand Lenormand**: 54 cards mapped cyclically

```python
_FILENAME_GENERATORS["rider_waite"] = _get_rws_filename
_FILENAME_GENERATORS["lenormand"] = _get_lenormand_filename
```

### Path Resolution

```python
def get_card_image_path(card_id: str, deck: str = "rider_waite") -> Optional[str]:
    dir_name = _DECK_DIR_MAP.get(deck)
    if dir_name is None:
        return None  # CRITICAL: never fall back to another deck!
    fn_gen = _FILENAME_GENERATORS.get(deck)
    if fn_gen is None:
        return None
    card = get_card_by_id(card_id)
    if card is None:
        return None
    filename = fn_gen(card)
    if filename is None:
        return None
    path = os.path.join(ASSETS_DIR, dir_name, filename)
    if os.path.exists(path):
        return path
    logger.warning(f"Image not found: {path}")
    return None
```

## Loading Images in Handlers

```python
from utils.formatters import get_card_image_path

deck = getattr(user, "preferred_deck", "rider_waite") or "rider_waite"
img_path = get_card_image_path(card_id, deck=deck)
if img_path:
    try:
        await message.answer_photo(FSInputFile(img_path), caption=text, reply_markup=kb)
    except Exception:
        await message.answer(text, reply_markup=kb)     # Fallback to text-only
else:
    await message.answer(text, reply_markup=kb)         # Always have text fallback
```

## Key Rules

1. **Never silently fall back** to another deck's images — returns `None`, caller shows text-only
2. Use `FSInputFile(path)`, not file IDs (file IDs expire per-session)
3. Always wrap `answer_photo` in try/except — file might be corrupt or deleted
4. Always provide text fallback when image fails
5. For card study display, add deck name to text: `f"\n\n🃏 Колода: {deck_name}"`
