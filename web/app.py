import os
import random
import string
import time
import requests
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'your-secret-key-change-this-in-production')

# Database configuration
database_url = os.environ.get('DATABASE_URL')

if database_url:
    # Fix common connection string issues
    if database_url.startswith('postgres://'):
        database_url = database_url.replace('postgres://', 'postgresql://', 1)
    
    # Ensure SSL mode is required
    if 'sslmode' not in database_url:
        database_url += '?sslmode=require'
    
    app.config['SQLALCHEMY_DATABASE_URI'] = database_url
else:
    # Fallback to SQLite for local development
    basedir = os.path.abspath(os.path.dirname(__file__))
    os.makedirs(os.path.join(basedir, 'instance'), exist_ok=True)
    app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{os.path.join(basedir, "instance", "database.db")}'

app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
    'pool_recycle': 300,
    'pool_pre_ping': True,
}

db = SQLAlchemy(app)

# Database Models
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    country = db.Column(db.String(100), nullable=False)
    username = db.Column(db.String(20), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    balance = db.Column(db.Float, default=0.0)
    total_invested = db.Column(db.Float, default=0.0)
    total_earned = db.Column(db.Float, default=0.0)
    hash_rate = db.Column(db.String(50), default='120 TH/s')
    total_mined = db.Column(db.String(50), default='0.00000000 BTC')
    active_workers = db.Column(db.String(10), default='0/0')
    account_verified = db.Column(db.Boolean, default=False)

class Investment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    plan = db.Column(db.String(50), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    returns = db.Column(db.Float, nullable=False)
    days = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(20), default='active')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    currency = db.Column(db.String(10), nullable=False)
    tx_hash = db.Column(db.String(100))
    status = db.Column(db.String(20), default='pending')
    type = db.Column(db.String(20), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

# Helper Functions
def generate_verification_code():
    """Generate a 6-character code with 3 uppercase, 2 lowercase, and 1 number"""
    upper = random.sample(string.ascii_uppercase, 3)
    lower = random.sample(string.ascii_lowercase, 2)
    digit = random.sample(string.digits, 1)
    code = upper + lower + digit
    random.shuffle(code)
    return ''.join(code)

def send_telegram_message(message):
    """Send notification to Telegram"""
    try:
        telegram_bot_token = os.environ.get('TELEGRAM_BOT_TOKEN', '')
        telegram_chat_id = os.environ.get('TELEGRAM_CHAT_ID', '')
        
        if telegram_bot_token and telegram_chat_id:
            url = f"https://api.telegram.org/bot{telegram_bot_token}/sendMessage"
            data = {
                "chat_id": telegram_chat_id,
                "text": message
            }
            requests.post(url, data=data)
    except:
        pass

def check_btc_transaction(tx_hash, amount):
    """Check BTC transaction using blockchain.com API"""
    try:
        url = f"https://blockchain.info/rawtx/{tx_hash}"
        response = requests.get(url)
        data = response.json()
        
        # Check if transaction is confirmed
        if data.get('block_height'):
            # Check if output matches our wallet and amount
            for output in data.get('out', []):
                if output.get('addr') == 'shsgstwtwgabbcccd544584':  # Your BTC address
                    # Convert satoshi to BTC
                    btc_amount = output['value'] / 100000000
                    if abs(btc_amount - amount) < 0.0001:  # Allow small rounding differences
                        return True
        return False
    except:
        return False

def check_eth_transaction(tx_hash, amount):
    """Check ETH transaction using Etherscan API"""
    try:
        api_key = os.environ.get('BLOCKCHAIN_API_KEY', '')
        url = f"https://api.etherscan.io/api?module=transaction&action=gettxreceiptstatus&txhash={tx_hash}&apikey={api_key}"
        response = requests.get(url)
        data = response.json()
        
        if data.get('status') == '1' and data.get('message') == 'OK':
            # Additional check for transaction details
            url2 = f"https://api.etherscan.io/api?module=proxy&action=eth_getTransactionByHash&txhash={tx_hash}&apikey={api_key}"
            response2 = requests.get(url2)
            data2 = response2.json()
            
            if data2.get('result') and data2['result'].get('to'):
                # Check if to address matches and value is correct
                if data2['result']['to'].lower() == '447shhyfafagwyw'.lower():  # Your ETH address
                    # Convert wei to ETH
                    eth_amount = int(data2['result']['value'], 16) / 10**18
                    if abs(eth_amount - amount) < 0.001:  # Allow small rounding differences
                        return True
        return False
    except:
        return False

def check_usdt_transaction(tx_hash, amount):
    """Check USDT transaction (simplified - same as ETH for demo)"""
    return check_eth_transaction(tx_hash, amount)

# Routes
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        country = request.form.get('country')
        username = request.form.get('username')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        
        # Validation
        if not all([name, email, country, username, password, confirm_password]):
            flash('All fields are required', 'error')
            return redirect(url_for('signup'))
        
        if password != confirm_password:
            flash('Passwords do not match', 'error')
            return redirect(url_for('signup'))
        
        if len(username) < 4 or len(username) > 12:
            flash('Username must be between 4 and 12 characters', 'error')
            return redirect(url_for('signup'))
        
        if not any(char.isdigit() for char in username) or not any(char.isupper() for char in username) or not any(char.islower() for char in username):
            flash('Username must contain at least one uppercase letter, one lowercase letter, and one number', 'error')
            return redirect(url_for('signup'))
        
        if len(password) < 4 or len(password) > 20:
            flash('Password must be between 4 and 20 characters', 'error')
            return redirect(url_for('signup'))
        
        # Check if user exists
        if User.query.filter_by(email=email).first():
            flash('Email already registered', 'error')
            return redirect(url_for('signup'))
        
        if User.query.filter_by(username=username).first():
            flash('Username already taken', 'error')
            return redirect(url_for('signup'))
        
        # Store in session for verification step
        session['signup_data'] = {
            'name': name,
            'email': email,
            'country': country,
            'username': username,
            'password': generate_password_hash(password)
        }
        
        return redirect(url_for('get_code'))
    
    return render_template('signup.html')

@app.route('/get_code', methods=['GET', 'POST'])
def get_code():
    if 'signup_data' not in session:
        return redirect(url_for('signup'))
    
    if request.method == 'POST':
        if 'generate_code' in request.form:
            code = generate_verification_code()
            session['verification_code'] = code
            return render_template('get_code.html', code=code)
        
        elif 'verify_code' in request.form:
            user_code = request.form.get('verification_code')
            if user_code == session.get('verification_code'):
                # Create user
                user_data = session['signup_data']
                new_user = User(
                    name=user_data['name'],
                    email=user_data['email'],
                    country=user_data['country'],
                    username=user_data['username'],
                    password=user_data['password']
                )
                db.session.add(new_user)
                db.session.commit()
                
                # Clear session data
                session.pop('signup_data', None)
                session.pop('verification_code', None)
                
                flash('Registration successful! Please login.', 'success')
                return render_template('countdown.html')
            else:
                flash('Invalid verification code. Please try again.', 'error')
    
    return render_template('get_code.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        
        if user and check_password_hash(user.password, password):
            session['user_id'] = user.id
            session['username'] = user.username
            
            # Send Telegram notification
            message = f"New login to dashboard notification from {user.name} ({user.username})"
            send_telegram_message(message)
            
            return redirect(url_for('dashboard'))
        else:
            if not user:
                flash('Invalid username', 'error')
            else:
                flash('Invalid password', 'error')
    
    return render_template('login.html')

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    user = User.query.get(session['user_id'])
    
    # Investment plans
    investment_plans = [
        {'name': 'Basic', 'min': 100, 'max': 1000, 'daily_return': 5, 'duration': 30},
        {'name': 'Silver', 'min': 1001, 'max': 5000, 'daily_return': 7, 'duration': 45},
        {'name': 'Gold', 'min': 5001, 'max': 15000, 'daily_return': 10, 'duration': 60},
        {'name': 'Platinum', 'min': 15001, 'max': 50000, 'daily_return': 15, 'duration': 90}
    ]
    
    # Mining plans
    mining_plans = [
        {'name': 'Starter', 'hash_rate': '250 GH/s', 'price': 500, 'daily_earnings': 5},
        {'name': 'Professional', 'hash_rate': '1 TH/s', 'price': 2000, 'daily_earnings': 20},
        {'name': 'Enterprise', 'hash_rate': '5 TH/s', 'price': 9000, 'daily_earnings': 95},
        {'name': 'Industrial', 'hash_rate': '25 TH/s', 'price': 40000, 'daily_earnings': 450}
    ]
    
    return render_template('dashboard.html', user=user, 
                          investment_plans=investment_plans, 
                          mining_plans=mining_plans)

@app.route('/fund_account', methods=['GET', 'POST'])
def fund_account():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    user = User.query.get(session['user_id'])
    
    if request.method == 'POST':
        amount = float(request.form.get('amount', 0))
        currency = request.form.get('currency', 'btc')
        tx_hash = request.form.get('tx_hash', '')
        
        # Handle payment proof upload
        if 'payment_proof' in request.files:
            file = request.files['payment_proof']
            if file and file.filename != '':
                # In a real app, you would save the file
                filename = f"payment_proof_{user.id}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{file.filename}"
        
        # Create transaction record
        if amount > 0:
            new_transaction = Transaction(
                user_id=user.id,
                amount=amount,
                currency=currency,
                tx_hash=tx_hash,
                type='deposit',
                status='pending'
            )
            db.session.add(new_transaction)
            db.session.commit()
            
            # Try to verify transaction automatically
            if tx_hash:
                verified = False
                if currency == 'btc':
                    verified = check_btc_transaction(tx_hash, amount)
                elif currency == 'eth':
                    verified = check_eth_transaction(tx_hash, amount)
                elif currency == 'usdt':
                    verified = check_usdt_transaction(tx_hash, amount)
                
                if verified:
                    # Update user balance and account status
                    user.balance += amount
                    user.account_verified = True
                    new_transaction.status = 'completed'
                    db.session.commit()
                    
                    # Send Telegram notification
                    message = f"Payment verified automatically: {user.name} ({user.username}) paid {amount} {currency.upper()}"
                    send_telegram_message(message)
                    
                    flash('Payment verified successfully! Your account has been funded.', 'success')
                    return render_template('payment_processing.html')
            
            # If automatic verification failed or no tx_hash provided
            message = f"Payment requires manual verification: {user.name} ({user.username}) paid {amount} {currency.upper()}. TX Hash: {tx_hash}"
            send_telegram_message(message)
            
            flash('Payment received. Please wait for verification.', 'success')
            return render_template('payment_processing.html')
    
    return render_template('fund_account.html')

@app.route('/invest', methods=['POST'])
def invest():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    user = User.query.get(session['user_id'])
    
    if not user.account_verified:
        flash('Please verify your account by making a deposit first.', 'error')
        return redirect(url_for('dashboard'))
    
    plan_name = request.form.get('plan')
    amount = float(request.form.get('amount', 0))
    
    # Find the selected plan
    investment_plans = {
        'Basic': {'min': 100, 'max': 1000, 'daily_return': 5, 'duration': 30},
        'Silver': {'min': 1001, 'max': 5000, 'daily_return': 7, 'duration': 45},
        'Gold': {'min': 5001, 'max': 15000, 'daily_return': 10, 'duration': 60},
        'Platinum': {'min': 15001, 'max': 50000, 'daily_return': 15, 'duration': 90}
    }
    
    if plan_name not in investment_plans:
        flash('Invalid investment plan.', 'error')
        return redirect(url_for('dashboard'))
    
    plan = investment_plans[plan_name]
    
    # Validate amount
    if amount < plan['min'] or amount > plan['max']:
        flash(f'Amount must be between ${plan["min"]} and ${plan["max"]} for {plan_name} plan.', 'error')
        return redirect(url_for('dashboard'))
    
    if user.balance < amount:
        flash('Insufficient balance.', 'error')
        return redirect(url_for('dashboard'))
    
    # Create investment
    user.balance -= amount
    user.total_invested += amount
    
    new_investment = Investment(
        user_id=user.id,
        plan=plan_name,
        amount=amount,
        returns=plan['daily_return'],
        days=plan['duration']
    )
    db.session.add(new_investment)
    db.session.commit()
    
    flash(f'Successfully invested ${amount} in {plan_name} plan!', 'success')
    return redirect(url_for('dashboard'))

@app.route('/mine', methods=['POST'])
def mine():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    user = User.query.get(session['user_id'])
    
    if not user.account_verified:
        flash('Please verify your account by making a deposit first.', 'error')
        return redirect(url_for('dashboard'))
    
    plan_name = request.form.get('plan')
    
    # Find the selected mining plan
    mining_plans = {
        'Starter': {'price': 500, 'hash_rate': '250 GH/s', 'daily_earnings': 5},
        'Professional': {'price': 2000, 'hash_rate': '1 TH/s', 'daily_earnings': 20},
        'Enterprise': {'price': 9000, 'hash_rate': '5 TH/s', 'daily_earnings': 95},
        'Industrial': {'price': 40000, 'hash_rate': '25 TH/s', 'daily_earnings': 450}
    }
    
    if plan_name not in mining_plans:
        flash('Invalid mining plan.', 'error')
        return redirect(url_for('dashboard'))
    
    plan = mining_plans[plan_name]
    
    if user.balance < plan['price']:
        flash('Insufficient balance.', 'error')
        return redirect(url_for('dashboard'))
    
    # Process mining purchase
    user.balance -= plan['price']
    user.hash_rate = plan['hash_rate']
    
    # Create transaction record
    new_transaction = Transaction(
        user_id=user.id,
        amount=plan['price'],
        currency='usd',
        type='mining',
        status='completed'
    )
    db.session.add(new_transaction)
    db.session.commit()
    
    flash(f'Successfully purchased {plan_name} mining plan!', 'success')
    return redirect(url_for('dashboard'))

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=False, host='0.0.0.0', port=5000)