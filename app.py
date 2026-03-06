import os, json, pickle, functools
from datetime import datetime
import numpy as np
import pymysql
import pymysql.cursors
from werkzeug.security import generate_password_hash, check_password_hash
from flask import (Flask, render_template, request, jsonify,
                   redirect, url_for, flash, session)

app = Flask(__name__)
app.secret_key = 'gharmol_india_2024_secret_key'

BASE_DIR   = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, 'model', 'best_model.pkl')
os.makedirs(os.path.join(BASE_DIR, 'model'), exist_ok=True)

# ══════════════════════════════════════════════
# MySQL CONFIG — edit these to match your setup
# ══════════════════════════════════════════════
DB_CONFIG = {
    'host':     'localhost',
    'port':     3306,
    'user':     'root',        # your MySQL username
    'password': 'root',            # your MySQL password
    'database': 'gharmol',    # database name (auto-created)
    'charset':  'utf8mb4',
    'cursorclass': pymysql.cursors.DictCursor,
    'autocommit': False,
}

# ── INR helpers ───────────────────────────────
def format_inr(amount):
    try:
        amount = int(round(float(amount)))
    except Exception:
        return str(amount)
    s = str(abs(amount))
    if len(s) <= 3:
        return ('-' if amount < 0 else '') + s
    last3, rest = s[-3:], s[:-3]
    parts = []
    while len(rest) > 2:
        parts.append(rest[-2:])
        rest = rest[:-2]
    if rest:
        parts.append(rest)
    parts.reverse()
    return ('-' if amount < 0 else '') + ','.join(parts) + ',' + last3

def inr_label(amount):
    a = float(amount)
    if a >= 1_00_00_000:
        return f"Rs {format_inr(a)} ({a/1_00_00_000:.2f} Cr)"
    elif a >= 1_00_000:
        return f"Rs {format_inr(a)} ({a/1_00_000:.2f} L)"
    return f"Rs {format_inr(a)}"

app.jinja_env.globals.update(format_inr=format_inr, inr_label=inr_label)

# ══════════════════════════════════════════════
# DATABASE — MySQL via PyMySQL
# ══════════════════════════════════════════════

def get_db():
    """Open a new MySQL connection for each request."""
    conn = pymysql.connect(**DB_CONFIG)
    return conn

