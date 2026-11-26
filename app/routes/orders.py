import io
from datetime import datetime

from flask import Blueprint, flash, redirect, render_template, request, send_file, url_for

import config
import db
from app.docs import build_order_docx, build_order_txt
from app.helpers import login_required, roles_required, current_user
from app.routes.catalog import db_error_message, s, fnum

try:
    from app.pdf import build_order_pdf
except ImportError:  # reportlab не установлен — кнопка PDF сообщит об этом
    build_order_pdf = None

bp = Blueprint('orders', __name__)


def calc_price(weight_kg, distance_km):
    return round(weight_kg * distance_km * config.TARIFF_PER_KG_KM + config.BASE_FEE, 2)


def next_order_number():
    year = datetime.now().year
    n = 1
    while True:
        candidate = f'TP-{year}-{n:04d}'
        exists = db.query_one('SELECT id FROM orders WHERE order_number = ?', (candidate,))
        if exists is None:
            return candidate
        n += 1


def add_history(order_id, status, comment, user_id):
    db.insert('INSERT INTO order_history (order_id, status, comment, user_id, created_at) VALUES (?,?,?,?,?)',
              (order_id, status, comment, user_id, db.now()))


def _client_profile(user_id):
    return db.query_one('SELECT * FROM clients WHERE user_id = ?', (user_id,))


def _driver_profile(user_id):
    return db.query_one('SELECT * FROM drivers WHERE user_id = ?', (user_id,))


def _coord(name, low, high):
    """Читает координату из формы; None, если она не заполнена или некорректна."""
    raw = s(name).replace(',', '.')
    if not raw:
        return None
    try:
        value = float(raw)
    except ValueError:
        return None
    return value if low <= value <= high else None


def _visible_order(item_id):
    user = current_user()
    sql = """
        SELECT o.*, c.name AS client_name, c.user_id AS client_user_id,
               d.full_name AS driver_name, d.user_id AS driver_user_id, v.plate_number
        FROM orders o
        JOIN clients c ON c.id = o.client_id
        LEFT JOIN drivers d ON d.id = o.driver_id
        LEFT JOIN vehicles v ON v.id = o.vehicle_id
        WHERE o.id = ?
    """
    item = db.query_one(sql, (item_id,))
    if item is None:
        return None
    if user['role'] == 'user' and item['client_user_id'] != user['id']:
        return None
    if user['role'] == 'driver' and item['driver_user_id'] != user['id']:
        return None
    return item


SORT_COLUMNS = {
    'created': 'o.created_at',
    'price': 'o.price',
}

# Порядок сортировки по статусу повторяет жизненный цикл заказа;
# значения передаются параметрами, что защищает от SQL-инъекций.
STATUS_CASE = ('CASE o.status WHEN ? THEN 1 WHEN ? THEN 2 WHEN ? THEN 3 WHEN ? THEN 4 '
               'ELSE 5 END')


def _sort_clause(sort, direction):
    """Белый список столбцов сортировки + направление."""
    if sort not in SORT_COLUMNS and sort != 'status':
        sort = 'created'
    direction = 'ASC' if direction == 'asc' else 'DESC'
    if sort == 'status':
        return STATUS_CASE, list(config.ORDER_STATUSES[:4]), sort, direction
    col = SORT_COLUMNS[sort]
    return f'{col} {direction}, o.id {direction}', [], sort, direction


