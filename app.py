import os
from flask import Flask, render_template, request, redirect
import pymysql

app = Flask(__name__)

def db():
    return pymysql.connect(
        host=os.environ.get('DB_HOST', 'localhost'),
        port=int(os.environ.get('DB_PORT', 3306)),
        user=os.environ.get('DB_USER', 'root'),
        password=os.environ.get('DB_PASSWORD', ''),
        database=os.environ.get('DB_NAME', 'pharmacy_db'),
        cursorclass=pymysql.cursors.DictCursor
    )

def query(sql, params=(), fetch=None, commit=False):
    conn = db()
    cur = conn.cursor()
    cur.execute(sql, params)
    res = cur.fetchone() if fetch == 'one' else cur.fetchall() if fetch == 'all' else None
    if commit:
        conn.commit()
    conn.close()
    return res

@app.route('/')
def dashboard():
    return render_template(
        'dashboard.html',
        med_count=query("SELECT COUNT(*) c FROM medicines", fetch='one')['c'],
        cust_count=query("SELECT COUNT(*) c FROM customers", fetch='one')['c'],
        supp_count=query("SELECT COUNT(*) c FROM suppliers", fetch='one')['c'],
        sales_total=query("SELECT SUM(amount) s FROM sales", fetch='one')['s'] or 0,
    )

@app.route('/medicines', methods=['GET', 'POST'])
def medicines():
    if request.method == 'POST':
        f = request.form
        query("INSERT INTO medicines (name, category, price, qty) VALUES (%s, %s, %s, %s)",
              (f['name'].strip(), f['category'].strip(), f['price'], f['qty']), commit=True)
        return redirect('/medicines')
    return render_template('medicines.html', meds=query("SELECT * FROM medicines", fetch='all'))

@app.route('/delete_medicine/<int:med_id>')
def delete_medicine(med_id):
    query("DELETE FROM medicines WHERE id = %s", (med_id,), commit=True)
    return redirect('/medicines')

@app.route('/customers', methods=['GET', 'POST'])
def customers():
    if request.method == 'POST':
        f = request.form
        query("INSERT INTO customers (name, phone, address) VALUES (%s, %s, %s)",
              (f['name'].strip(), f['phone'].strip(), f['address'].strip()), commit=True)
        return redirect('/customers')
    return render_template('customers.html', customers=query("SELECT * FROM customers", fetch='all'))

@app.route('/suppliers', methods=['GET', 'POST'])
def suppliers():
    if request.method == 'POST':
        f = request.form
        query("INSERT INTO suppliers (name, company, phone) VALUES (%s, %s, %s)",
              (f['name'].strip(), f['company'].strip(), f['phone'].strip()), commit=True)
        return redirect('/suppliers')
    return render_template('suppliers.html', suppliers=query("SELECT * FROM suppliers", fetch='all'))

@app.route('/purchase', methods=['GET', 'POST'])
def purchase():
    if request.method == 'POST':
        f = request.form
        med_name = f['medicine_name'].strip()
        supp_name = f['supplier_name'].strip()
        qty = int(f['qty'])
        cost = float(f['cost'])

        existing = query(
            "SELECT id FROM purchases WHERE medicine_name = %s AND supplier_name = %s",
            (med_name, supp_name), fetch='one'
        )
        if existing:
            query(
                "UPDATE purchases SET qty = qty + %s, cost = cost + %s WHERE id = %s",
                (qty, cost, existing['id']), commit=True
            )
        else:
            query(
                "INSERT INTO purchases (medicine_name, supplier_name, qty, cost) VALUES (%s, %s, %s, %s)",
                (med_name, supp_name, qty, cost), commit=True
            )

        query("UPDATE medicines SET qty = qty + %s WHERE name = %s", (qty, med_name), commit=True)
        return redirect('/purchase')

    med_rows = query("SELECT name FROM medicines", fetch='all') or []
    purch_rows = query("SELECT * FROM purchases", fetch='all') or []
    med_names = sorted({r['name'].strip() for r in med_rows if r.get('name')} |
                       {r['medicine_name'].strip() for r in purch_rows if r.get('medicine_name')})
    return render_template('purchase.html', purchases=purch_rows, med_names=med_names)

@app.route('/delete_purchase/<int:purchase_id>')
def delete_purchase(purchase_id):
    query("DELETE FROM purchases WHERE id = %s", (purchase_id,), commit=True)
    return redirect('/purchase')

@app.route('/sales', methods=['GET', 'POST'])
def sales():
    meds = query("SELECT * FROM medicines", fetch='all') or []
    price_map = {m['name'].strip(): float(m['price'] or 0) for m in meds if m.get('name')}

    if request.method == 'POST':
        f = request.form
        names = f.getlist('medicine_name[]') or f.getlist('medicine_name')
        qtys = f.getlist('qty[]') or f.getlist('qty')

        items = []
        total_qty = 0
        total_amt = 0.0

        for m_name, q_val in zip(names, qtys):
            n = (m_name or '').strip()
            if not n:
                continue
            q = max(1, int(q_val or 1))
            items.append((n, q))
            total_qty += q
            total_amt += price_map.get(n, 0.0) * q

        med_text = ", ".join(f"{n} ({q})" for n, q in items)
        amount = round(total_amt, 2) if total_amt > 0 else float(f.get('amount') or 0)

        query(
            "INSERT INTO sales (bill_no, customer_name, medicine_name, qty, amount, date) VALUES (%s, %s, %s, %s, %s, %s)",
            (f['bill_no'].strip(), f['customer_name'].strip(), med_text, total_qty, amount, f['date']),
            commit=True
        )
        for n, q in items:
            query("UPDATE medicines SET qty = GREATEST(qty - %s, 0) WHERE name = %s", (q, n), commit=True)

        return redirect('/sales')

    return render_template('sales.html', sales=query("SELECT * FROM sales", fetch='all'), meds=meds)

@app.route('/inventory')
def inventory():
    return render_template('inventory.html', meds=query("SELECT * FROM medicines", fetch='all'))

@app.route('/reports')
def reports():
    return render_template('reports.html', sales=query("SELECT * FROM sales", fetch='all'))

@app.route('/profile')
def profile():
    return render_template('profile.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    return redirect('/') if request.method == 'POST' else render_template('login.html')

if __name__ == '__main__':
    app.run(debug=True)
