#!/usr/bin/env python3
"""Fix the double-escaped docstrings in dispatcher.py."""

path = r"D:/HERMES/PROJETOS/afiliadopro/core/dispatcher.py"

with open(path, 'r', encoding='utf-8') as f:
    content = f.read()

# The file has double-escaped docstrings: \\\"\\\"\\\" instead of \"\"\"
# Replace all occurrences of the double-escaped pattern

# The pattern in the file is: backslashbackslashquote (3 times)
# In Python string, to match a literal backslash, we use \\
# So \\" in the file = \\\" in the Python string = \\" in the search string

# Let me read the file as bytes to be precise
with open(path, 'rb') as f:
    content_bytes = f.read()

# Find the problematic pattern
# The file has: b'\\\\\\"' which is 3 backslashes + quote (4 chars)
# Wait, let me check differently

# Search for the docstring text
idx = content_bytes.find(b'Retorna quantos posts ja foram publicados')
print("Found 'Retorna quantos' at index:", idx)

# Show bytes around it
start = idx - 30
end = idx + 60
print("Bytes around docstring 1:")
print(repr(content_bytes[start:end]))
print()

# Find the second docstring
idx2 = content_bytes.find(b'Verifica se o canal ainda pode publicar')
print("Found 'Verifica se o canal' at index:", idx2)
start2 = idx2 - 30
end2 = idx2 + 80
print("Bytes around docstring 2:")
print(repr(content_bytes[start2:end2]))
