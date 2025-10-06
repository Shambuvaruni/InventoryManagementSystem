import uuid
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy

app = Flask(__name__)
app.secret_key = "dev-secret-key"  # Change in production

# ---------- SQLite CONFIG ----------
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///inventory.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# ---------- MODELS ----------
class Product(db.Model):
    product_id = db.Column(db.String(50), primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)

class Location(db.Model):
    location_id = db.Column(db.String(50), primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    address = db.Column(db.Text)

class ProductMovement(db.Model):
    movement_id = db.Column(db.String(50), primary_key=True)
    timestamp = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    from_location = db.Column(db.String(50), db.ForeignKey('location.location_id'))
    to_location = db.Column(db.String(50), db.ForeignKey('location.location_id'))
    product_id = db.Column(db.String(50), db.ForeignKey('product.product_id'), nullable=False)
    qty = db.Column(db.Integer, nullable=False)

# ---------- UTILITY ----------
def generate_id(prefix="ID"):
    return f"{prefix}-{uuid.uuid4().hex[:8]}"

# ---------- ROUTES ----------
@app.route("/")
def index():
    return redirect(url_for("product_list"))

# -------- PRODUCTS --------
@app.route("/products")
def product_list():
    products = Product.query.order_by(Product.name).all()
    return render_template("products.html", products=products)

@app.route("/products/add", methods=["GET", "POST"])
def product_add():
    if request.method == "POST":
        pid = request.form.get("product_id").strip() or generate_id("P")
        name = request.form.get("name").strip()
        desc = request.form.get("description").strip()
        if not name:
            flash("Product name is required", "danger")
            return redirect(url_for("product_add"))

        if Product.query.get(pid):
            flash("Product ID already exists", "danger")
        else:
            new_product = Product(product_id=pid, name=name, description=desc)
            db.session.add(new_product)
            db.session.commit()
            flash("Product added", "success")
        return redirect(url_for("product_list"))
    return render_template("product_form.html", product=None)

@app.route("/products/edit/<product_id>", methods=["GET", "POST"])
def product_edit(product_id):
    product = Product.query.get_or_404(product_id)
    if request.method == "POST":
        name = request.form.get("name").strip()
        desc = request.form.get("description").strip()
        if not name:
            flash("Name required", "danger")
            return redirect(url_for("product_edit", product_id=product_id))
        product.name = name
        product.description = desc
        db.session.commit()
        flash("Product updated", "success")
        return redirect(url_for("product_list"))
    return render_template("product_form.html", product=product)

@app.route("/products/view/<product_id>")
def product_view(product_id):
    product = Product.query.get_or_404(product_id)
    movements = ProductMovement.query.filter_by(product_id=product_id).order_by(ProductMovement.timestamp.desc()).all()
    return render_template("product_view.html", product=product, movements=movements)

@app.route("/products/delete/<product_id>", methods=["POST"])
def product_delete(product_id):
    product = Product.query.get_or_404(product_id)
    db.session.delete(product)
    db.session.commit()
    flash("Product deleted", "success")
    return redirect(url_for("product_list"))

# -------- LOCATIONS --------
@app.route("/locations")
def location_list():
    locations = Location.query.order_by(Location.name).all()
    return render_template("locations.html", locations=locations)

@app.route("/locations/add", methods=["GET", "POST"])
def location_add():
    if request.method == "POST":
        lid = request.form.get("location_id").strip() or generate_id("L")
        name = request.form.get("name").strip()
        addr = request.form.get("address").strip()
        if not name:
            flash("Location name is required", "danger")
            return redirect(url_for("location_add"))

        if Location.query.get(lid):
            flash("Location ID already exists", "danger")
        else:
            new_loc = Location(location_id=lid, name=name, address=addr)
            db.session.add(new_loc)
            db.session.commit()
            flash("Location added", "success")
        return redirect(url_for("location_list"))
    return render_template("location_form.html", location=None)

# -------- MOVEMENTS --------
@app.route("/movements")
def movement_list():
    movements = ProductMovement.query.order_by(ProductMovement.timestamp.desc()).all()
    return render_template("movements.html", movements=movements)

@app.route("/movements/add", methods=["GET", "POST"])
def movement_add():
    products = Product.query.order_by(Product.name).all()
    locations = Location.query.order_by(Location.name).all()

    if request.method == "POST":
        mid = request.form.get("movement_id").strip() or generate_id("M")
        timestamp = request.form.get("timestamp").strip() or datetime.utcnow()
        from_loc = request.form.get("from_location") or None
        to_loc = request.form.get("to_location") or None
        product_id = request.form.get("product_id")
        qty = int(request.form.get("qty") or 0)
        if not product_id or qty <= 0:
            flash("Product and positive qty required", "danger")
            return redirect(url_for("movement_add"))

        movement = ProductMovement(
            movement_id=mid,
            timestamp=timestamp,
            from_location=from_loc,
            to_location=to_loc,
            product_id=product_id,
            qty=qty
        )
        db.session.add(movement)
        db.session.commit()
        flash("Movement recorded", "success")
        return redirect(url_for("movement_list"))

    return render_template("movement_form.html", products=products, locations=locations, movement=None)

# -------- REPORT --------
@app.route("/report")
def report():
    rows = []
    products = Product.query.all()
    locations = Location.query.all()
    for p in products:
        for l in locations:
            in_qty = sum(m.qty for m in ProductMovement.query.filter_by(product_id=p.product_id, to_location=l.location_id))
            out_qty = sum(m.qty for m in ProductMovement.query.filter_by(product_id=p.product_id, from_location=l.location_id))
            qty = in_qty - out_qty
            if qty != 0:
                rows.append({
                    "product_id": p.product_id,
                    "product_name": p.name,
                    "location_id": l.location_id,
                    "location_name": l.name,
                    "qty": qty
                })
    return render_template("report.html", rows=rows)

# -------- MAIN --------
if __name__ == "__main__":
    with app.app_context():
        db.create_all()
        print("Database created at:", app.config['SQLALCHEMY_DATABASE_URI'])
    app.run(debug=True)

