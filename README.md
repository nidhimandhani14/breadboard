![Python](https://img.shields.io/badge/Python-3.11%2B-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.100%2B-005571?logo=fastapi)
![SQLite](https://img.shields.io/badge/SQLite-Database-003B57?logo=sqlite)

# 🍞 Breadboard
> *Watch your bread rise. 💸*

Hey! Welcome to **Breadboard**. I built this because I wanted a clean, fast, and actually aesthetic finance tracker that doesn't look like it was designed in 2004. It's tailored for students and anyone trying to keep tabs on their daily spending without getting bogged down by clunky spreadsheets.

It comes packed with a slick neon-dark UI, monthly history filters, CSV exporting, and a built-in anomaly detection system that quietly calls you out when your spending spikes.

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
| ![Category Preview](screenshots/category.png) | ![Spending Category Preview](screenshots/spending%2520category.png) |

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

---

## ✨ What's under the hood?
*   **Bento Dashboard:** Real-time summary cards and interactive doughnut/bar charts.
*   **Anomaly Detection:** Flags weird or unusually large transactions.
*   **CSV Exports:** Download your logs with a single click.
*   **Theme Switcher:** Fully responsive dark/light mode states.

---

## 🛠️ Tech Stack
*   **Frontend:** HTML5, CSS3 (Glassmorphism design system), Vanilla JS, Chart.js
*   **Backend:** Python, FastAPI, SQLite, Uvicorn, Passlib, PyJWT

---

## 🚀 Running it locally

Want to test it out on your machine? Here is how to spin it up:

### 1. Clone the repo
```bash
git clone [https://github.com/nidhimandhani14_/breadboard.git](https://github.com/nidhimandhani14_/breadboard.git)
cd breadboard