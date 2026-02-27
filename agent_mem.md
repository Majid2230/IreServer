# agent_mem.md — IRE Server Code Audit & Action Plan

## MUST DO (required tasks)

1. **Add authentication to all admin endpoints** (`/admin/*` and `/adminui/*`).
   - Read the token from the `IRE_ADMIN_TOKEN` environment variable.
   - Reject (HTTP 401) any request whose `X-Admin-Token` header or `?token=` query
     param does not match the configured secret.
   - If `IRE_ADMIN_TOKEN` is not set, return HTTP 503 (admin disabled).

2. **Enforce character-name length limit** in `bmnet_handler.py` (pid 80101 and 80109).
   - Truncate names that exceed 64 characters and strip leading/trailing whitespace.
   - Reject entirely-blank names (fall back to `"Hero"`).

3. **Cap the HTTP capture log size** in `ire_server.py`.
   - If `http_capture.log` exceeds `IRE_LOG_MAX_BYTES` (default 10 MB), rotate it
     before appending: rename the current file to `http_capture.log.1` and start
     a fresh file.

## SHOULD DO (recommended tasks)

4. **Move AES key to an environment variable** (`IRE_AES_KEY`).
   - Keep the hardcoded string as a fallback for local dev *only*.
   - Log a prominent warning at startup if the default key is in use.

5. **Do not trust client-reported item drops** in `bmnet_handler.py:_grant_items_drop`.
   - Validate that the quest was genuinely active and cleared before persisting drops.
   - In the absence of server-side drop tables, at minimum log a warning rather than
     silently granting arbitrary items.

6. **Add a size guard to `PlayerDB._save()`**.
   - Warn (don't abort) if the serialized JSON blob exceeds a configurable threshold
     (e.g. 50 MB), so operators notice runaway inventory growth.

## NOTES (context / constraints / definitions)

- **AES mode**: ECB with PKCS7 padding, 32-byte key derived from `"sksmsqnwkrkehlsek"`.
  ECB leaks block patterns; CBC/GCM would be stronger, but changing the wire format
  would break existing clients.
- **DB format**: single JSON file (`ire_players.json`); `_AtomicFile.write` provides
  crash-safe writes via rename.
- **Admin UI** (`/adminui`): Flask Blueprint registered by `attach_admin_ui(app)`.
  Routes include a dashboard and per-player mutation forms.
- **Game wire protocol**: outer AES+base64 envelope (`pid`, `packet`); inner JSON
  payload routed by `pid_in` in `bmnet_handle`.
- **Thread safety**: `PlayerDB` uses a single `threading.RLock`; all mutations are
  wrapped with `with self.lock`.
- **Dependency**: `pycryptodome`, `flask`, `waitress` (optional production WSGI).
- **No existing test suite** — integration tests would need to be added fresh.

---

## Code Review Findings

| Sev | File:Lines | Issue | Impact | Fix |
|-----|-----------|-------|--------|-----|
| P0 | `ire_server.py:263-476` / `admin_handler.py:762-1263` | **No admin authentication** — all `/admin/*` and `/adminui/*` routes are unauthenticated | Any network-reachable party can read/modify all player data | Add `X-Admin-Token` check (MUST DO #1) |
| P0 | `crypto_utils.py:11-12` | **AES key hardcoded in source** — `"sksmsqnwkrkehlsek".ljust(32,"@")` committed to repo | Key is permanently exposed via git history; forged/decrypted packets | Move to env var with loud startup warning (SHOULD DO #4) |
| P0 | `bmnet_handler.py:64-79` (`_grant_items_drop`) / `bmnet_handler.py:82-101` (`_apply_extra_reward_deltas`) | **Client-controlled economy** — client dictates which items it receives and how much gold/exp to add | Full item/currency duplication | Server-side validation (SHOULD DO #5) |
| P1 | `ire_server.py:29-35` (`_log_line`) | **Unbounded log file** — `http_capture.log` grows forever; no rotation | Disk exhaustion → server crash | Cap + rotate on open (MUST DO #3) |
| P1 | `bmnet_handler.py:182,324` | **Unsanitized character name stored** — no length cap, arbitrary Unicode | DB bloat; potential downstream rendering issues | Truncate to 64 chars (MUST DO #2) |
| P2 | `player_db.py:454-473` | **TOCTOU in `_maybe_reload`** — file mtime checked outside lock; another writer may swap data between check and load | Rare in-process data loss on concurrent reload | Check mtime inside `self.lock` |
| P2 | `ire_server.py:17-18` | **Log path from env var without path validation** — `IRE_HTTP_LOG` is used as-is | Path traversal to write to arbitrary locations | Validate path stays in `SCRIPT_DIR` |
| P3 | `bmnet_handler.py:1-14` | `List`, `Tuple`, `Optional` used in signatures but not imported from `typing` — relies on wildcard import side effects | `ImportError` if wildcard imports change | Explicit `from typing import List, Tuple, Optional` |
| P3 | `bmnet_handler.py:270` | Duplicate comment `# ----- inventory list (80203 -> 80204)` | Clutter | Delete one copy |

---

## Recommended Follow-ups

### Tests to add
- `test_admin_auth.py`: verify all admin routes return 401/503 without a valid token.
- `test_name_sanitization.py`: verify `set_name_and_weapon` truncates names > 64 chars.
- `test_log_rotation.py`: verify `_log_line` rotates when file exceeds the size limit.
- `test_crypto_roundtrip.py`: verify `aes_encode_urlsafe` / `aes_decode_urlsafe` are inverses.

### Refactors (smallest safe steps)
1. Extract the admin-auth check into a single `_check_admin_auth()` helper called
   from a `before_request` hook on the admin Blueprint.
2. Move all env-var defaults to a single `config.py` module so they are easy to audit.
3. Replace the log-open-on-every-request pattern with a `logging.handlers.RotatingFileHandler`.

### Risk areas to monitor
- **`_grant_items_drop` and `_apply_extra_reward_deltas`**: these are the cheapest
  cheat vectors; server-side drop tables would close them completely.
- **ECB AES**: block-pattern leakage is a known weakness; plan a protocol migration
  to CBC/GCM if the client can be updated.
- **Single-file JSON DB**: under concurrent load the global RLock serialises all
  writes; consider SQLite for better concurrency.
