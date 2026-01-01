import sqlite3
import os
from flask import Flask, render_template, redirect, url_for, request, session, g, jsonify
from werkzeug.utils import secure_filename
import uuid

app = Flask(__name__)
app.secret_key = "super_secret_key"

DATABASE = "database.db"
UPLOAD_FOLDER = "static/uploads"
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif"}

ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "admin123"

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# ---------------- DATABASE HELPERS ----------------
def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def get_db():
    db = getattr(g, "_database", None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
    return db

@app.teardown_appcontext
def close_conn(exception):
    db = getattr(g, "_database", None)
    if db:
        db.close()

def update_db_columns():
    conn = sqlite3.connect(DATABASE)
    cur = conn.cursor()

    try:
        cur.execute("ALTER TABLE dishes ADD COLUMN category TEXT;")
    except sqlite3.OperationalError:
        pass

    try:
        cur.execute("ALTER TABLE dishes ADD COLUMN status TEXT;")
    except sqlite3.OperationalError:
        pass

    try:
        cur.execute("ALTER TABLE dishes ADD COLUMN servings INTEGER DEFAULT 1;")
    except sqlite3.OperationalError:
        pass

    conn.commit()
    conn.close()

def init_new_tables():
    conn = sqlite3.connect(DATABASE)
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS cart (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT,
            dish_id INTEGER,
            quantity INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (dish_id) REFERENCES dishes(id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_name TEXT,
            phone TEXT,
            address TEXT,
            number_of_people INTEGER,
            total_amount REAL,
            payment_method TEXT DEFAULT 'Cash on Delivery',
            status TEXT DEFAULT 'Pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER,
            dish_id INTEGER,
            dish_name TEXT,
            quantity INTEGER,
            price REAL,
            FOREIGN KEY (order_id) REFERENCES orders(id),
            FOREIGN KEY (dish_id) REFERENCES dishes(id)
        )
    """)

    conn.commit()
    conn.close()

def get_session_id():
    if 'session_id' not in session:
        session['session_id'] = str(uuid.uuid4())
    return session['session_id']

# ---------------- PUBLIC ROUTES ----------------
@app.route("/")
def home():
    db = get_db()
    dishes = db.execute("SELECT * FROM dishes WHERE status = 'Available' ORDER BY id DESC").fetchall()
    return render_template("index.html", dishes=dishes)

@app.route("/about")
def about():
    return render_template("about.html")

@app.route("/menu")
def menu():
    db = get_db()
    category = request.args.get('category', 'All')
    
    if category and category != 'All':
        dishes = db.execute(
            "SELECT * FROM dishes WHERE status = 'Available' AND category = ? ORDER BY id DESC",
            (category,)
        ).fetchall()
    else:
        dishes = db.execute("SELECT * FROM dishes WHERE status = 'Available' ORDER BY id DESC").fetchall()
    
    return render_template("menu.html", dishes=dishes, selected_category=category)

# ---------------- DISH DETAIL ----------------
@app.route("/menu/<int:dish_id>")
def dish_detail(dish_id):
    db = get_db()
    dish = db.execute("SELECT * FROM dishes WHERE id = ?", (dish_id,)).fetchone()
    if not dish:
        return "Dish not found", 404
    return render_template("dish_detail.html", dish=dish)

# ---------------- CART ----------------
@app.route("/add-to-cart", methods=["POST"])
def add_to_cart():
    dish_id = request.form.get("dish_id")
    quantity = int(request.form.get("quantity", 1))

    if not dish_id:
        if request.headers.get('Content-Type') == 'application/json' or request.is_json:
            return {"success": False, "message": "No dish ID provided"}, 400
        return redirect(url_for("menu"))

    session_id = get_session_id()
    db = get_db()

    existing = db.execute(
        "SELECT * FROM cart WHERE session_id = ? AND dish_id = ?",
        (session_id, dish_id)
    ).fetchone()

    if existing:
        db.execute("""
            UPDATE cart SET quantity = quantity + ?
            WHERE session_id = ? AND dish_id = ?
        """, (quantity, session_id, dish_id))
    else:
        db.execute("""
            INSERT INTO cart (session_id, dish_id, quantity)
            VALUES (?, ?, ?)
        """, (session_id, dish_id, quantity))

    db.commit()
    
    # Get updated cart count
    result = db.execute(
        "SELECT SUM(quantity) as total FROM cart WHERE session_id = ?",
        (session_id,)
    ).fetchone()
    cart_count = result["total"] if result["total"] else 0
    
    # Check if this is an AJAX request
    is_ajax = (
        request.headers.get('X-Requested-With') == 'XMLHttpRequest' or
        'application/json' in request.headers.get('Accept', '') or
        request.is_json
    )
    
    if is_ajax:
        return jsonify({"success": True, "cart_count": cart_count})
    
    # For non-AJAX requests, redirect to cart page
    return redirect(url_for("view_cart"))

@app.route("/cart")
def view_cart():
    session_id = get_session_id()
    db = get_db()

    cart_items = db.execute("""
        SELECT c.id, c.dish_id, c.quantity, d.name, d.price, d.image
        FROM cart c
        JOIN dishes d ON c.dish_id = d.id
        WHERE c.session_id = ?
    """, (session_id,)).fetchall()

    total = sum(float(item['price']) * item['quantity'] for item in cart_items) if cart_items else 0.0

    return render_template("cart.html", cart_items=cart_items, total=total)

@app.route("/remove-from-cart/<int:cart_id>")
def remove_from_cart(cart_id):
    session_id = get_session_id()
    db = get_db()
    db.execute("DELETE FROM cart WHERE id = ? AND session_id = ?", (cart_id, session_id))
    db.commit()
    
    # Get updated cart data
    cart_items = db.execute("""
        SELECT c.id, c.dish_id, c.quantity, d.name, d.price, d.image
        FROM cart c
        JOIN dishes d ON c.dish_id = d.id
        WHERE c.session_id = ?
    """, (session_id,)).fetchall()
    
    total = sum(float(item['price']) * item['quantity'] for item in cart_items) if cart_items else 0.0
    
    result = db.execute(
        "SELECT SUM(quantity) as total FROM cart WHERE session_id = ?",
        (session_id,)
    ).fetchone()
    cart_count = result["total"] if result["total"] else 0
    
    # Always return JSON for AJAX requests
    return jsonify({
        "success": True,
        "cart_items": [dict(item) for item in cart_items],
        "total": total,
        "cart_count": cart_count
    })

@app.route("/update-cart", methods=["POST"])
def update_cart():
    cart_id = request.form.get("cart_id")
    quantity = int(request.form.get("quantity", 1))

    session_id = get_session_id()
    db = get_db()

    if quantity > 0:
        db.execute("""
            UPDATE cart SET quantity = ?
            WHERE id = ? AND session_id = ?
        """, (quantity, cart_id, session_id))
    else:
        db.execute("DELETE FROM cart WHERE id = ? AND session_id = ?", (cart_id, session_id))

    db.commit()
    
    # Get updated cart data
    cart_items = db.execute("""
        SELECT c.id, c.dish_id, c.quantity, d.name, d.price, d.image
        FROM cart c
        JOIN dishes d ON c.dish_id = d.id
        WHERE c.session_id = ?
    """, (session_id,)).fetchall()
    
    total = sum(float(item['price']) * item['quantity'] for item in cart_items) if cart_items else 0.0
    
    result = db.execute(
        "SELECT SUM(quantity) as total FROM cart WHERE session_id = ?",
        (session_id,)
    ).fetchone()
    cart_count = result["total"] if result["total"] else 0
    
    # Always return JSON for AJAX requests
    return jsonify({
        "success": True,
        "cart_items": [dict(item) for item in cart_items],
        "total": total,
        "cart_count": cart_count
    })

@app.route("/cart-data")
def cart_data():
    session_id = get_session_id()
    db = get_db()

    cart_items = db.execute("""
        SELECT c.id, c.dish_id, c.quantity, d.name, d.price, d.image
        FROM cart c
        JOIN dishes d ON c.dish_id = d.id
        WHERE c.session_id = ?
    """, (session_id,)).fetchall()

    if not cart_items:
        return jsonify({"success": False, "cart_items": [], "total": 0, "cart_count": 0})

    total = sum(float(item['price']) * item['quantity'] for item in cart_items)
    
    result = db.execute(
        "SELECT SUM(quantity) as total FROM cart WHERE session_id = ?",
        (session_id,)
    ).fetchone()
    cart_count = result["total"] if result["total"] else 0

    return jsonify({
        "success": True,
        "cart_items": [dict(item) for item in cart_items],
        "total": total,
        "cart_count": cart_count
    })

# ---------------- CHECKOUT ----------------
@app.route("/checkout", methods=["GET", "POST"])
def checkout():
    session_id = get_session_id()
    db = get_db()

    cart_items = db.execute("""
        SELECT c.id, c.dish_id, c.quantity, d.name, d.price, d.image
        FROM cart c
        JOIN dishes d ON c.dish_id = d.id
        WHERE c.session_id = ?
    """, (session_id,)).fetchall()

    if not cart_items:
        return redirect(url_for("view_cart"))

    total = sum(float(item['price']) * item['quantity'] for item in cart_items)

    if request.method == "POST":
        customer_name = request.form.get("customer_name")
        phone = request.form.get("phone")
        address = request.form.get("address")
        number_of_people = int(request.form.get("number_of_people", 1))

        cur = db.cursor()
        cur.execute("""
            INSERT INTO orders (customer_name, phone, address, number_of_people, total_amount)
            VALUES (?, ?, ?, ?, ?)
        """, (customer_name, phone, address, number_of_people, total))
        order_id = cur.lastrowid

        for item in cart_items:
            db.execute("""
                INSERT INTO order_items (order_id, dish_id, dish_name, quantity, price)
                VALUES (?, ?, ?, ?, ?)
            """, (order_id, item['dish_id'], item['name'], item['quantity'], item['price']))

        db.execute("DELETE FROM cart WHERE session_id = ?", (session_id,))
        db.commit()

        return redirect(url_for("order_confirmation", order_id=order_id))

    return render_template("checkout.html", cart_items=cart_items, total=total)

@app.route("/order-confirmation/<int:order_id>")
def order_confirmation(order_id):
    db = get_db()
    order = db.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    items = db.execute("SELECT * FROM order_items WHERE order_id = ?", (order_id,)).fetchall()
    return render_template("order_confirmation.html", order=order, order_items=items)

# ---------------- ADMIN ORDER DETAIL (ADDED) ----------------
@app.route("/admin/order/<int:order_id>")
def admin_order_detail(order_id):
    if not session.get("admin"):
        return redirect(url_for("admin_login"))

    db = get_db()

    order = db.execute(
        "SELECT * FROM orders WHERE id = ?", (order_id,)
    ).fetchone()

    if not order:
        return "Order not found", 404

    order_items = db.execute(
        "SELECT * FROM order_items WHERE order_id = ?", (order_id,)
    ).fetchall()

    return render_template(
        "admin_order_detail.html",
        order=order,
        order_items=order_items,
        hide_navbar=True,
        hide_footer=True
    )

@app.route("/admin/order/update-status/<int:order_id>", methods=["POST"])
def update_order_status(order_id):
    if not session.get("admin"):
        return redirect(url_for("admin_login"))

    new_status = request.form.get("status")

    db = get_db()
    db.execute("""
        UPDATE orders SET status = ?
        WHERE id = ?
    """, (new_status, order_id))

    db.commit()

    return redirect(url_for("admin_order_detail", order_id=order_id))

# ---------------------- ADMIN ----------------------
@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    error = None
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"].strip()
        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
            session["admin"] = True
            return redirect(url_for("admin_dashboard"))
        else:
            error = "Invalid credentials"
    return render_template("admin_login.html", error=error, hide_navbar=True, hide_footer=True)

@app.route("/admin/dashboard")
def admin_dashboard():
    if not session.get("admin"):
        return redirect(url_for("admin_login"))

    db = get_db()
    dishes = db.execute("SELECT * FROM dishes ORDER BY id DESC").fetchall()
    orders = db.execute("SELECT * FROM orders ORDER BY created_at DESC").fetchall()
    return render_template("admin_dashboard.html", dishes=dishes, orders=orders, hide_navbar=True, hide_footer=True)

# ---------------- ADD DISH ----------------
@app.route("/admin/add-dish", methods=["GET", "POST"])
def add_dish():
    if not session.get("admin"):
        return redirect(url_for("admin_login"))

    if request.method == "POST":
        name = request.form.get("name")
        price = request.form.get("price")
        desc = request.form.get("description")
        category = request.form.get("category")
        status = request.form.get("status", "Available")
        servings = int(request.form.get("servings", 1))

        file = request.files.get("image")
        if not file or file.filename == "":
            return "No file selected"
        if not allowed_file(file.filename):
            return "Invalid file type"

        filename = secure_filename(file.filename)
        file.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))

        db = get_db()
        db.execute("""
            INSERT INTO dishes (name, price, description, image, category, status, servings)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (name, price, desc, filename, category, status, servings))
        db.commit()
        return redirect(url_for("admin_dashboard"))

    return render_template("add_dish.html", hide_navbar=True, hide_footer=True)

# ---------------- EDIT DISH ----------------
@app.route("/admin/edit/<int:id>", methods=["GET", "POST"])
def edit_dish(id):
    if not session.get("admin"):
        return redirect(url_for("admin_login"))

    db = get_db()
    dish = db.execute("SELECT * FROM dishes WHERE id = ?", (id,)).fetchone()
    if not dish:
        return "Dish not found"

    existing_servings = dish["servings"] if "servings" in dish.keys() else 1

    if request.method == "POST":
        name = request.form.get("name")
        price = request.form.get("price")
        category = request.form.get("category")
        status = request.form.get("status")
        desc = request.form.get("description", "")
        servings = int(request.form.get("servings", existing_servings))

        file = request.files.get("image")

        if file and file.filename != "":
            if allowed_file(file.filename):
                filename = secure_filename(file.filename)
                file.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))

                old_path = os.path.join(app.config["UPLOAD_FOLDER"], dish["image"]) if dish["image"] else None
                if old_path and os.path.exists(old_path):
                    os.remove(old_path)

                db.execute("""
                    UPDATE dishes
                    SET name=?, price=?, category=?, status=?, description=?, image=?, servings=?
                    WHERE id=?
                """, (name, price, category, status, desc, filename, servings, id))
            else:
                return "Invalid image"
        else:
            db.execute("""
                UPDATE dishes
                SET name=?, price=?, category=?, status=?, description=?, servings=?
                WHERE id=?
            """, (name, price, category, status, desc, servings, id))

        db.commit()
        return redirect(url_for("admin_dashboard"))

    return render_template("edit_dish.html", dish=dish, hide_navbar=True, hide_footer=True)