@bp.route('/orders')
@login_required
def orders_list():
    user = current_user()
    role = user['role']
    q = request.args.get('q', '').strip()
    status = request.args.get('status', '').strip()
    if status not in config.ORDER_STATUSES:
        status = ''
    sort = request.args.get('sort', 'created').strip()
    direction = request.args.get('dir', 'desc').strip().lower()

    where, params = [], []
    if role == 'user':
        where.append('c.user_id = ?')
        params.append(user['id'])
    elif role == 'driver':
        where.append('d.user_id = ?')
        params.append(user['id'])
    if q:
        clause, like_params = db.like(['o.order_number', 'o.origin', 'o.destination', 'c.name'], q)
        where.append(f'({clause})')
        params += like_params
    if status:
        where.append('o.status = ?')
        params.append(status)

    # фильтры-справочники: свой набор для каждой роли
    if role == 'admin':
        client_id = request.args.get('client_id', type=int)
        driver_id = request.args.get('driver_id', type=int)
        if client_id:
            where.append('o.client_id = ?')
            params.append(client_id)
        if driver_id:
            where.append('o.driver_id = ?')
            params.append(driver_id)
    if role in ('admin', 'user'):
        product_id = request.args.get('product_id', type=int)
        if product_id:
            where.append('o.product_id = ?')
            params.append(product_id)
    warehouse_id = request.args.get('warehouse_id', type=int)
    if warehouse_id:
        where.append('o.warehouse_id = ?')
        params.append(warehouse_id)

    order_sql, order_params, sort, direction = _sort_clause(sort, direction)
    where_sql = ('WHERE ' + ' AND '.join(where)) if where else ''
    sql = f"""
        SELECT o.*, c.name AS client_name,
               d.full_name AS driver_name, v.plate_number,
               p.name AS product_name, w.name AS warehouse_name
        FROM orders o
        JOIN clients c ON c.id = o.client_id
        LEFT JOIN drivers d ON d.id = o.driver_id
        LEFT JOIN vehicles v ON v.id = o.vehicle_id
        LEFT JOIN products p ON p.id = o.product_id
        LEFT JOIN warehouses w ON w.id = o.warehouse_id
        {where_sql}
        ORDER BY {order_sql}
    """
    items = db.query(sql, params + order_params)

    filter_options = {}
    if role == 'admin':
        filter_options['clients'] = [{'value': c['id'], 'label': c['name']}
                                     for c in db.query('SELECT id, name FROM clients ORDER BY name')]
        filter_options['drivers'] = [{'value': d['id'], 'label': d['full_name']}
                                     for d in db.query('SELECT id, full_name FROM drivers ORDER BY full_name')]
    if role in ('admin', 'user'):
        filter_options['products'] = [{'value': p['id'], 'label': p['name']}
                                      for p in db.query('SELECT id, name FROM products ORDER BY name')]
    filter_options['warehouses'] = [{'value': w['id'], 'label': w['name']}
                                    for w in db.query('SELECT id, name FROM warehouses ORDER BY name')]

    titles = {'user': 'Мои заказы', 'driver': 'Мои рейсы'}
    return render_template(
        'orders_list.html', items=items, q=q, status=status,
        sort=sort, direction=direction,
        filters=filter_options,
        client_id=request.args.get('client_id', type=int) or 0,
        driver_id=request.args.get('driver_id', type=int) or 0,
        product_id=request.args.get('product_id', type=int) or 0,
        warehouse_id=warehouse_id or 0,
        order_statuses=config.ORDER_STATUSES,
        title=titles.get(role, 'Заказы на перевозку'))


