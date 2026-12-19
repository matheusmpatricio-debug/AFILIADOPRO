---
name: telegram-publishing-fix
description: Fixed Telegram publishing failure due to per-user credential lookup
metadata:
  type: project
---

# Telegram Publishing Fix

## Root Cause
The Telegram publishing was failing because the system was incorrectly falling back to `user_id=1` (admin) credentials when the authenticated user (e.g., user_id=2) had no credentials configured.

## Security Issue
The `settings` table schema had `key TEXT PRIMARY KEY`, which meant when any user saved credentials, they would overwrite other users' credentials for the same key. This violated the per-user credential isolation requirement.

## Changes Made

### 1. Schema Fix (database/schema.sql)
- Changed from `key TEXT PRIMARY KEY` to `id INTEGER PRIMARY KEY AUTOINCREMENT`
- Added `CREATE UNIQUE INDEX IF NOT EXISTS idx_settings_unique ON settings(key, user_id)`
- Each user now has their own isolated credential entries

### 2. telegram_publisher.py Changes
- Updated `_token()` function to accept `user_id` parameter
- `_token()` now passes `user_id` to `_get_setting()` for per-user credential lookup
- Updated `publish()` to pass `user_id` to `_token()`

### 3. routes/settings.py Changes
- `get_setting()` already properly filters by `user_id`
- `save_setting()` correctly saves with user_id (no changes needed)

### 4. instagram_publisher.py (already correct)
- `_get_settings_from_db()` already uses `current_user.id` directly

## Verification Needed
1. User_id=2 (matheus) can only access their own configured credentials
2. User_id=1 (admin) cannot access user_id=2's Telegram credentials
3. Publishing works correctly when user has their own credentials configured