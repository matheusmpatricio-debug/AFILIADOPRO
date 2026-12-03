#!/usr/bin/env python3
"""Fix the remaining double-escaped docstring in dispatcher.py."""

path = r"D:/HERMES/PROJETOS/afiliadopro/core/dispatcher.py"

with open(path, 'rb') as f:
    data = f.read()

# Find and replace the second double-escaped docstring
old = b'\\\\"\\\\"\\\\"Verifica se o canal ainda pode publicar hoje, respeitando o limite.\\\\"\\\\"\\\\"'
new = b'\"\"\"Verifica se o canal ainda pode publicar hoje, respeitando o limite.\"\"\"'

print('Found pattern:', old in data)

if old in data:
    data = data.replace(old, new)

with open(path, 'wb') as f:
    f.write(data)

# Verify
with open(path, 'r', encoding='utf-8') as f:
    content = f.read()

idx = content.find('_tem_capacidade')
print('After fix:')
print(repr(content[idx:idx+150]))
