from flask import Flask, render_template, request
import mysql.connector
from config import DB_CONFIG

app = Flask(__name__)

def get_db_connection():
    conn = mysql.connector.connect(**DB_CONFIG)
    return conn

@app.route('/')
def index():
    page = request.args.get('page', 1, type=int)
    per_page = 20
    search_query = request.args.get('q', '').strip()

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    subquery = """
        SELECT o1.image_local
        FROM offers o1
        WHERE o1.product_id = p.product_id
        ORDER BY o1.price_new
        LIMIT 1
    """

    base_sql = f"""
        SELECT p.product_id, p.name, p.brand, p.model,
               MIN(o.price_new) as min_price,
               ({subquery}) as image_local
        FROM products p
        LEFT JOIN offers o ON p.product_id = o.product_id
    """
    where_clause = ""
    params = []
    if search_query:
        where_clause = " WHERE p.name LIKE %s"
        params = [f'%{search_query}%']

    group_by = " GROUP BY p.product_id"
    order_by = " ORDER BY min_price"

    count_sql = f"SELECT COUNT(DISTINCT p.product_id) as total FROM products p {where_clause}"
    cursor.execute(count_sql, params)
    total = cursor.fetchone()['total']

    offset = (page - 1) * per_page
    sql = base_sql + where_clause + group_by + order_by + " LIMIT %s OFFSET %s"
    cursor.execute(sql, params + [per_page, offset])
    products = cursor.fetchall()

    cursor.close()
    conn.close()

    total_pages = (total + per_page - 1) // per_page

    return render_template(
        'index.html',
        products=products,
        page=page,
        total_pages=total_pages,
        search_query=search_query
    )

@app.route('/product/<int:product_id>')
def product(product_id):
    """Детальная страница товара со всеми предложениями."""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT product_id, name, brand, model, category
        FROM products
        WHERE product_id = %s
    """, (product_id,))
    product = cursor.fetchone()
    if not product:
        return "Товар не найден", 404

    cursor.execute("""
        SELECT source, price_new, price_old, availability, sizes, url, image_local
        FROM offers
        WHERE product_id = %s
        ORDER BY price_new
    """, (product_id,))
    offers = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template('product.html', product=product, offers=offers)

if __name__ == '__main__':
    app.run(debug=True)