def init_db():
    """Create the database and all tables if they don't exist."""
    # Connect WITHOUT selecting a database first — so we can CREATE it
    cfg = dict(DB_CONFIG)
    cfg.pop('database', None)
    conn = pymysql.connect(**cfg)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "CREATE DATABASE IF NOT EXISTS `gharmol` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
        conn.commit()
    finally:
        conn.close()

    # Now connect to gharmol and create tables
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    id            INT          NOT NULL AUTO_INCREMENT PRIMARY KEY,
                    full_name     VARCHAR(120) NOT NULL,
                    email         VARCHAR(200) NOT NULL UNIQUE,
                    password_hash VARCHAR(256) NOT NULL,
                    role          VARCHAR(20)  NOT NULL DEFAULT 'user',
                    created_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            ''')
            cur.execute('''
                CREATE TABLE IF NOT EXISTS properties (
                    id            INT           NOT NULL AUTO_INCREMENT PRIMARY KEY,
                    area_sqft     FLOAT         NOT NULL,
                    bedrooms      INT           NOT NULL,
                    bathrooms     INT           NOT NULL,
                    location      VARCHAR(150)  NOT NULL,
                    city          VARCHAR(100)  NOT NULL,
                    parking       INT           NOT NULL DEFAULT 1,
                    furnishing    VARCHAR(50)   NOT NULL,
                    property_type VARCHAR(60)   NOT NULL,
                    floor_number  INT           NOT NULL DEFAULT 0,
                    age_years     INT           NOT NULL DEFAULT 0,
                    facing        VARCHAR(30)   NOT NULL DEFAULT 'East',
                    price_inr     FLOAT         NOT NULL,
                    added_by      INT,
                    added_at      DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    CONSTRAINT fk_prop_user
                        FOREIGN KEY (added_by) REFERENCES users(id)
                        ON DELETE SET NULL
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            ''')
            cur.execute('''
                CREATE TABLE IF NOT EXISTS predictions (
                    id              INT          NOT NULL AUTO_INCREMENT PRIMARY KEY,
                    user_id         INT,
                    area_sqft       FLOAT,
                    bedrooms        INT,
                    bathrooms       INT,
                    location        VARCHAR(150),
                    city            VARCHAR(100),
                    parking         INT,
                    furnishing      VARCHAR(50),
                    property_type   VARCHAR(60),
                    floor_number    INT          DEFAULT 0,
                    age_years       INT          DEFAULT 0,
                    facing          VARCHAR(30)  DEFAULT 'East',
                    society_name    VARCHAR(200),
                    predicted_price FLOAT,
                    created_at      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    CONSTRAINT fk_pred_user
                        FOREIGN KEY (user_id) REFERENCES users(id)
                        ON DELETE SET NULL
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            ''')
        conn.commit()
        print("[GharMol] MySQL tables ready.")
    finally:
        conn.close()

init_db()

# ── Auth decorators ───────────────────────────
def login_required(f):
    @functools.wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to continue.', 'warning')
            return redirect(url_for('login', next=request.path))
        return f(*args, **kwargs)
    return decorated

def admin_required(f):
    @functools.wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to continue.', 'warning')
            return redirect(url_for('login', next=request.path))
        if session.get('role') != 'admin':
            flash('Admin access required.', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated

def current_user():
    if 'user_id' not in session:
        return None
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute('SELECT * FROM users WHERE id=%s', (session['user_id'],))
            return cur.fetchone()
    finally:
        conn.close()

app.jinja_env.globals['current_user'] = current_user

# ── Model ─────────────────────────────────────
def load_model():
    if not os.path.exists(MODEL_PATH):
        return None
    with open(MODEL_PATH, 'rb') as f:
        return pickle.load(f)

bundle = load_model()

def get_locations():
    if bundle:
        return bundle.get('locations', [])
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute('SELECT DISTINCT location FROM properties ORDER BY location')
            return [r['location'] for r in cur.fetchall()]
    finally:
        conn.close()

def model_trained():
    return bundle is not None

# ── Price-per-sqft reference table ────────────
LOCATION_PPSF = {
    'Bandra West':68000,'Bandra East':50000,'Juhu':58000,'Worli':72000,
    'Lower Parel':55000,'Andheri West':36000,'Andheri East':28000,
    'Goregaon West':27000,'Malad West':26000,'Kandivali West':23000,
    'Borivali West':22000,'Mulund':20000,'Mumbai Powai':42000,
    'Thane':17000,'Navi Mumbai':15000,
    'Delhi Vasant Kunj':34000,'Delhi Saket':32000,'Delhi Janakpuri':20000,
    'Delhi Rohini':18000,'Delhi Dwarka':20000,
    'Gurgaon DLF City':46000,'Gurgaon Sector 56':40000,'Gurgaon Sohna Road':38000,
    'Noida Sector 18':13000,'Noida Sector 62':11000,'Noida Sector 137':9500,
    'Bangalore Koramangala':44000,'Bangalore Indiranagar':40000,
    'Bangalore HSR Layout':36000,'Bangalore Whitefield':30000,
    'Bangalore Sarjapur':26000,'Bangalore Marathahalli':28000,
    'Bangalore Electronic City':19000,
    'Pune Baner':29000,'Pune Viman Nagar':30000,'Pune Kharadi':27000,
    'Pune Wakad':27000,'Pune Kothrud':28000,'Pune Hadapsar':22000,'Hinjewadi':23000,
    'Hyderabad HITEC City':36000,'Hyderabad Gachibowli':34000,
    'Hyderabad Madhapur':30000,'Hyderabad Kondapur':28000,'Hyderabad Miyapur':19000,
    'Chennai Anna Nagar':33000,'Chennai OMR':25000,
    'Chennai Sholinganallur':24000,'Chennai Velachery':23000,'Chennai Tambaram':19000,
    'Ahmedabad Satellite':19000,'Ahmedabad Bodakdev':21000,
    'Kolkata Salt Lake':22000,'Kolkata Rajarhat':17000,
}

CITY_KEYWORD_PPSF = [
    ('bandra',68000),('worli',72000),('juhu',58000),('lower parel',55000),
    ('powai',42000),('andheri',32000),('malad',26000),
    ('borivali',22000),('thane',17000),('navi mumbai',15000),
    ('vasant kunj',34000),('saket',32000),('dlf',46000),('gurgaon',40000),
    ('dwarka',20000),('rohini',18000),('noida',10000),
    ('koramangala',44000),('indiranagar',40000),('hsr layout',36000),
    ('whitefield',30000),('marathahalli',28000),('electronic city',19000),('bangalore',30000),
    ('viman nagar',30000),('kharadi',27000),('baner',29000),
    ('wakad',27000),('kothrud',28000),('hinjewadi',23000),('pune',26000),
    ('hitec',36000),('gachibowli',34000),('madhapur',30000),('kondapur',28000),('hyderabad',26000),
    ('anna nagar',33000),('velachery',23000),('omr',25000),('chennai',26000),
    ('salt lake',22000),('kolkata',19000),
    ('satellite',19000),('ahmedabad',17000),
    ('mumbai',36000),('delhi',26000),
]

PROP_MULT_PY = {'Apartment':1.0,'Independent House':1.55,'Villa':3.2}
FURN_MULT_PY = {'Fully Furnished':1.28,'Semi-Furnished':1.12,'Unfurnished':1.0}
BED_MULT_PY  = {1:0.85,2:1.0,3:1.08,4:1.15,5:1.22,6:1.28}

def get_ppsf(location):
    if location in LOCATION_PPSF:
        return LOCATION_PPSF[location]
    loc_l = location.lower().strip()
    for keyword, ppsf in CITY_KEYWORD_PPSF:
        if keyword in loc_l:
            return ppsf
    return 22000

def predict_price(area, beds, baths, location, parking, furnishing, prop_type):
    if not bundle:
        raise ValueError("Model not trained yet. Go to Admin > Train Model first.")
    ppsf      = get_ppsf(location)
    base_price = (float(area) * ppsf
                  * PROP_MULT_PY.get(prop_type, 1.0)
                  * FURN_MULT_PY.get(furnishing, 1.0)
                  * BED_MULT_PY.get(int(beds), 1.0))
    base_price += int(parking) * 200000
    known_locs = bundle.get('locations', [])
    if location in known_locs:
        try:
            encoders = bundle['encoders']
            loc_enc  = encoders['location'].transform([location])[0]
            furn_enc = encoders['furnishing'].transform([furnishing])[0]
            prop_enc = encoders['property_type'].transform([prop_type])[0]
            X        = np.array([[float(area), int(beds), int(baths),
                                  loc_enc, int(parking), furn_enc, prop_enc]])
            ml_price = float(bundle['model'].predict(X)[0])
            ratio    = ml_price / base_price if base_price > 0 else 1.0
            price    = (0.55*ml_price + 0.45*base_price) if 0.33 < ratio < 3.0 else base_price
        except Exception:
            price = base_price
    else:
        price = base_price
    return max(float(price), 100000)

# ── Dashboard builder ─────────────────────────
def build_dashboard_data(user_id=None, city_f='', type_f='', furn_f=''):
    import pandas as pd
    conn = get_db()
    try:
        with conn.cursor() as cur:
            if user_id:
                cur.execute('''
                    SELECT area_sqft, bedrooms, bathrooms, location, parking,
                           furnishing, property_type, predicted_price AS price_inr,
                           created_at, facing
                    FROM predictions WHERE user_id=%s ORDER BY id ASC
                ''', (user_id,))
            else:
                cur.execute('''
                    SELECT area_sqft, bedrooms, bathrooms, location, parking,
                           furnishing, property_type, predicted_price AS price_inr,
                           created_at, facing
                    FROM predictions ORDER BY id ASC
                ''')
            rows = cur.fetchall()
    finally:
        conn.close()

    if not rows:
        return {'empty':True,'total_records':0,
                'all_cities':[],'all_prop_types':[],'all_furnishings':[]}

    df = pd.DataFrame(rows)
    df['price_inr'] = pd.to_numeric(df['price_inr'], errors='coerce').fillna(0)
    df['area_sqft'] = pd.to_numeric(df['area_sqft'], errors='coerce').fillna(0)
    df['city']      = df['location'].astype(str).apply(lambda x: x.split()[0])
    df['ppsf']      = df['price_inr'] / df['area_sqft'].replace(0,1)

    if city_f: df = df[df['city'] == city_f]
    if type_f: df = df[df['property_type'] == type_f]
    if furn_f: df = df[df['furnishing'] == furn_f]

    if df.empty:
        return {'empty':True,'total_records':0,
                'all_cities':[],'all_prop_types':[],'all_furnishings':[]}

    cg        = df.groupby('city')
    c_avg     = cg['price_inr'].mean().sort_values(ascending=False)
    c_cnt     = cg['price_inr'].count()
    ppsf_city = df.groupby('city')['ppsf'].mean().sort_values(ascending=False)
    pt_cnt    = df['property_type'].value_counts()
    pt_avg    = df.groupby('property_type')['price_inr'].mean()
    fn_cnt    = df['furnishing'].value_counts()
    fn_avg    = df.groupby('furnishing')['price_inr'].mean()
    bhk_cnt   = df['bedrooms'].value_counts().sort_index()
    bhk_avg   = df.groupby('bedrooms')['price_inr'].mean().sort_index()
    bath_avg  = df.groupby('bathrooms')['price_inr'].mean().sort_index()
    pk_cnt    = df['parking'].value_counts().sort_index()

    abins   = [0,600,900,1200,1600,2000,3000,99999]
    alabels = ['<600','600-900','900-1200','1200-1600','1600-2000','2000-3000','3000+']
    df['abin']  = pd.cut(df['area_sqft'], bins=abins, labels=alabels)
    area_dist   = df['abin'].value_counts().reindex(alabels).fillna(0).astype(int)

    pbins   = [0,2e6,5e6,1e7,2e7,5e7,2e8]
    plabels = ['<20L','20-50L','50L-1Cr','1-2Cr','2-5Cr','5Cr+']
    df['pbin']  = pd.cut(df['price_inr'], bins=pbins, labels=plabels)
    price_dist  = df['pbin'].value_counts().reindex(plabels).fillna(0).astype(int)

    top_locs = df.groupby('location')['price_inr'].mean().sort_values(ascending=False).head(10)
    df['created_at'] = pd.to_datetime(df['created_at'], errors='coerce')
    df_ts = df.dropna(subset=['created_at']).sort_values('created_at')
    time_series = [
        {'t': str(r.created_at.strftime('%d %b %H:%M')),
         'p': round(r.price_inr/1e5, 2), 'loc': str(r.location)}
        for _, r in df_ts.iterrows()
    ]
    scatter = [
        {'x': int(r.area_sqft), 'y': round(r.price_inr/1e5, 1),
         'type': str(r.property_type), 'loc': str(r.location)}
        for _, r in df.iterrows()
    ]
    facing_cnt = df['facing'].value_counts() if 'facing' in df.columns else pd.Series(dtype=int)

    return dict(
        empty=False, total_records=len(df),
        total_locations=int(df['location'].nunique()),
        total_cities=int(df['city'].nunique()),
        price_min=int(df['price_inr'].min()), price_max=int(df['price_inr'].max()),
        price_mean=int(df['price_inr'].mean()), price_median=int(df['price_inr'].median()),
        area_min=int(df['area_sqft'].min()), area_max=int(df['area_sqft'].max()),
        city_labels=c_avg.index.tolist(),
        city_avg_lakh=[round(v/1e5,2) for v in c_avg],
        city_count=[int(c_cnt[c]) for c in c_avg.index],
        ppsf_labels=ppsf_city.index.tolist(),
        ppsf_vals=[round(v,0) for v in ppsf_city],
        pt_labels=pt_cnt.index.tolist(),
        pt_counts=[int(v) for v in pt_cnt],
        pt_avg_lakh=[round(pt_avg.get(l,0)/1e5,2) for l in pt_cnt.index],
        fn_labels=fn_cnt.index.tolist(),
        fn_counts=[int(v) for v in fn_cnt],
        fn_avg_lakh=[round(fn_avg.get(l,0)/1e5,2) for l in fn_cnt.index],
        bhk_labels=[f"{b} BHK" for b in bhk_cnt.index],
        bhk_counts=[int(v) for v in bhk_cnt],
        bhk_avg_lakh=[round(v/1e5,2) for v in bhk_avg],
        bath_labels=[f"{b} Bath" for b in bath_avg.index],
        bath_avg_lakh=[round(v/1e5,2) for v in bath_avg],
        pk_labels=[('No Parking' if p==0 else f"{p} Spot{'s' if p>1 else ''}") for p in pk_cnt.index],
        pk_counts=[int(v) for v in pk_cnt],
        area_bin_labels=alabels, area_bin_counts=[int(v) for v in area_dist],
        price_bin_labels=plabels, price_bin_counts=[int(v) for v in price_dist],
        top_loc_labels=top_locs.index.tolist(),
        top_loc_vals=[round(v/1e5,2) for v in top_locs],
        scatter=scatter, time_series=time_series,
        facing_labels=facing_cnt.index.tolist() if not facing_cnt.empty else [],
        facing_counts=[int(v) for v in facing_cnt] if not facing_cnt.empty else [],
        all_cities=sorted(df['city'].unique().tolist()),
        all_prop_types=sorted(df['property_type'].dropna().unique().tolist()),
        all_furnishings=sorted(df['furnishing'].dropna().unique().tolist()),
    )

# ══════════════════════════════════════════════
# AUTH ROUTES
# ══════════════════════════════════════════════

@app.route('/register', methods=['GET','POST'])
def register():
    if 'user_id' in session:
        return redirect(url_for('index'))
    if request.method == 'POST':
        full_name = request.form.get('full_name','').strip()
        email     = request.form.get('email','').strip().lower()
        password  = request.form.get('password','')
        confirm   = request.form.get('confirm_password','')
        if not full_name or not email or not password:
            flash('All fields are required.','danger')
            return render_template('register.html')
        if len(full_name) < 2:
            flash('Name must be at least 2 characters.','danger')
            return render_template('register.html')
        if '@' not in email or '.' not in email:
            flash('Please enter a valid email address.','danger')
            return render_template('register.html')
        if len(password) < 6:
            flash('Password must be at least 6 characters.','danger')
            return render_template('register.html')
        if password != confirm:
            flash('Passwords do not match.','danger')
            return render_template('register.html')

        conn = get_db()
        try:
            with conn.cursor() as cur:
                cur.execute('SELECT id FROM users WHERE email=%s',(email,))
                if cur.fetchone():
                    flash('An account with this email already exists.','warning')
                    return render_template('register.html')
                cur.execute('SELECT COUNT(*) AS c FROM users')
                count = cur.fetchone()['c']
                role  = 'admin' if count == 0 else 'user'
                cur.execute(
                    'INSERT INTO users (full_name,email,password_hash,role) VALUES (%s,%s,%s,%s)',
                    (full_name, email, generate_password_hash(password), role)
                )
                conn.commit()
                cur.execute('SELECT * FROM users WHERE email=%s',(email,))
                user = cur.fetchone()
        finally:
            conn.close()

        session['user_id']   = user['id']
        session['user_name'] = user['full_name']
        session['role']      = user['role']
        flash(f'Welcome to GharMol, {full_name}!','success')
        return redirect(url_for('index'))
    return render_template('register.html')


@app.route('/login', methods=['GET','POST'])
def login():
    if 'user_id' in session:
        return redirect(url_for('index'))
    if request.method == 'POST':
        email    = request.form.get('email','').strip().lower()
        password = request.form.get('password','')
        if not email or not password:
            flash('Email and password are required.','danger')
            return render_template('login.html')
        conn = get_db()
        try:
            with conn.cursor() as cur:
                cur.execute('SELECT * FROM users WHERE email=%s',(email,))
                user = cur.fetchone()
        finally:
            conn.close()
        if not user or not check_password_hash(user['password_hash'], password):
            flash('Invalid email or password.','danger')
            return render_template('login.html')
        session['user_id']   = user['id']
        session['user_name'] = user['full_name']
        session['role']      = user['role']
        flash(f'Welcome back, {user["full_name"]}!','success')
        return redirect(request.args.get('next') or url_for('index'))
    return render_template('login.html')


@app.route('/logout')
def logout():
    name = session.get('user_name','')
    session.clear()
    flash(f'You have been logged out. See you soon, {name}!','info')
    return redirect(url_for('login'))

# ══════════════════════════════════════════════
# MAIN ROUTES
# ══════════════════════════════════════════════

@app.route('/')
@login_required
def index():
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute(
                'SELECT COUNT(*) AS cnt, AVG(predicted_price) AS avg '
                'FROM predictions WHERE user_id=%s', (session['user_id'],)
            )
            pred_row = cur.fetchone()
            cur.execute('SELECT COUNT(*) AS cnt FROM properties')
            prop_count = cur.fetchone()['cnt']
            cur.execute('SELECT COUNT(*) AS cnt FROM users')
            user_count = cur.fetchone()['cnt']
    finally:
        conn.close()
    stats = {
        'my_predictions':   pred_row['cnt'],
        'avg_price':        pred_row['avg'] or 0,
        'total_properties': prop_count,
        'total_users':      user_count,
        'model_trained':    model_trained(),
    }
    results = bundle['results'] if bundle else {}
    best    = bundle['best_model_name'] if bundle else 'Not trained'
    return render_template('index.html', stats=stats, best_model=best, model_results=results)


@app.route('/predict', methods=['GET'])
@login_required
def predict_form():
    global bundle
    bundle = load_model()
    if not model_trained():
        flash('Model not trained yet. Admin needs to add properties and train first.','warning')
        return redirect(url_for('index'))
    return render_template('predict.html',
                           locations=get_locations(),
                           furnishings=bundle.get('furnishings',[]),
                           property_types=bundle.get('property_types',[]))


@app.route('/predict', methods=['POST'])
@login_required
def predict_submit():
    try:
        area       = float(request.form['area_sqft'])
        beds       = int(request.form['bedrooms'])
        baths      = int(request.form['bathrooms'])
        location   = request.form['location'].strip()
        parking    = int(request.form['parking'])
        furnishing = request.form['furnishing']
        prop_type  = request.form['property_type']
        floor      = int(request.form.get('floor_number', 0) or 0)
        age        = int(request.form.get('age_years', 0) or 0)
        facing     = request.form.get('facing','East')
        society    = request.form.get('society_name','').strip()
        city       = location.split()[0]
        if area <= 0 or beds <= 0 or baths <= 0 or not location:
            flash('Please enter valid values.','danger')
            return redirect(url_for('predict_form'))
        price = predict_price(area, beds, baths, location, parking, furnishing, prop_type)
        conn = get_db()
        try:
            with conn.cursor() as cur:
                cur.execute('''
                    INSERT INTO predictions
                      (user_id,area_sqft,bedrooms,bathrooms,location,city,
                       parking,furnishing,property_type,floor_number,age_years,
                       facing,society_name,predicted_price,created_at)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ''', (session['user_id'], area, beds, baths, location, city,
                      parking, furnishing, prop_type, floor, age, facing,
                      society, price, datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
            conn.commit()
        finally:
            conn.close()
        return render_template('result.html',
                               price=price, area=area, beds=beds, baths=baths,
                               location=location, parking=parking,
                               furnishing=furnishing, prop_type=prop_type,
                               floor=floor, age=age, facing=facing,
                               society=society, best_model=bundle['best_model_name'])
    except Exception as e:
        flash(f'Error: {str(e)}','danger')
        return redirect(url_for('predict_form'))


@app.route('/dashboard')
@login_required
def dashboard():
    city_f = request.args.get('city','')
    type_f = request.args.get('prop_type','')
    furn_f = request.args.get('furnishing','')
    dash   = build_dashboard_data(session['user_id'], city_f, type_f, furn_f)
    results = bundle['results'] if bundle else {}
    best    = bundle['best_model_name'] if bundle else 'Not trained'
    return render_template('dashboard.html',
                           results=results, best_model=best,
                           dash=dash, dash_json=json.dumps(dash),
                           city_filter=city_f, type_filter=type_f, furn_filter=furn_f)


@app.route('/history')
@login_required
def history():
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute(
                'SELECT * FROM predictions WHERE user_id=%s ORDER BY id DESC LIMIT 200',
                (session['user_id'],)
            )
            rows = cur.fetchall()
    finally:
        conn.close()
    return render_template('history.html', predictions=rows)


@app.route('/history/clear', methods=['POST'])
@login_required
def clear_history():
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute('DELETE FROM predictions WHERE user_id=%s',(session['user_id'],))
        conn.commit()
    finally:
        conn.close()
    flash('Your prediction history cleared.','info')
    return redirect(url_for('history'))


@app.route('/emi')
@login_required
def emi_calculator():
    return render_template('emi.html')

# ══════════════════════════════════════════════
# ADMIN ROUTES
# ══════════════════════════════════════════════

@app.route('/admin')
@admin_required
def admin():
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute('SELECT * FROM properties ORDER BY id DESC')
            properties = cur.fetchall()
            cur.execute('SELECT id,full_name,email,role,created_at FROM users ORDER BY id DESC')
            users = cur.fetchall()
    finally:
        conn.close()
    results = bundle['results'] if bundle else {}
    best    = bundle['best_model_name'] if bundle else None
    return render_template('admin.html',
                           properties=properties, users=users,
                           prop_count=len(properties), user_count=len(users),
                           results=results, best_model=best,
                           model_trained=model_trained())


@app.route('/admin/add', methods=['POST'])
@admin_required
def admin_add_property():
    try:
        area      = float(request.form['area_sqft'])
        beds      = int(request.form['bedrooms'])
        baths     = int(request.form['bathrooms'])
        location  = request.form['location'].strip()
        city      = request.form['city'].strip()
        parking   = int(request.form.get('parking',1))
        furnishing= request.form['furnishing']
        prop_type = request.form['property_type']
        floor     = int(request.form.get('floor_number',0) or 0)
        age       = int(request.form.get('age_years',0) or 0)
        facing    = request.form.get('facing','East')
        price     = float(request.form['price_inr'])
        if area<=0 or beds<=0 or baths<=0 or price<=0 or not location or not city:
            flash('All fields are required and must be positive.','danger')
            return redirect(url_for('admin'))
        conn = get_db()
        try:
            with conn.cursor() as cur:
                cur.execute('''
                    INSERT INTO properties
                      (area_sqft,bedrooms,bathrooms,location,city,parking,
                       furnishing,property_type,floor_number,age_years,facing,
                       price_inr,added_by)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ''', (area,beds,baths,location,city,parking,
                      furnishing,prop_type,floor,age,facing,price,session['user_id']))
            conn.commit()
        finally:
            conn.close()
        flash(f'Property added! ({location}, Rs {format_inr(int(price))})','success')
    except Exception as e:
        flash(f'Error: {str(e)}','danger')
    return redirect(url_for('admin'))


@app.route('/admin/delete/<int:pid>', methods=['POST'])
@admin_required
def admin_delete_property(pid):
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute('DELETE FROM properties WHERE id=%s',(pid,))
        conn.commit()
    finally:
        conn.close()
    flash('Property deleted.','info')
    return redirect(url_for('admin'))


@app.route('/admin/train', methods=['POST'])
@admin_required
def admin_train():
    global bundle
    import pandas as pd
    from sklearn.model_selection import train_test_split
    from sklearn.linear_model import LinearRegression
    from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
    from sklearn.preprocessing import LabelEncoder
    from sklearn.metrics import r2_score, mean_absolute_error, mean_squared_error
    import matplotlib; matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import seaborn as sns

    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute('SELECT * FROM properties')
            rows = cur.fetchall()
    finally:
        conn.close()

    if len(rows) < 10:
        flash(f'Need at least 10 properties. You have {len(rows)}.','warning')
        return redirect(url_for('admin'))

    df = pd.DataFrame(rows)
    df['price_inr'] = pd.to_numeric(df['price_inr'], errors='coerce')
    df['area_sqft'] = pd.to_numeric(df['area_sqft'], errors='coerce')
    df.dropna(subset=['price_inr','area_sqft'], inplace=True)

    encoders = {}
    for col in ['location','furnishing','property_type']:
        le = LabelEncoder()
        df[col+'_enc'] = le.fit_transform(df[col].astype(str))
        encoders[col]  = le

    feature_cols = ['area_sqft','bedrooms','bathrooms',
                    'location_enc','parking','furnishing_enc','property_type_enc']
    X = df[feature_cols].values
    y = df['price_inr'].values

    test_sz = min(0.2, max(2/len(df), 0.1))
    X_train,X_test,y_train,y_test = train_test_split(X,y,test_size=test_sz,random_state=42)

    models = {
        'Linear Regression': LinearRegression(),
        'Random Forest':     RandomForestRegressor(
            n_estimators=200,max_depth=min(12,len(df)//3),
            min_samples_split=2,random_state=42,n_jobs=-1),
        'Gradient Boosting': GradientBoostingRegressor(
            n_estimators=200,learning_rate=0.1,
            max_depth=min(5,max(2,len(df)//5)),random_state=42),
    }
    results = {}; trained_models = {}
    for name, mdl in models.items():
        mdl.fit(X_train, y_train)
        y_pred = mdl.predict(X_test)
        r2   = r2_score(y_test, y_pred)
        mae  = mean_absolute_error(y_test, y_pred)
        rmse = float(np.sqrt(mean_squared_error(y_test, y_pred)))
        results[name] = {'R2':round(r2,4),'MAE':round(mae,2),'RMSE':round(rmse,2)}
        trained_models[name] = mdl

    best_name  = max(results, key=lambda k: results[k]['R2'])
    new_bundle = {
        'model':           trained_models[best_name],
        'encoders':        encoders,
        'feature_cols':    feature_cols,
        'results':         results,
        'best_model_name': best_name,
        'locations':       sorted(df['location'].unique().tolist()),
        'furnishings':     sorted(df['furnishing'].unique().tolist()),
        'property_types':  sorted(df['property_type'].unique().tolist()),
    }
    with open(MODEL_PATH,'wb') as fh:
        pickle.dump(new_bundle, fh)
    bundle = new_bundle

    CHART_DIR = os.path.join(BASE_DIR,'static','charts')
    os.makedirs(CHART_DIR, exist_ok=True)
    try:
        num_df = df[['area_sqft','bedrooms','bathrooms','parking',
                     'furnishing_enc','property_type_enc','location_enc','price_inr']].copy()
        num_df.columns = ['Area','Beds','Baths','Parking','Furnishing','Prop Type','Location','Price']
        fig,ax = plt.subplots(figsize=(9,7))
        sns.heatmap(num_df.corr(),annot=True,fmt='.2f',cmap='YlOrRd',linewidths=.5,ax=ax)
        ax.set_title('Feature Correlation',fontsize=14,fontweight='bold')
        plt.tight_layout(); fig.savefig(os.path.join(CHART_DIR,'heatmap.png'),dpi=120); plt.close(fig)

        rf = trained_models['Random Forest']
        imp = rf.feature_importances_
        labels = ['Area','Bedrooms','Bathrooms','Location','Parking','Furnishing','Prop Type']
        idx = np.argsort(imp)[::-1]
        fig,ax = plt.subplots(figsize=(9,5))
        bars = ax.bar(range(len(labels)), imp[idx], color='#FF671F', alpha=0.85)
        ax.set_xticks(range(len(labels)))
        ax.set_xticklabels([labels[i] for i in idx], rotation=30, ha='right')
        ax.set_title('Feature Importance',fontsize=14,fontweight='bold')
        for bar,val in zip(bars,imp[idx]):
            ax.text(bar.get_x()+bar.get_width()/2, bar.get_height()+0.002,
                    f'{val:.3f}', ha='center', fontsize=9)
        plt.tight_layout(); fig.savefig(os.path.join(CHART_DIR,'feature_importance.png'),dpi=120); plt.close(fig)
    except Exception:
        pass

    flash(f'Trained on {len(df)} properties! Best: {best_name} (R²={results[best_name]["R2"]})','success')
    return redirect(url_for('admin'))


@app.route('/admin/delete-user/<int:uid>', methods=['POST'])
@admin_required
def admin_delete_user(uid):
    if uid == session['user_id']:
        flash('You cannot delete your own account.','danger')
        return redirect(url_for('admin'))
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute('DELETE FROM users WHERE id=%s',(uid,))
        conn.commit()
    finally:
        conn.close()
    flash('User deleted.','info')
    return redirect(url_for('admin'))

# ── API ───────────────────────────────────────
@app.route('/api/predict', methods=['POST'])
def api_predict():
    if 'user_id' not in session:
        return jsonify({'status':'error','message':'Login required'}),401
    try:
        data       = request.get_json(force=True)
        price = predict_price(
            float(data['area_sqft']), int(data['bedrooms']), int(data['bathrooms']),
            data['location'], int(data.get('parking',1)),
            data.get('furnishing','Semi-Furnished'),
            data.get('property_type','Apartment'))
        return jsonify({'status':'success','predicted_price_inr':round(price,2),
                        'formatted':inr_label(price),'model_used':bundle['best_model_name']})
    except Exception as e:
        return jsonify({'status':'error','message':str(e)}),400

@app.route('/api/dashboard-data')
def api_dashboard():
    if 'user_id' not in session:
        return jsonify({'error':'Login required'}),401
    return jsonify(build_dashboard_data(
        session['user_id'],
        request.args.get('city',''),
        request.args.get('prop_type',''),
        request.args.get('furnishing','')
    ))

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
