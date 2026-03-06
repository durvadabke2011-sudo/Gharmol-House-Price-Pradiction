# GharMol – Indian House Price Predictor

Full-stack ML web app. Flask + MySQL + scikit-learn + Chart.js

---

## Project Structure

```
house_price_prediction/
├── app.py                 Flask app + MySQL database
├── schema.sql             MySQL schema + 37 sample properties
├── requirements.txt       Python packages
├── README.md
├── model/
│   └── best_model.pkl     Trained ML model
├── static/
│   ├── css/style.css
│   ├── js/main.js
│   └── charts/
└── templates/
    ├── base.html          Navbar with user login/logout
    ├── login.html
    ├── register.html
    ├── index.html
    ├── predict.html       Price prediction (dropdown + manual location)
    ├── result.html
    ├── dashboard.html     18 live charts
    ├── history.html
    ├── admin.html         Add properties + train model + manage users
    ├── emi.html
    └── upload.html
```

---

## Setup

### Step 1 — Install MySQL
Download from https://dev.mysql.com/downloads/installer/
During install, set your root password (remember it).

### Step 2 — Create the database

Option A — Command line:
```
mysql -u root -p < schema.sql
```

Option B — MySQL Workbench:
Open MySQL Workbench → connect → open schema.sql → click Execute (⚡)

### Step 3 — Configure app.py

Open app.py and find DB_CONFIG (near the top):
```python
DB_CONFIG = {
    'host':     'localhost',
    'port':     3306,
    'user':     'root',       # your MySQL username
    'password': 'yourpass',   # your MySQL password
    'database': 'gharmol',
    ...
}
```
Change user and password to match your MySQL installation.

### Step 4 — Install Python packages

```powershell
cd house_price_prediction
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

### Step 5 — Run the app

```powershell
python app.py
```

Open: http://localhost:5000

---

## First Time Use

1. Go to http://localhost:5000/register — first account = Admin automatically
2. Go to http://localhost:5000/admin
3. Click "Train Model Now" (37 sample properties already in DB)
4. Go to http://localhost:5000/predict

---

## Pages

| URL        | Description                         |
|------------|-------------------------------------|
| /          | Home + stats                        |
| /predict   | Predict price (list + custom area)  |
| /dashboard | 18 live charts from your searches   |
| /history   | Your prediction history             |
| /admin     | Add properties + train model        |
| /emi       | EMI calculator                      |

---

## MySQL Tables

| Table       | Purpose                                |
|-------------|----------------------------------------|
| users       | Login accounts (hashed passwords)      |
| properties  | Real property data — trains ML model   |
| predictions | Every prediction — powers dashboard    |

---

## Tech Stack

- Backend: Python, Flask
- Database: MySQL (via PyMySQL)
- ML: scikit-learn (Linear Regression, Random Forest, Gradient Boosting)
- Charts: Chart.js (dashboard), Matplotlib (training charts)
- Frontend: Bootstrap 5, custom CSS
