from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import sqlite3
import os
from datetime import datetime
from functools import wraps

app = Flask(__name__)
app.secret_key = 'your-secret-key-change-in-production'
app.config['UPLOAD_FOLDER'] = os.path.join('static', 'uploads')
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

# Ensure upload folder exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

DATABASE = 'database.db'

def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cursor = conn.cursor()

    # Create tables
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT,
            price REAL NOT NULL,
            image TEXT,
            stock INTEGER DEFAULT 0,
            category TEXT
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            is_admin INTEGER DEFAULT 0
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            total REAL NOT NULL,
            date TEXT NOT NULL,
            status TEXT DEFAULT 'pending',
            customer_name TEXT,
            customer_email TEXT,
            customer_address TEXT
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            subtotal REAL NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders (id),
            FOREIGN KEY (product_id) REFERENCES products (id)
        )
    ''')

    # Create default admin user if not exists (hardcoded credentials admin/admin123)
    cursor.execute('SELECT * FROM users WHERE username = ?', ('admin',))
    if not cursor.fetchone():
        hashed_password = generate_password_hash('admin123')
        cursor.execute('INSERT INTO users (username, password, is_admin) VALUES (?, ?, ?)',
                       ('admin', hashed_password, 1))

    # Insert sample products if empty
    cursor.execute('SELECT COUNT(*) as count FROM products')
    if cursor.fetchone()['count'] == 0:
        sample_products = [
            ('Wireless Headphones', 'Premium noise-cancelling wireless headphones with 30-hour battery life', 89.99, 'headphones.jpg', 25, 'Electronics'),
            ('Smart Watch', 'Fitness tracking smartwatch with heart rate monitor and GPS', 199.99, 'smartwatch.jpg', 15, 'Electronics'),
            ('Laptop Backpack', 'Durable laptop backpack with USB charging port and water-resistant material', 49.99, 'backpack.jpg', 40, 'Accessories'),
            ('Bluetooth Speaker', 'Portable Bluetooth speaker with 360-degree sound and waterproof design', 59.99, 'speaker.jpg', 30, 'Electronics'),
            ('Yoga Mat', 'Non-slip eco-friendly yoga mat with carrying strap', 29.99, 'yogamat.jpg', 50, 'Sports'),
            ('Coffee Maker', 'Programmable coffee maker with thermal carafe', 79.99, 'coffeemaker.jpg', 20, 'Home'),
            ('Running Shoes', 'Lightweight running shoes with breathable mesh and cushioned sole', 119.99, 'shoes.jpg', 35, 'Sports'),
            ('Desk Lamp', 'LED desk lamp with adjustable brightness and USB charging port', 39.99, 'lamp.jpg', 45, 'Home'),
        ]
        cursor.executemany('INSERT INTO products (name, description, price, image, stock, category) VALUES (?, ?, ?, ?, ?, ?)', sample_products)

    conn.commit()
    conn.close()

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'admin_logged_in' not in session:
            flash('Please log in to access this page', 'error')
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return decorated_function

@app.route('/')
def index():
    conn = get_db()
    cursor = conn.cursor()

    category = request.args.get('category')
    search = request.args.get('search')

    if category:
        cursor.execute('SELECT * FROM products WHERE category = ?', (category,))
    elif search:
        cursor.execute('SELECT * FROM products WHERE name LIKE ? OR description LIKE ?', (f'%{search}%', f'%{search}%'))
    else:
        cursor.execute('SELECT * FROM products')

    products = cursor.fetchall()

    cursor.execute('SELECT DISTINCT category FROM products')
    categories = cursor.fetchall()

    conn.close()

    cart_count = sum(session.get('cart', {}).values()) if session.get('cart') else 0

    return render_template('index.html', products=products, categories=categories, cart_count=cart_count)

@app.route('/product/<int:id>')
def product_detail(id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM products WHERE id = ?', (id,))
    product = cursor.fetchone()
    conn.close()

    if not product:
        flash('Product not found', 'error')
        return redirect(url_for('index'))

    cart_count = sum(session.get('cart', {}).values()) if session.get('cart') else 0
    return render_template('product_detail.html', product=product, cart_count=cart_count)

@app.route('/add_to_cart/<int:id>')
def add_to_cart(id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM products WHERE id = ?', (id,))
    product = cursor.fetchone()
    conn.close()

    if not product:
        flash('Product not found', 'error')
        return redirect(url_for('index'))

    if 'cart' not in session:
        session['cart'] = {}

    cart = session['cart']
    product_id = str(id)

    if product_id in cart:
        cart[product_id] += 1
    else:
        cart[product_id] = 1

    session['cart'] = cart
    flash(f'{product["name"]} added to cart!', 'success')

    return redirect(request.referrer or url_for('index'))

@app.route('/update_cart/<int:id>', methods=['POST'])
def update_cart(id):
    quantity = int(request.form.get('quantity', 1))

    if 'cart' in session:
        cart = session['cart']
        product_id = str(id)

        if quantity > 0:
            cart[product_id] = quantity
        else:
            cart.pop(product_id, None)

        session['cart'] = cart

    return redirect(url_for('cart'))

@app.route('/remove_from_cart/<int:id>')
def remove_from_cart(id):
    if 'cart' in session:
        cart = session['cart']
        product_id = str(id)

        if product_id in cart:
            cart.pop(product_id)
            session['cart'] = cart
            flash('Item removed from cart', 'success')

    return redirect(url_for('cart'))

@app.route('/cart')
def cart():
    if 'cart' not in session or not session['cart']:
        return render_template('cart.html', cart_items=[], total=0, cart_count=0)

    conn = get_db()
    cursor = conn.cursor()

    cart_items = []
    total = 0

    for product_id, quantity in session['cart'].items():
        cursor.execute('SELECT * FROM products WHERE id = ?', (product_id,))
        product = cursor.fetchone()

        if product:
            subtotal = product['price'] * quantity
            cart_items.append({
                'product': product,
                'quantity': quantity,
                'subtotal': subtotal
            })
            total += subtotal

    conn.close()
    cart_count = sum(session.get('cart', {}).values()) if session.get('cart') else 0

    return render_template('cart.html', cart_items=cart_items, total=total, cart_count=cart_count)

@app.route('/checkout', methods=['GET', 'POST'])
def checkout():
    if 'cart' not in session or not session['cart']:
        flash('Your cart is empty', 'error')
        return redirect(url_for('index'))

    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        address = request.form.get('address')

        if not all([name, email, address]):
            flash('Please fill in all fields', 'error')
            return redirect(url_for('checkout'))

        conn = get_db()
        cursor = conn.cursor()

        # Calculate total
        total = 0
        for product_id, quantity in session['cart'].items():
            cursor.execute('SELECT price FROM products WHERE id = ?', (product_id,))
            product = cursor.fetchone()
            if product:
                total += product['price'] * quantity

        # Create order
        date = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        cursor.execute('''
            INSERT INTO orders (total, date, customer_name, customer_email, customer_address, status)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (total, date, name, email, address, 'completed'))

        order_id = cursor.lastrowid

        # Add order items
        for product_id, quantity in session['cart'].items():
            cursor.execute('SELECT price FROM products WHERE id = ?', (product_id,))
            product = cursor.fetchone()
            if product:
                subtotal = product['price'] * quantity
                cursor.execute('''
                    INSERT INTO order_items (order_id, product_id, quantity, subtotal)
                    VALUES (?, ?, ?, ?)
                ''', (order_id, product_id, quantity, subtotal))

                # Update stock
                cursor.execute('UPDATE products SET stock = stock - ? WHERE id = ?', (quantity, product_id))

        conn.commit()
        conn.close()

        # Clear cart
        session.pop('cart', None)

        flash(f'Order #{order_id} placed successfully!', 'success')
        return redirect(url_for('order_confirmation', order_id=order_id))

    conn = get_db()
    cursor = conn.cursor()

    cart_items = []
    total = 0

    for product_id, quantity in session['cart'].items():
        cursor.execute('SELECT * FROM products WHERE id = ?', (product_id,))
        product = cursor.fetchone()

        if product:
            subtotal = product['price'] * quantity
            cart_items.append({
                'product': product,
                'quantity': quantity,
                'subtotal': subtotal
            })
            total += subtotal

    conn.close()
    cart_count = sum(session.get('cart', {}).values()) if session.get('cart') else 0

    return render_template('checkout.html', cart_items=cart_items, total=total, cart_count=cart_count)

