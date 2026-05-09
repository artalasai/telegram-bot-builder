#!/usr/bin/env python3
"""
Generate a new handler module with boilerplate patterns.

Usage:
    python scripts/add_handler.py masters "Master handlers (listing, booking, payment)" handlers/masters.py
"""

import sys
import os

HANDLER_TEMPLATE = '''"""
{description}
"""

import logging
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import Command
from database import get_user
from utils.keyboards import back_kb

logger = logging.getLogger(__name__)
{router_name} = Router()


@F.data == "{menu_callback}"
async def callback_{name}_menu(callback: CallbackQuery):
    """Show the main menu for this section."""
    user = await get_user(callback.from_user.id)
    await callback.answer()

    text = f"*{section_title}*\\n\\nMain menu text..."
    buttons = [[InlineKeyboardButton(text="Back", callback_data="menu_main")]]

    await _safe_edit(callback.message, text, reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))


@F.data.startswith("{name}_view:")
async def callback_{name}_view(callback: CallbackQuery):
    """View an item."""
    item_id = callback.data.split(":", 1)[1]
    # TODO: lookup item by ID
    await callback.answer()


@F.data.startswith("{name}_action:")
async def callback_{name}_action(callback: CallbackQuery):
    """Handle an action on an item."""
    parts = callback.data.split(":")
    item_id = parts[1]
    action = parts[2] if len(parts) > 2 else ""
    await callback.answer()


@message(Command("{command_name}"))
async def cmd_{name}(message: Message):
    """Command alias."""
    await callback_{name}_menu(message)


async def _safe_edit(message, text, reply_markup=None):
    from handlers.start import _safe_edit as se
    return await se(message, text, reply_markup)
'''

def generate(name: str, description: str, output_path: str):
    router_name = f"{name}_router"
    menu_callback = f"{name}_menu"
    command_name = name
    section_title = name.capitalize()

    content = HANDLER_TEMPLATE.format(
        description=description,
        router_name=router_name,
        menu_callback=menu_callback,
        name=name,
        command_name=command_name,
        section_title=section_title,
    )

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(content.lstrip("\n"))

    print(f"✅ Handler created: {output_path}")
    print(f"   Router: {router_name}")
    print(f"   Commands: /{command_name}")
    print(f"   Add to bot.py:")
    print(f"       from handlers.{name} import {router_name}")
    print(f"       dp.include_routers(..., {router_name})")
    print(f"   Add to keyboards.py:")
    print(f"       InlineKeyboardButton(text=\"{section_title}\", callback_data=\"{menu_callback}\")")


if __name__ == "__main__":
    if len(sys.argv) < 4:
        print("Usage: python add_handler.py <name> <description> <output_path>")
        print("Example: python add_handler.py products 'Product catalog' handlers/products.py")
        sys.exit(1)
    generate(sys.argv[1], sys.argv[2], sys.argv[3])
