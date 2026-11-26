from flask import Blueprint, flash, redirect, render_template, url_for

import db
from app.helpers import login_required, current_user

bp = Blueprint('profile', __name__)


@bp.route('/profile')
@login_required
def index():
    user = current_user()
    client = driver = None
    stats = None

    if user['role'] == 'user':
        client = db.query_one('SELECT * FROM clients WHERE user_id = ?', (user['id'],))
        if client:
            stats = db.query_one("""
                SELECT COUNT(*) AS orders_total,
                       SUM(CASE WHEN status = ? THEN 1 ELSE 0 END) AS pending,
                       SUM(CASE WHEN status IN (?, ?) THEN 1 ELSE 0 END) AS active,
                       SUM(CASE WHEN status = ? THEN 1 ELSE 0 END) AS done
                FROM orders WHERE client_id = ?
            """, ('Ожидание', 'В пути', 'Доставлен', 'Завершён', client['id']))
        else:
            flash('Профиль клиента не найден. Обратитесь к администратору', 'error')
    elif user['role'] == 'driver':
        driver = db.query_one("""
            SELECT d.*, v.plate_number, v.model
            FROM drivers d
            LEFT JOIN vehicles v ON v.id = d.vehicle_id
            WHERE d.user_id = ?
        """, (user['id'],))
        if driver:
            stats = db.query_one("""
                SELECT COUNT(*) AS rides_total,
                       SUM(CASE WHEN status = ? THEN 1 ELSE 0 END) AS active,
                       SUM(CASE WHEN status = ? THEN 1 ELSE 0 END) AS delivered,
                       SUM(CASE WHEN status = ? THEN 1 ELSE 0 END) AS done
                FROM orders WHERE driver_id = ?
            """, ('В пути', 'Доставлен', 'Завершён', driver['id']))
        else:
            flash('Профиль водителя не найден. Обратитесь к администратору', 'error')

    return render_template('profile.html', client=client, driver=driver, stats=stats)