@app.route('/order/<int:order_id>')
def order_confirmation(order_id):
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute('SELECT * FROM orders WHERE id = ?', (order_id,))
    order = cursor.fetchone()

    if not order:
        flash('Order not found', 'error')
        return redirect(url_for('index'))

    cursor.execute('''
        SELECT oi.*, p.name, p.price, p.image
        FROM order_items oi
        JOIN products p ON oi.product_id = p.id
        WHERE oi.order_id = ?
    ''', (order_id,))
    items = cursor.fetchall()

    conn.close()
    cart_count = sum(session.get('cart', {}).values()) if session.get('cart') else 0

    return render_template('order_confirmation.html', order=order, items=items, cart_count=cart_count)

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if 'admin_logged_in' in session:
        return redirect(url_for('admin_dashboard'))

    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')

        conn = get_db()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM users WHERE username = ? AND is_admin = 1', (username,))
        user = cursor.fetchone()
        conn.close()

        if user and check_password_hash(user['password'], password):
            session['admin_logged_in'] = True
            session['admin_username'] = username
            flash('Logged in successfully!', 'success')
            return redirect(url_for('admin_dashboard'))
        else:
            flash('Invalid credentials', 'error')

    return render_template('admin_login.html')

@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_logged_in', None)
    session.pop('admin_username', None)
    flash('Logged out successfully', 'success')
    return redirect(url_for('index'))