# ---------------- DELETE DISH ----------------
@app.route("/admin/delete/<int:id>")
def delete_dish(id):
    if not session.get("admin"):
        return redirect(url_for("admin_login"))

    db = get_db()
    dish = db.execute("SELECT image FROM dishes WHERE id = ?", (id,)).fetchone()
    if dish and dish["image"]:
        img_path = os.path.join(app.config["UPLOAD_FOLDER"], dish["image"])
        if os.path.exists(img_path):
            os.remove(img_path)

    db.execute("DELETE FROM dishes WHERE id = ?", (id,))
    db.commit()
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/logout")
def admin_logout():
    session.pop("admin", None)
    return redirect(url_for("admin_login"))

# ---------------- RUN ----------------
if __name__ == "__main__":
    if not os.path.exists(DATABASE):
        from create_db import init_db
        init_db(DATABASE)
    else:
        init_new_tables()

    update_db_columns()
    app.run(debug=True)

 #----Cart-----
@app.context_processor
def inject_cart_count():
    try:
        session_id = get_session_id()
        print("Session ID:", session_id) 
        db = get_db()
        result = db.execute(
            "SELECT SUM(quantity) as total FROM cart WHERE session_id = ?",
            (session_id,)
        ).fetchone()
        print("Cart Query Result:", result) 
        count = result["total"] if result["total"] else 0
        return dict(cart_count=count)
    except Exception as e:
        print("Cart Error:", e)
        return dict(cart_count=0)


@app.before_request
def load_cart_count():
    try:
        session_id = get_session_id()
        db = get_db()
        result = db.execute(
            "SELECT SUM(quantity) AS total FROM cart WHERE session_id = ?",
            (session_id,)
        ).fetchone()
        g.cart_count = result["total"] if result["total"] else 0
    except:
        g.cart_count = 0
