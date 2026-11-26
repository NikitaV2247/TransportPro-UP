from flask import Blueprint, render_template

import db
from app.helpers import login_required, current_user

bp = Blueprint('dashboard', __name__)

BANNER_TEXT = {
    'admin': ('Добро пожаловать, ', 'Все процессы транспортной компании — на одном экране'),
    'user': ('Добро пожаловать, ', 'Оформляйте заказы и следите за доставкой в реальном времени'),
    'driver': ('Добро пожаловать, ', 'Ваши рейсы и отметки о доставке — в одном окне'),
}


def _revenue_by_month(status):
    sql = """
        SELECT FORMAT(created_at, 'yyyy-MM') AS ym, SUM(price) AS revenue
        FROM orders WHERE status = ?
        GROUP BY FORMAT(created_at, 'yyyy-MM')
        ORDER BY ym
    """
    return db.query(sql, (status,))[-6:]


@bp.route('/')
@login_required
def index():
    user = current_user()

    if user['role'] == 'admin':
        return _admin_dashboard()
    if user['role'] == 'driver':
        return _driver_dashboard(user)
    return _user_dashboard(user)


def _admin_dashboard():
    totals = db.query_one("""
        SELECT
            COUNT(*) AS orders_total,
            SUM(CASE WHEN status = ? THEN 1 ELSE 0 END) AS orders_pending,
            SUM(CASE WHEN status = ? THEN 1 ELSE 0 END) AS orders_active,
            SUM(CASE WHEN status = ? THEN price ELSE 0 END) AS revenue
        FROM orders
    """, ('Ожидание', 'В пути', 'Завершён'))

    clients_count = db.query_one('SELECT COUNT(*) AS cnt FROM clients')['cnt']
    drivers_free = db.query_one("SELECT COUNT(*) AS cnt FROM drivers WHERE status = ?",
                                ('Свободен',))['cnt']

    by_status = db.query('SELECT status, COUNT(*) AS cnt FROM orders GROUP BY status')

    pending_sql = """
        SELECT o.id, o.order_number, c.name AS client_name, o.origin, o.destination,
               o.weight_kg, o.price, o.created_at
        FROM orders o
        JOIN clients c ON c.id = o.client_id
        WHERE o.status = ?
        ORDER BY o.id DESC
    """
    pending_orders = db.query(db.limit(pending_sql, 6), ('Ожидание',))

    recent_sql = """
        SELECT o.order_number, c.name AS client_name, o.origin, o.destination,
               o.status, o.price, o.created_at
        FROM orders o
        JOIN clients c ON c.id = o.client_id
        ORDER BY o.id DESC
    """
    recent_orders = db.query(db.limit(recent_sql, 6))

    months = _revenue_by_month('Завершён')
    max_revenue = max((m['revenue'] or 0) for m in months) if months else 0
    revenue_total = totals['revenue'] or 0
    max_status = max((s['cnt'] for s in by_status), default=0)

    return render_template(
        'dashboard.html',
        role='admin',
        banner=BANNER_TEXT['admin'],
        totals=totals,
        clients_count=clients_count,
        drivers_free=drivers_free,
        by_status=by_status,
        pending_orders=pending_orders,
        recent_orders=recent_orders,
        months=months,
        max_revenue=max_revenue,
        revenue_total=revenue_total,
        max_status=max_status,
    )


def _user_dashboard(user):
    client = db.query_one('SELECT * FROM clients WHERE user_id = ?', (user['id'],))
    if client is None:
        totals = {'orders_total': 0, 'pending': 0, 'active': 0, 'done': 0}
        by_status, recent_orders, months = [], [], []
        max_status = max_revenue = 0
    else:
        totals = db.query_one("""
            SELECT
                COUNT(*) AS orders_total,
                SUM(CASE WHEN status = ? THEN 1 ELSE 0 END) AS pending,
                SUM(CASE WHEN status IN (?, ?) THEN 1 ELSE 0 END) AS active,
                SUM(CASE WHEN status = ? THEN 1 ELSE 0 END) AS done
            FROM orders WHERE client_id = ?
        """, ('Ожидание', 'В пути', 'Доставлен', 'Завершён', client['id']))
        by_status = db.query('SELECT status, COUNT(*) AS cnt FROM orders WHERE client_id = ? GROUP BY status',
                             (client['id'],))
        recent_sql = """
            SELECT o.order_number, o.origin, o.destination, o.status, o.price, o.created_at, o.id
            FROM orders o WHERE o.client_id = ?
            ORDER BY o.id DESC
        """
        recent_orders = db.query(db.limit(recent_sql, 6), (client['id'],))
        months = db.query("""
            SELECT FORMAT(created_at, 'yyyy-MM') AS ym, SUM(price) AS revenue
            FROM orders WHERE status = ? AND client_id = ?
            GROUP BY FORMAT(created_at, 'yyyy-MM') ORDER BY ym
        """, ('Завершён', client['id']))[-6:]
        max_status = max((s['cnt'] for s in by_status), default=0)
        max_revenue = max((m['revenue'] or 0) for m in months) if months else 0

    return render_template(
        'dashboard.html',
        role='user',
        banner=BANNER_TEXT['user'],
        client=client,
        totals=totals,
        by_status=by_status,
        recent_orders=recent_orders,
        months=months,
        max_status=max_status,
        max_revenue=max_revenue,
    )


def _driver_dashboard(user):
    driver = db.query_one('SELECT * FROM drivers WHERE user_id = ?', (user['id'],))
    if driver is None:
        totals = {'rides_total': 0, 'active': 0, 'delivered': 0, 'done': 0}
        by_status, active_rides = [], []
    else:
        totals = db.query_one("""
            SELECT
                COUNT(*) AS rides_total,
                SUM(CASE WHEN status = ? THEN 1 ELSE 0 END) AS active,
                SUM(CASE WHEN status = ? THEN 1 ELSE 0 END) AS delivered,
                SUM(CASE WHEN status = ? THEN 1 ELSE 0 END) AS done
            FROM orders WHERE driver_id = ?
        """, ('В пути', 'Доставлен', 'Завершён', driver['id']))
        by_status = db.query('SELECT status, COUNT(*) AS cnt FROM orders WHERE driver_id = ? GROUP BY status',
                             (driver['id'],))
        active_rides = db.query("""
            SELECT o.id, o.order_number, c.name AS client_name, o.origin, o.destination,
                   o.distance_km, o.weight_kg, o.status, o.comment
            FROM orders o
            JOIN clients c ON c.id = o.client_id
            WHERE o.driver_id = ? AND o.status IN (?, ?)
            ORDER BY o.id DESC
        """, (driver['id'], 'В пути', 'Доставлен'))

    return render_template(
        'dashboard.html',
        role='driver',
        banner=BANNER_TEXT['driver'],
        driver=driver,
        totals=totals,
        by_status=by_status,
        active_rides=active_rides,
        max_status=max((s['cnt'] for s in by_status), default=0),
    )