@app.route('/admin')
@login_required
def admin_dashboard():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute('SELECT * FROM products ORDER BY id DESC')
    products = cursor.fetchall()

    cursor.execute('SELECT COUNT(*) as count FROM orders')
    total_orders = cursor.fetchone()['count']

    cursor.execute('SELECT SUM(total) as revenue FROM orders')
    total_revenue = cursor.fetchone()['revenue'] or 0

    cursor.execute('SELECT COUNT(*) as count FROM products')
    total_products = cursor.fetchone()['count']

    conn.close()

    return render_template('admin_dashboard.html',
                           products=products,
                           total_orders=total_orders,
                           total_revenue=total_revenue,
                           total_products=total_products)

@app.route('/admin/product/add', methods=['GET', 'POST'])
@login_required
def admin_add_product():
    if request.method == 'POST':
        name = request.form.get('name')
        description = request.form.get('description')
        price = float(request.form.get('price'))
        stock = int(request.form.get('stock', 0))
        category = request.form.get('category')

        image_filename = None
        if 'image' in request.files:
            file = request.files['image']
            if file and file.filename and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
                image_filename = f"{timestamp}_{filename}"
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], image_filename))

        conn = get_db()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO products (name, description, price, image, stock, category)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (name, description, price, image_filename, stock, category))
        conn.commit()
        conn.close()

        flash('Product added successfully!', 'success')
        return redirect(url_for('admin_dashboard'))

    return render_template('admin_product_form.html', product=None)

@app.route('/admin/product/edit/<int:id>', methods=['GET', 'POST'])
@login_required
def admin_edit_product(id):
    conn = get_db()
    cursor = conn.cursor()

    if request.method == 'POST':
        name = request.form.get('name')
        description = request.form.get('description')
        price = float(request.form.get('price'))
        stock = int(request.form.get('stock', 0))
        category = request.form.get('category')

        cursor.execute('SELECT image FROM products WHERE id = ?', (id,))
        current_product = cursor.fetchone()
        image_filename = current_product['image']

        if 'image' in request.files:
            file = request.files['image']
            if file and file.filename and allowed_file(file.filename):
                # Delete old image
                if image_filename:
                    old_path = os.path.join(app.config['UPLOAD_FOLDER'], image_filename)
                    if os.path.exists(old_path):
                        os.remove(old_path)

                filename = secure_filename(file.filename)
                timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
                image_filename = f"{timestamp}_{filename}"
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], image_filename))

        cursor.execute('''
            UPDATE products
            SET name = ?, description = ?, price = ?, image = ?, stock = ?, category = ?
            WHERE id = ?
        ''', (name, description, price, image_filename, stock, category, id))
        conn.commit()
        conn.close()

        flash('Product updated successfully!', 'success')
        return redirect(url_for('admin_dashboard'))

    cursor.execute('SELECT * FROM products WHERE id = ?', (id,))
    product = cursor.fetchone()
    conn.close()

    if not product:
        flash('Product not found', 'error')
        return redirect(url_for('admin_dashboard'))

    return render_template('admin_product_form.html', product=product)

@app.route('/admin/product/delete/<int:id>')
@login_required
def admin_delete_product(id):
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute('SELECT image FROM products WHERE id = ?', (id,))
    product = cursor.fetchone()

    if product and product['image']:
        image_path = os.path.join(app.config['UPLOAD_FOLDER'], product['image'])
        if os.path.exists(image_path):
            os.remove(image_path)

    cursor.execute('DELETE FROM products WHERE id = ?', (id,))
    conn.commit()
    conn.close()

    flash('Product deleted successfully!', 'success')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/orders')
@login_required
def admin_orders():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM orders ORDER BY date DESC')
    orders = cursor.fetchall()
    conn.close()

    return render_template('admin_orders.html', orders=orders)

@app.route('/admin/order/<int:order_id>')
@login_required
def admin_order_detail(order_id):
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute('SELECT * FROM orders WHERE id = ?', (order_id,))
    order = cursor.fetchone()

    cursor.execute('''
        SELECT oi.*, p.name, p.price
        FROM order_items oi
        JOIN products p ON oi.product_id = p.id
        WHERE oi.order_id = ?
    ''', (order_id,))
    items = cursor.fetchall()

    conn.close()

    return render_template('admin_order_detail.html', order=order, items=items)

if __name__ == '__main__':
    init_db()
    app.run(debug=True)
