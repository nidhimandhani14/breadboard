![Python](https://img.shields.io/badge/Python-3.11%2B-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.100%2B-005571?logo=fastapi)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Database-4169E1?logo=postgresql&logoColor=white)

# 🍞 Breadboard
> *Watch your bread rise. 💸*

Hey! Welcome to **Breadboard**. I built this because I wanted a clean, fast, and actually aesthetic finance tracker that doesn't look like it was designed in 2004. It's tailored for students and anyone trying to keep tabs on their daily spending without getting bogged down by clunky spreadsheets.

It comes packed with a slick neon-dark UI, monthly history filters, CSV exporting, and a built-in anomaly detection system that quietly calls you out when your spending spikes.

---

## 🚀 Run It Locally

You need Python 3.13.

```bash
cd backend
python -m venv venv
venv\Scripts\activate          # Mac/Linux: source venv/bin/activate
pip install -r requirements-dev.txt
copy .env.example .env         # Mac/Linux: cp .env.example .env
```

Fill in `.env`: a secret key and two addresses for a PostgreSQL database (the file explains each one). Then create the tables and start the app:

```bash
alembic upgrade head
uvicorn main:app --reload
```

Open http://127.0.0.1:8000. The API docs are at http://127.0.0.1:8000/docs.

**Signing up** needs an invite code, which works once:

```bash
python invite.py
```

Use that code for your own account, and put the same email in `.env` as `OWNER_EMAIL`. After a restart, your dashboard shows an **Invite a Friend** button that makes codes for others.

**AI chat (optional, off by default).** Put `AI_ENABLED=true` and a Gemini key as `AI_API_KEY` in `.env`, then create the demo account:

```bash
python demo.py
```

It prints an email and a new password. With a free key, the chat works only on your own computer and only for this account, which holds fake expenses. Google may read what is sent with a free key, so never type anything real. The chat only suggests changes: nothing is saved until you tap **Confirm**.

**Backups** go to `BreadboardBackups` in your home folder. Keep them private:

```bash
python backup.py
python backup.py restore FILE  # only into an empty database
```

**Tests**, from the project folder:

```bash
python -m pytest
node --test tests/utils.test.js
```

These use a temporary SQLite file. GitHub also runs them on PostgreSQL. To do that yourself, set `TEST_DATABASE_URL` to a PostgreSQL address without a pooler.

---

## 📸 Sneak Peek

### 🔐 Authentication
Keeps your data locked down with secure JWT tokens and bcrypt password hashing.
| **Login** | **Sign Up** |
| :---: | :---: |
| ![Login Preview](screenshots/login.png) | ![Signup Preview](screenshots/signup.png) |

### 📊 Dashboard & Analytics
Your main hub. Check your monthly totals at a glance, filter by past months, and watch your charts update in real-time via Chart.js.
| **Header & Summary Metrics** | **Charts & Analytics** |
| :---: | :---: |
| ![Header Preview](screenshots/header.png) | ![Graph Preview](screenshots/graph.png) |

### 💸 Tracking Expenses
Adding and categorizing purchases takes literally two seconds. 
| **Add Expense Form** | **Category Selection** |
| :---: | :---: |
| ![Category Preview](screenshots/category.png) | ![Spending Category Preview](screenshots/spending%20category.png) |

### 📂 History & Data Export
Need to pull your data into Excel or Google Sheets? Just hit the export button and grab your CSV file instantly.
| **Transaction History Table** |
| :---: |
| ![History Preview](screenshots/history.png) |

### ☀️ Light Mode Vibe
Prefer a clean, bright look? Hit the theme toggle in the navbar to switch over to light mode anytime.
| **Light Mode Interface** |
| :---: |
| ![Lightmode Preview](screenshots/lightmode.png) |
