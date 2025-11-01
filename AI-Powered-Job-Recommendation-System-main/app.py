from flask import Flask, render_template, request, redirect, url_for, session
import pandas as pd
from sentence_transformers import SentenceTransformer, util
import torch
import sqlite3
import smtplib
import random
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

app = Flask(__name__)
app.secret_key = 'supersecretkey'  # For session management

# ========== Database Setup ========== 
DB_PATH = 'users.db'

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            is_verified BOOLEAN DEFAULT 0
        )''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS user_activities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            activity_type TEXT,
            activity_data TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )''')
    conn.commit()
    conn.close()

init_db()

# ========== Job Dataset & Semantic Model ========== 
job_data = pd.read_csv('cleaned_job_dataset.csv')  # must include columns: location, title, salary, combined
job_texts = job_data['combined'].fillna('')

model = SentenceTransformer('paraphrase-MiniLM-L6-v2')

try:
    job_embeddings = torch.load('job_embeddings.pt')
    print("Loaded pre-generated embeddings.")
except FileNotFoundError:
    print("Embeddings not found, generating new ones...")
    job_embeddings = model.encode(
        job_texts, convert_to_tensor=True, batch_size=8, show_progress_bar=True
    )
    torch.save(job_embeddings, 'job_embeddings.pt')

# ========== Email OTP Setup ========== 
def send_otp_email(to_email, otp):
    from_email = "misfarnihalpc54321@gmail.com"
    from_password = "qergxbekmexwolyj"

    subject = "OTP for Email Verification"
    body = f"Your OTP for verification is: {otp}"

    msg = MIMEMultipart()
    msg['From'] = from_email
    msg['To'] = to_email
    msg['Subject'] = subject
    msg.attach(MIMEText(body, 'plain'))

    try:
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(from_email, from_password)
        server.sendmail(from_email, to_email, msg.as_string())
        server.quit()
        return True
    except Exception as e:
        print(f"Failed to send OTP. Error: {e}")
        return False

# ========== Utility Functions ========== 
def get_user_id(username):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM users WHERE username = ?", (username,))
    user_id = cursor.fetchone()[0]
    conn.close()
    return user_id

def save_user_activity(user_id, activity_type, activity_data):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO user_activities (user_id, activity_type, activity_data)
        VALUES (?, ?, ?)
    ''', (user_id, activity_type, activity_data))
    conn.commit()
    conn.close()

# ========== Routes ========== 
@app.route('/')
def main():
    return render_template('welcome.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE username = ? AND password = ?", (username, password))
        user = cursor.fetchone()
        conn.close()

        if user:
            session['user'] = username
            return redirect(url_for('home'))
        else:
            error = "Invalid username or password."
    return render_template('login.html', error=error)

@app.route('/register', methods=['GET', 'POST'])
def register():
    error = None
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        email = request.form['email']

        otp = random.randint(1000, 9999)
        if send_otp_email(email, otp):
            session['otp'] = otp
            session['temp_username'] = username
            session['temp_password'] = password
            session['temp_email'] = email
            return redirect(url_for('verify_otp'))
        else:
            error = "Failed to send OTP. Please try again."
    return render_template('register.html', error=error)

@app.route('/verify_otp', methods=['GET', 'POST'])
def verify_otp():
    email = session.get('temp_email')
    if email:
        name, domain = email.split('@')
        masked_email = name[0] + '***@' + domain
    else:
        masked_email = 'your email'

    error = None
    if request.method == 'POST':
        entered_otp = request.form['otp']
        if str(entered_otp) == str(session.get('otp')):
            username = session.pop('temp_username')
            password = session.pop('temp_password')
            email = session.pop('temp_email')

            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            try:
                cursor.execute(
                    "INSERT INTO users (username, password, email) VALUES (?, ?, ?)" ,
                    (username, password, email)
                )
                conn.commit()
            except sqlite3.IntegrityError:
                error = "Username or email already exists."
            finally:
                conn.close()

            if not error:
                session.pop('otp', None)
                return redirect(url_for('login'))
        else:
            error = "Invalid OTP. Please try again."
    return render_template('verify_otp.html', masked_email=masked_email, error=error)

@app.route('/home')
def home():
    if 'user' not in session:
        return redirect(url_for('login'))
    user_id = get_user_id(session['user'])
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT username, email FROM users WHERE id = ?", (user_id,))
    user_info = cursor.fetchone()
    conn.close()
    return render_template('index.html', user_info=user_info)

@app.route('/results', methods=['POST'])
def results():
    if 'user' not in session:
        return redirect(url_for('login'))
    user_input = request.form['skills']
    user_embedding = model.encode(user_input, convert_to_tensor=True)
    similarities = util.cos_sim(user_embedding, job_embeddings)[0]
    top_indices = similarities.argsort(descending=True)[:10]
    recommended_jobs = job_data.iloc[top_indices]

    user_id = get_user_id(session['user'])
    activity_data = {
        'type': 'skills_search',
        'search_term': user_input,
        'results': recommended_jobs.to_dict(orient='records')
    }
    save_user_activity(user_id, 'job_search', str(activity_data))

    return render_template('results.html', jobs=recommended_jobs.to_dict(orient='records'))

@app.route('/search_location', methods=['POST'])
def search_location():
    # 1. Ensure user is logged in
    if 'user' not in session:
        return redirect(url_for('login'))

    # 2. Grab the query from the form
    loc_query = request.form['location'].strip()

    # 3. Filter on the exact column names in your CSV
    mask = job_data['Location'].str.contains(loc_query, case=False, na=False)
    filtered = job_data.loc[mask, ['Location', 'Job Title', 'Salary']].head(50)


    # 4. Rename them to lowercase keys your Jinja expects
    filtered = filtered.rename(columns={
        'Location': 'location',
        'Job Title': 'title',
        'Salary': 'salary'
    })

    # 5. Turn into a list of dicts
    jobs = filtered.to_dict(orient='records')

    # 6. (Optional) Log this activity
    user_id = get_user_id(session['user'])
    save_user_activity(user_id, 'location_search', str({
        'search_term': loc_query,
        'results_count': len(jobs)
    }))

    # 7. Render—your locations.html can stay:
    #    {{ job.location }}, {{ job.title }}, {{ job.salary }}
    return render_template('locations.html', query=loc_query, jobs=jobs)

@app.route('/industry_search', methods=['POST'])
def industry_search():
    if 'user' not in session:
        return redirect(url_for('login'))

    industry_input = request.form['industry'].strip().lower()

    # Filter the jobs by matching the Industry column (case-insensitive)
    filtered_jobs = job_data[job_data['Industry'].str.lower().str.contains(industry_input, na=False)]

    # Select only needed columns and limit to 50 results
    filtered_jobs = filtered_jobs[['Industry', 'Job Title', 'Salary', 'Experience Level']].dropna().head(50)

    # Save activity
    user_id = get_user_id(session['user'])
    activity_data = {
        'type': 'industry_search',
        'industry': industry_input,
        'results_count': len(filtered_jobs)
    }
    save_user_activity(user_id, 'industry_search', str(activity_data))

    return render_template('industry.html', jobs=filtered_jobs.to_dict(orient='records'))
@app.route('/logout', methods=['POST'])
def logout():
    # Clear session or user info here if used
    session.clear()
    return redirect(url_for('home')) 


if __name__ == '__main__':
    app.run(debug=True)