@bp.route('/orders/add', methods=['GET', 'POST'])
@login_required
@roles_required('admin', 'user')
def orders_add():
    user = current_user()
    client_profile = _client_profile(user['id']) if user['role'] == 'user' else None
    if user['role'] == 'user' and client_profile is None:
        flash('Профиль клиента не найден. Обратитесь к администратору', 'error')
        return redirect(url_for('orders.orders_list'))

    if request.method == 'POST':
        client_id = client_profile['id'] if user['role'] == 'user' else request.form.get('client_id', type=int)
        origin, destination = s('origin'), s('destination')
        distance = fnum('distance_km')
        weight = fnum('weight_kg')
        product_id = request.form.get('product_id', type=int)
        warehouse_id = request.form.get('warehouse_id', type=int)
        comment = s('comment') or None
        dest_lat = _coord('dest_lat', -90, 90)
        dest_lng = _coord('dest_lng', -180, 180)

        if not client_id or not origin or not destination:
            flash('Заполните клиента, пункты отправления и назначения', 'error')
        elif distance <= 0 or weight <= 0:
            flash('Расстояние и вес должны быть больше нуля', 'error')
        else:
            order_number = next_order_number()
            price = calc_price(weight, distance)
            order_id = db.insert("""
                INSERT INTO orders (order_number, client_id, origin, destination, distance_km,
                                    weight_kg, price, status, product_id, warehouse_id, comment,
                                    dest_lat, dest_lng, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (order_number, client_id, origin, destination, distance, weight,
                  price, 'Ожидание', product_id, warehouse_id, comment,
                  dest_lat, dest_lng, db.now()))
            add_history(order_id, 'Ожидание', 'Заказ создан клиентом', user['id'])
            flash(f'Заказ {order_number} принят. Стоимость рассчитана автоматически: {price:,.0f} ₽', 'success')
            return redirect(url_for('orders.orders_list'))

    clients = [{'value': c['id'], 'label': c['name']}
               for c in db.query('SELECT id, name FROM clients ORDER BY name')]
    products = [{'value': p['id'], 'label': p['name']}
                for p in db.query('SELECT id, name FROM products ORDER BY name')]
    warehouses = db.query('SELECT id, name, latitude, longitude FROM warehouses ORDER BY name')
    return render_template('orders_form.html', item=None, title='Новый заказ',
                           clients=clients, products=products, warehouses=warehouses,
                           client_profile=client_profile,
                           road_factor=config.ROAD_FACTOR)


@bp.route('/orders/<int:item_id>/edit', methods=['GET', 'POST'])
@login_required
@roles_required('admin', 'user')
def orders_edit(item_id):
    user = current_user()
    item = _visible_order(item_id)
    if item is None:
        flash('Заказ не найден', 'error')
        return redirect(url_for('orders.orders_list'))
    if item['status'] != 'Ожидание':
        flash('Редактировать можно только заказы в статусе «Ожидание»', 'error')
        return redirect(url_for('orders.orders_list'))

    if request.method == 'POST':
        client_id = item['client_id'] if user['role'] == 'user' else request.form.get('client_id', type=int)
        origin, destination = s('origin'), s('destination')
        distance = fnum('distance_km')
        weight = fnum('weight_kg')
        product_id = request.form.get('product_id', type=int)
        warehouse_id = request.form.get('warehouse_id', type=int)
        comment = s('comment') or None
        dest_lat = _coord('dest_lat', -90, 90)
        dest_lng = _coord('dest_lng', -180, 180)

        if not client_id or not origin or not destination:
            flash('Заполните клиента, пункты отправления и назначения', 'error')
        elif distance <= 0 or weight <= 0:
            flash('Расстояние и вес должны быть больше нуля', 'error')
        else:
            price = calc_price(weight, distance)
            db.execute("""
                UPDATE orders SET client_id=?, origin=?, destination=?, distance_km=?,
                                  weight_kg=?, price=?, product_id=?, warehouse_id=?, comment=?,
                                  dest_lat=?, dest_lng=?, updated_at=?
                WHERE id=?
            """, (client_id, origin, destination, distance, weight, price,
                  product_id, warehouse_id, comment, dest_lat, dest_lng, db.now(), item_id))
            flash('Изменения сохранены', 'success')
            return redirect(url_for('orders.orders_list'))

    clients = [{'value': c['id'], 'label': c['name']}
               for c in db.query('SELECT id, name FROM clients ORDER BY name')]
    products = [{'value': p['id'], 'label': p['name']}
                for p in db.query('SELECT id, name FROM products ORDER BY name')]
    warehouses = db.query('SELECT id, name, latitude, longitude FROM warehouses ORDER BY name')
    return render_template('orders_form.html', item=item, title='Редактирование заказа',
                           clients=clients, products=products, warehouses=warehouses,
                           client_profile=_client_profile(user['id']) if user['role'] == 'user' else None,
                           road_factor=config.ROAD_FACTOR)


@bp.route('/orders/<int:item_id>/accept', methods=['GET', 'POST'])
@login_required
@roles_required('admin')
def orders_accept(item_id):
    item = db.query_one('SELECT * FROM orders WHERE id = ?', (item_id,))
    if item is None:
        flash('Заказ не найден', 'error')
        return redirect(url_for('orders.orders_list'))
    if item['status'] != 'Ожидание':
        flash('Принять можно только заказы в статусе «Ожидание»', 'error')
        return redirect(url_for('orders.orders_list'))

    if request.method == 'POST':
        driver_id = request.form.get('driver_id', type=int)
        vehicle_id = request.form.get('vehicle_id', type=int)
        if not driver_id or not vehicle_id:
            flash('Выберите водителя и транспортное средство', 'error')
        else:
            driver = db.query_one('SELECT * FROM drivers WHERE id = ?', (driver_id,))
            vehicle = db.query_one('SELECT * FROM vehicles WHERE id = ?', (vehicle_id,))
            if driver is None or vehicle is None:
                flash('Водитель или транспорт не найдены', 'error')
            elif weight_over_capacity(weight=item['weight_kg'], capacity=vehicle['capacity_kg']):
                flash(f'Вес груза {item["weight_kg"]:g} кг превышает грузоподъёмность '
                      f'{vehicle["plate_number"]} ({vehicle["capacity_kg"]:g} кг)', 'error')
            else:
                db.execute('UPDATE orders SET driver_id=?, vehicle_id=?, status=?, updated_at=? WHERE id=?',
                           (driver_id, vehicle_id, 'В пути', db.now(), item_id))
                db.execute('UPDATE drivers SET status = ? WHERE id = ?', ('В рейсе', driver_id))
                db.execute('UPDATE vehicles SET status = ? WHERE id = ?', ('В рейсе', vehicle_id))
                add_history(item_id, 'В пути', f'Заказ принят, назначен водитель: {driver["full_name"]}',
                            current_user()['id'])
                flash(f'Заказ {item["order_number"]} принят в работу', 'success')
                return redirect(url_for('orders.orders_list'))

    drivers = [{'value': d['id'], 'label': d['full_name']}
               for d in db.query("SELECT id, full_name FROM drivers WHERE status = 'Свободен' ORDER BY full_name")]
    vehicles = [{'value': v['id'], 'label': f"{v['plate_number']} — {v['model']} ({v['capacity_kg']:g} кг)"}
                for v in db.query("SELECT id, plate_number, model, capacity_kg FROM vehicles WHERE status = 'Свободен' ORDER BY plate_number")]
    order_info = db.query_one("""
        SELECT o.*, c.name AS client_name FROM orders o
        JOIN clients c ON c.id = o.client_id WHERE o.id = ?
    """, (item_id,))
    return render_template('orders_assign.html', item=order_info,
                           drivers=drivers, vehicles=vehicles)


def weight_over_capacity(weight, capacity):
    return weight > capacity


@bp.route('/orders/<int:item_id>/deliver', methods=['POST'])
@login_required
@roles_required('driver')
def orders_deliver(item_id):
    item = _visible_order(item_id)
    if item is None:
        flash('Заказ не найден', 'error')
        return redirect(url_for('orders.orders_list'))
    if item['status'] != 'В пути':
        flash('Отметить доставку можно только для заказов в статусе «В пути»', 'error')
        return redirect(url_for('orders.orders_list'))

    db.execute('UPDATE orders SET status=?, updated_at=? WHERE id=?', ('Доставлен', db.now(), item_id))
    if item['driver_id']:
        db.execute("UPDATE drivers SET status = ? WHERE id = ?", ('Свободен', item['driver_id']))
    if item['vehicle_id']:
        db.execute("UPDATE vehicles SET status = ? WHERE id = ?", ('Свободен', item['vehicle_id']))
    add_history(item_id, 'Доставлен', 'Водитель отметил доставку', current_user()['id'])
    flash(f'Заказ {item["order_number"]} доставлен. Ожидает получения клиентом', 'success')
    return redirect(url_for('orders.orders_list'))


@bp.route('/orders/<int:item_id>/complete', methods=['POST'])
@login_required
@roles_required('user')
def orders_complete(item_id):
    item = _visible_order(item_id)
    if item is None:
        flash('Заказ не найден', 'error')
        return redirect(url_for('orders.orders_list'))
    if item['status'] != 'Доставлен':
        flash('Получить можно только доставленный заказ', 'error')
        return redirect(url_for('orders.orders_list'))

    db.execute('UPDATE orders SET status=?, updated_at=? WHERE id=?', ('Завершён', db.now(), item_id))
    add_history(item_id, 'Завершён', 'Клиент получил груз', current_user()['id'])
    flash(f'Заказ {item["order_number"]} завершён. Спасибо, что пользуетесь нашими услугами!', 'success')
    return redirect(url_for('orders.orders_list'))


@bp.route('/orders/<int:item_id>/cancel', methods=['POST'])
@login_required
@roles_required('admin', 'user')
def orders_cancel(item_id):
    user = current_user()
    item = _visible_order(item_id)
    if item is None:
        flash('Заказ не найден', 'error')
        return redirect(url_for('orders.orders_list'))
    allowed_statuses = ('Ожидание', 'В пути') if user['role'] == 'admin' else ('Ожидание',)
    if item['status'] not in allowed_statuses:
        flash('Этот заказ уже нельзя отменить', 'error')
        return redirect(url_for('orders.orders_list'))

    db.execute('UPDATE orders SET status=?, updated_at=? WHERE id=?', ('Отменён', db.now(), item_id))
    if item['driver_id']:
        db.execute("UPDATE drivers SET status = ? WHERE id = ?", ('Свободен', item['driver_id']))
    if item['vehicle_id']:
        db.execute("UPDATE vehicles SET status = ? WHERE id = ?", ('Свободен', item['vehicle_id']))
    reason = 'Отменён администратором' if user['role'] == 'admin' else 'Отменён клиентом'
    add_history(item_id, 'Отменён', reason, user['id'])
    flash(f'Заказ {item["order_number"]} отменён', 'success')
    return redirect(url_for('orders.orders_list'))


@bp.route('/orders/<int:item_id>/delete', methods=['POST'])
@login_required
@roles_required('admin')
def orders_delete(item_id):
    item = db.query_one('SELECT * FROM orders WHERE id = ?', (item_id,))
    if item is None:
        flash('Заказ не найден', 'error')
        return redirect(url_for('orders.orders_list'))
    try:
        db.execute('DELETE FROM order_history WHERE order_id = ?', (item_id,))
        db.execute('DELETE FROM orders WHERE id = ?', (item_id,))
        flash(f'Заказ {item["order_number"]} удалён', 'success')
    except Exception as exc:
        flash(db_error_message(exc), 'error')
    return redirect(url_for('orders.orders_list'))


@bp.route('/orders/<int:item_id>')
@login_required
def orders_detail(item_id):
    item = _visible_order(item_id)
    if item is None:
        flash('Заказ не найден', 'error')
        return redirect(url_for('orders.orders_list'))
    history = db.query("""
        SELECT h.*, u.full_name AS user_name
        FROM order_history h
        LEFT JOIN users u ON u.id = h.user_id
        WHERE h.order_id = ?
        ORDER BY h.id
    """, (item_id,))

    # данные маршрута для карты: склад отгрузки (если известны координаты) и точка доставки
    route = None
    if item['dest_lat'] is not None:
        route = {'to_lat': float(item['dest_lat']), 'to_lng': float(item['dest_lng']),
                 'to_name': item['destination']}
        if item['warehouse_id']:
            wh = db.query_one('SELECT name, latitude, longitude FROM warehouses WHERE id = ?',
                              (item['warehouse_id'],))
            if wh and wh['latitude'] is not None:
                route['from_lat'] = float(wh['latitude'])
                route['from_lng'] = float(wh['longitude'])
                route['from_name'] = wh['name']
    return render_template('orders_detail.html', item=item, history=history, route=route)


def _export_payload(item_id):
    """Данные заказа для выходного документа."""
    return db.query_one("""
        SELECT o.*, c.name AS client_name, c.phone AS client_phone,
               d.full_name AS driver_name, d.phone AS driver_phone,
               v.plate_number, v.model,
               p.name AS product_name,
               w.name AS warehouse_name, w.address AS warehouse_address
        FROM orders o
        JOIN clients c ON c.id = o.client_id
        LEFT JOIN drivers d ON d.id = o.driver_id
        LEFT JOIN vehicles v ON v.id = o.vehicle_id
        LEFT JOIN products p ON p.id = o.product_id
        LEFT JOIN warehouses w ON w.id = o.warehouse_id
        WHERE o.id = ?
    """, (item_id,))


def _check_export_access(item_id):
    """Доступ к выгрузке: документ доступен тем, кому виден сам заказ.

    Возвращает (item, payload) или (None, None), если заказ не найден.
    """
    item = _visible_order(item_id)
    if item is None:
        flash('Заказ не найден', 'error')
        return None, None
    return item, _export_payload(item_id)


@bp.route('/orders/<int:item_id>/docx')
@login_required
def orders_docx(item_id):
    """Выходной документ к заказу: заказ-наряд в формате Word (docx)."""
    item, data = _check_export_access(item_id)
    if item is None:
        return redirect(url_for('orders.orders_detail', item_id=item_id))
    content = build_order_docx(data)
    filename = f'Заказ-наряд_{item["order_number"]}.docx'
    return send_file(io.BytesIO(content), as_attachment=True, download_name=filename,
                     mimetype='application/vnd.openxmlformats-officedocument.wordprocessingml.document')


@bp.route('/orders/<int:item_id>/pdf')
@login_required
def orders_pdf(item_id):
    """Тот же заказ-наряд в формате PDF (reportlab)."""
    if build_order_pdf is None:
        flash('Для выгрузки PDF установите пакет reportlab: pip install reportlab', 'error')
        return redirect(url_for('orders.orders_detail', item_id=item_id))
    item, data = _check_export_access(item_id)
    if item is None:
        return redirect(url_for('orders.orders_detail', item_id=item_id))
    try:
        content = build_order_pdf(data)
    except ValueError as exc:
        flash(f'Не удалось сформировать PDF: {exc}', 'error')
        return redirect(url_for('orders.orders_detail', item_id=item_id))
    filename = f'Заказ-наряд_{item["order_number"]}.pdf'
    return send_file(io.BytesIO(content), as_attachment=True, download_name=filename,
                     mimetype='application/pdf')


@bp.route('/orders/<int:item_id>/txt')
@login_required
def orders_txt(item_id):
    """Тот же заказ-наряд в текстовом формате (txt)."""
    item, data = _check_export_access(item_id)
    if item is None:
        return redirect(url_for('orders.orders_detail', item_id=item_id))
    content = build_order_txt(data)
    filename = f'Заказ-наряд_{item["order_number"]}.txt'
    return send_file(io.BytesIO(content.encode('utf-8')), as_attachment=True,
                     download_name=filename,
                     mimetype='text/plain; charset=utf-8')
