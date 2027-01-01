# Phase 2 plan: put Breadboard online

**Status:** steps A to F and H are built and tested. Step G (deploy) is waiting for approval.

**Goal:** Breadboard works in a phone's browser, with data stored safely online.

Phase 1 (security, bug fixes and tests) is finished. Phase 3 is the Android app and Phase 4 is the AI agent.

## GitHub rules

1. Do each phase on its own branch. Never commit directly to `main`.
2. Tested commits may be pushed to the current phase branch at the end of each work session without asking. Always ask the owner before any merge, force-push or push to `main`. Approval for one doesn't cover the next.
3. Never commit `.env`, passwords, connection strings, API keys, database files, `venv` or `__pycache__`.
4. Before every push, check the files and the new commits for anything in rule 3.
5. All tests must pass before a push. Every existing feature must keep working.
6. Never put secrets in chat, screenshots, logs, issues or commit messages. The owner types them into `.env` or Render.
7. Explain each change in simple language.
8. Stop at the end of each phase, show the test results and wait for approval.

## Decisions already made

| Topic | Decision |
|---|---|
| Database | PostgreSQL on Neon, in Singapore, starting empty |
| Hosting | Render free plan, in Singapore |
| Users | The owner first, then a few friends with invite codes. No open signup |
| AI for Phase 4 | Gemini API, on a free key for now. See [Phase 4 AI rules](#phase-4-ai-rules) |
| Adding expenses with AI (Phase 4) | One tap to confirm |

### Phase 4 AI rules

Nothing is built yet. These rules apply when Phase 4 starts:

1. The free Gemini key is for **fake or demo expenses only**, because Google may use or review free-tier data.
2. Switch to a paid key **before** any real expense is sent to the AI.
3. The AI provider and model are set through environment variables, so either can change without changing code.
4. The key stays on the backend only: in `backend/.env` and Render's settings, never in the frontend or git.
5. Each user has a daily limit on AI requests.

## Steps

### A. PostgreSQL
- Read `DATABASE_URL` from `.env`. The app uses Neon's pooled connection.
- Reconnect cleanly after Neon has been idle, because its free plan sleeps after 5 minutes.

### B. Migrations
- Use Alembic, which keeps numbered database changes in git.
- Replace `create_all()`, which can create tables but can't change existing ones.
- Migrations use Neon's direct connection, `DATABASE_URL_UNPOOLED`.

### C. Exact money and dates
- `amount` becomes `NUMERIC(12,2)`. Floats can't store some amounts exactly: `0.1 + 0.2` isn't `0.3`.
- `date` becomes a real `DATE` column.
- The month filter becomes a date range instead of a text match.
- The API still sends amounts as numbers, so the charts and totals keep working.
- The database itself also refuses duplicate emails that differ only in capital letters.

### D. Invite codes
- Signup needs a code that works once and expires.
- Only a hash of each code is stored.
- A command creates codes, including the owner's first one.
- Signup attempts are limited, so codes can't be guessed.

### E. Longer login
- The access token lasts 30 minutes.
- A refresh token lasts 60 days, is replaced on each use and is stored only as a hash.
- Logging out cancels the refresh token.
- In Phase 3 the Android app moves these tokens to the phone's secure storage.

### F. Prepare for Render
- Add a `/health` check.
- The frontend uses the address it was loaded from, instead of `127.0.0.1`.
- Hide the API docs online.
- Login limits use the visitor's real IP address, because Render sits between users and the app. Test that visitors can't fake it.
- Pin the Python version, and load the ML libraries only when needed so the app wakes faster.

### G. Deploy
- Deploy from `main`, after the owner approves the merge.
- Run migrations as part of the start command, because Render's separate pre-deploy step is for paid plans only.
- Check on the live site that faking `CF-Connecting-IP` or `X-Forwarded-For` doesn't get around the login limit.
- Test on a phone.

### H. Backup
- Add a command that exports the database to a private file outside the repo. Neon's free restore window is only 6 hours.

## Tests
- Quick tests run locally.
- GitHub Actions runs the same tests and the migrations on real PostgreSQL, because SQLite behaves differently.
- New tests cover exact amounts, date limits, invite codes (used, expired, wrong), token refresh and logout.

## Finished when
- [ ] Signing up with a valid code works on a phone, and fails without one.
- [ ] An expense added on the phone is still there after the server restarts.
- [ ] The user stays logged in after the access token expires.
- [ ] A cancelled refresh token no longer works.
- [ ] A backup file can be created and restored.
- [ ] All tests pass locally and on GitHub Actions.

## What the owner sets up

| Where | What |
|---|---|
| Neon | A project in Singapore with two branches: `production` and `dev` |
| Render | An account linked to GitHub, with access to this repo only |
| `backend/.env` on the laptop | `SECRET_KEY`, plus the **dev** `DATABASE_URL` and `DATABASE_URL_UNPOOLED` |
| Render's environment settings | A **different** `SECRET_KEY`, plus the **production** `DATABASE_URL` and `DATABASE_URL_UNPOOLED` |

## Known limits
- Render's free plan sleeps after 15 idle minutes and takes about a minute to wake.
- Neon's free plan stores 1 GB.
- Anomaly detection still flags about 10% of normal spending. Phase 5 fixes that.
