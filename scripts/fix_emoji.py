"""Fix emoji in scaffold_bot.py for Windows terminal."""
path = r'C:\home\node\.openclaw\workspace\skills\telegram-bot-builder\scripts\scaffold_bot.py'

with open(path, 'r', encoding='utf-8') as f:
    c = f.read()

c = c.replace('print(f"\u2705 Bot scaffold created at {root}")', 'print(f"[OK] Bot scaffold created at {root}")')
c = c.replace('print(f"   cd {root}")', 'print(f"   cd {root}")')
c = c.replace('print(f"   cp .env.example .env  # add your token")', 'print(f"   1. cp .env.example .env  # add your token")')
c = c.replace('print(f"   pip install -r requirements.txt")', 'print(f"   2. pip install -r requirements.txt")')
c = c.replace('print(f"   python bot.py")', 'print(f"   3. python bot.py")')

with open(path, 'w', encoding='utf-8') as f:
    f.write(c)

print("Fixed!")
