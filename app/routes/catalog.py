from flask import Blueprint, flash, redirect, render_template, request, url_for

from werkzeug.security import generate_password_hash

import db
from app.helpers import login_required, roles_required

bp = Blueprint('catalog', __name__)


def db_error_message(exc):
    text = str(exc)
    low = text.lower()
    if 'foreign key' in low or 'reference' in low:
        return 'Операция невозможна: есть связанные записи в других таблицах'
    if 'unique' in low or 'duplicate' in low:
        return 'Запись с таким значением уже существует'
    if 'not null' in low:
        return 'Заполните все обязательные поля'
    if 'constraint' in low:
        return 'Операция нарушает ограничения базы данных'
    return 'Ошибка базы данных: ' + text[:200]


def s(name):
    return request.form.get(name, '').strip()


def fnum(name, default=0.0):
    try:
        return float(request.form.get(name, '').replace(',', '.'))
    except ValueError:
        return default



@bp.route('/clients')
@login_required
@roles_required('admin')
def clients_list():
    q = request.args.get('q', '').strip()
    sql, params = 'SELECT * FROM clients', []
    if q:
        clause, params = db.like(['name', 'contact_person', 'phone', 'email', 'address'], q)
        sql += f' WHERE ({clause})'
    sql += ' ORDER BY id'
    return render_template('clients_list.html', items=db.query(sql, params), q=q)


def _client_data():
    return (s('name'), s('contact_person'), s('phone'), s('email'), s('address'))


@bp.route('/clients/add', methods=['GET', 'POST'])
@login_required
@roles_required('admin')
def clients_add():
    if request.method == 'POST':
        data = _client_data()
        if not data[0]:
            flash('Укажите наименование клиента', 'error')
        else:
            try:
                db.insert('INSERT INTO clients (name, contact_person, phone, email, address, created_at) VALUES (?,?,?,?,?,?)',
                          data + (db.now(),))
                flash('Клиент добавлен', 'success')
                return redirect(url_for('catalog.clients_list'))
            except Exception as exc:
                flash(db_error_message(exc), 'error')
    return render_template('clients_form.html', item=None, title='Новый клиент')


@bp.route('/clients/<int:item_id>/edit', methods=['GET', 'POST'])
@login_required
@roles_required('admin')
def clients_edit(item_id):
    item = db.query_one('SELECT * FROM clients WHERE id = ?', (item_id,))
    if item is None:
        flash('Клиент не найден', 'error')
        return redirect(url_for('catalog.clients_list'))
    if request.method == 'POST':
        data = _client_data()
        if not data[0]:
            flash('Укажите наименование клиента', 'error')
        else:
            db.execute('UPDATE clients SET name=?, contact_person=?, phone=?, email=?, address=? WHERE id=?',
                       data + (item_id,))
            flash('Изменения сохранены', 'success')
            return redirect(url_for('catalog.clients_list'))
    return render_template('clients_form.html', item=item, title='Редактирование клиента')


@bp.route('/clients/<int:item_id>/delete', methods=['POST'])
@login_required
@roles_required('admin')
def clients_delete(item_id):
    try:
        db.execute('DELETE FROM clients WHERE id = ?', (item_id,))
        flash('Клиент удалён', 'success')
    except Exception as exc:
        flash(db_error_message(exc), 'error')
    return redirect(url_for('catalog.clients_list'))



@bp.route('/drivers')
@login_required
@roles_required('admin')
def drivers_list():
    q = request.args.get('q', '').strip()
    sql, params = 'SELECT d.*, u.username AS login FROM drivers d LEFT JOIN users u ON u.id = d.user_id', []
    if q:
        clause, params = db.like(['d.full_name', 'd.license_number', 'd.phone', 'd.status', 'u.username'], q)
        sql += f' WHERE ({clause})'
    sql += ' ORDER BY d.id'
    return render_template('drivers_list.html', items=db.query(sql, params), q=q)


def _driver_data():
    return (s('full_name'), s('license_number'), s('phone'), s('status') or 'Свободен')


@bp.route('/drivers/add', methods=['GET', 'POST'])
@login_required
@roles_required('admin')
def drivers_add():
    if request.method == 'POST':
        data = _driver_data()
        if not data[0] or not data[1]:
            flash('Укажите ФИО и номер водительского удостоверения', 'error')
        else:
            try:
                db.insert('INSERT INTO drivers (full_name, license_number, phone, status) VALUES (?,?,?,?)', data)
                flash('Водитель добавлен', 'success')
                return redirect(url_for('catalog.drivers_list'))
            except Exception as exc:
                flash(db_error_message(exc), 'error')
    return render_template('drivers_form.html', item=None, title='Новый водитель')


@bp.route('/drivers/<int:item_id>/edit', methods=['GET', 'POST'])
@login_required
@roles_required('admin')
def drivers_edit(item_id):
    item = db.query_one('SELECT * FROM drivers WHERE id = ?', (item_id,))
    if item is None:
        flash('Водитель не найден', 'error')
        return redirect(url_for('catalog.drivers_list'))
    if request.method == 'POST':
        data = _driver_data()
        if not data[0] or not data[1]:
            flash('Укажите ФИО и номер водительского удостоверения', 'error')
        else:
            try:
                db.execute('UPDATE drivers SET full_name=?, license_number=?, phone=?, status=? WHERE id=?',
                           data + (item_id,))
                flash('Изменения сохранены', 'success')
                return redirect(url_for('catalog.drivers_list'))
            except Exception as exc:
                flash(db_error_message(exc), 'error')
    return render_template('drivers_form.html', item=item, title='Редактирование водителя')


@bp.route('/drivers/<int:item_id>/delete', methods=['POST'])
@login_required
@roles_required('admin')
def drivers_delete(item_id):
    try:
        db.execute('DELETE FROM drivers WHERE id = ?', (item_id,))
        flash('Водитель удалён', 'success')
    except Exception as exc:
        flash(db_error_message(exc), 'error')
    return redirect(url_for('catalog.drivers_list'))



@bp.route('/vehicles')
@login_required
@roles_required('admin')
def vehicles_list():
    q = request.args.get('q', '').strip()
    sql, params = 'SELECT * FROM vehicles', []
    if q:
        clause, params = db.like(['plate_number', 'model', 'status'], q)
        sql += f' WHERE ({clause})'
    sql += ' ORDER BY id'
    return render_template('vehicles_list.html', items=db.query(sql, params), q=q)


def _vehicle_data():
    return (s('plate_number'), s('model'), fnum('capacity_kg'), s('status') or 'Свободен')


@bp.route('/vehicles/add', methods=['GET', 'POST'])
@login_required
@roles_required('admin')
def vehicles_add():
    if request.method == 'POST':
        data = _vehicle_data()
        if not data[0] or not data[1]:
            flash('Укажите госномер и модель ТС', 'error')
        else:
            try:
                db.insert('INSERT INTO vehicles (plate_number, model, capacity_kg, status) VALUES (?,?,?,?)', data)
                flash('Транспортное средство добавлено', 'success')
                return redirect(url_for('catalog.vehicles_list'))
            except Exception as exc:
                flash(db_error_message(exc), 'error')
    return render_template('vehicles_form.html', item=None, title='Новое транспортное средство')


@bp.route('/vehicles/<int:item_id>/edit', methods=['GET', 'POST'])
@login_required
@roles_required('admin')
def vehicles_edit(item_id):
    item = db.query_one('SELECT * FROM vehicles WHERE id = ?', (item_id,))
    if item is None:
        flash('Транспортное средство не найдено', 'error')
        return redirect(url_for('catalog.vehicles_list'))
    if request.method == 'POST':
        data = _vehicle_data()
        if not data[0] or not data[1]:
            flash('Укажите госномер и модель ТС', 'error')
        else:
            try:
                db.execute('UPDATE vehicles SET plate_number=?, model=?, capacity_kg=?, status=? WHERE id=?',
                           data + (item_id,))
                flash('Изменения сохранены', 'success')
                return redirect(url_for('catalog.vehicles_list'))
            except Exception as exc:
                flash(db_error_message(exc), 'error')
    return render_template('vehicles_form.html', item=item, title='Редактирование ТС')


@bp.route('/vehicles/<int:item_id>/delete', methods=['POST'])
@login_required
@roles_required('admin')
def vehicles_delete(item_id):
    try:
        db.execute('DELETE FROM vehicles WHERE id = ?', (item_id,))
        flash('Транспортное средство удалено', 'success')
    except Exception as exc:
        flash(db_error_message(exc), 'error')
    return redirect(url_for('catalog.vehicles_list'))



@bp.route('/warehouses')
@login_required
@roles_required('admin')
def warehouses_list():
    q = request.args.get('q', '').strip()
    sql, params = 'SELECT * FROM warehouses', []
    if q:
        clause, params = db.like(['name', 'address'], q)
        sql += f' WHERE ({clause})'
    sql += ' ORDER BY id'
    return render_template('warehouses_list.html', items=db.query(sql, params), q=q)


def _warehouse_data():
    def coord(name, low, high):
        raw = s(name).replace(',', '.')
        if not raw:
            return None
        try:
            value = float(raw)
        except ValueError:
            return None
        return value if low <= value <= high else None
    return (s('name'), s('address'), coord('latitude', -90, 90), coord('longitude', -180, 180))


@bp.route('/warehouses/add', methods=['GET', 'POST'])
@login_required
@roles_required('admin')
def warehouses_add():
    if request.method == 'POST':
        data = _warehouse_data()
        if not data[0]:
            flash('Укажите название склада', 'error')
        else:
            db.insert('INSERT INTO warehouses (name, address, latitude, longitude) VALUES (?,?,?,?)', data)
            flash('Склад добавлен', 'success')
            return redirect(url_for('catalog.warehouses_list'))
    return render_template('warehouses_form.html', item=None, title='Новый склад')


@bp.route('/warehouses/<int:item_id>/edit', methods=['GET', 'POST'])
@login_required
@roles_required('admin')
def warehouses_edit(item_id):
    item = db.query_one('SELECT * FROM warehouses WHERE id = ?', (item_id,))
    if item is None:
        flash('Склад не найден', 'error')
        return redirect(url_for('catalog.warehouses_list'))
    if request.method == 'POST':
        data = _warehouse_data()
        if not data[0]:
            flash('Укажите название склада', 'error')
        else:
            db.execute('UPDATE warehouses SET name=?, address=?, latitude=?, longitude=? WHERE id=?',
                       data + (item_id,))
            flash('Изменения сохранены', 'success')
            return redirect(url_for('catalog.warehouses_list'))
    return render_template('warehouses_form.html', item=item, title='Редактирование склада')


@bp.route('/warehouses/<int:item_id>/delete', methods=['POST'])
@login_required
@roles_required('admin')
def warehouses_delete(item_id):
    try:
        db.execute('DELETE FROM warehouses WHERE id = ?', (item_id,))
        flash('Склад удалён', 'success')
    except Exception as exc:
        flash(db_error_message(exc), 'error')
    return redirect(url_for('catalog.warehouses_list'))



@bp.route('/products')
@login_required
@roles_required('admin')
def products_list():
    q = request.args.get('q', '').strip()
    sql, params = 'SELECT * FROM products', []
    if q:
        clause, params = db.like(['name', 'unit'], q)
        sql += f' WHERE ({clause})'
    sql += ' ORDER BY id'
    return render_template('products_list.html', items=db.query(sql, params), q=q)


def _product_data():
    return (s('name'), s('unit'), fnum('price'))


@bp.route('/products/add', methods=['GET', 'POST'])
@login_required
@roles_required('admin')
def products_add():
    if request.method == 'POST':
        data = _product_data()
        if not data[0]:
            flash('Укажите наименование груза', 'error')
        else:
            try:
                db.insert('INSERT INTO products (name, unit, price) VALUES (?,?,?)', data)
                flash('Груз добавлен', 'success')
                return redirect(url_for('catalog.products_list'))
            except Exception as exc:
                flash(db_error_message(exc), 'error')
    return render_template('products_form.html', item=None, title='Новый груз')


@bp.route('/products/<int:item_id>/edit', methods=['GET', 'POST'])
@login_required
@roles_required('admin')
def products_edit(item_id):
    item = db.query_one('SELECT * FROM products WHERE id = ?', (item_id,))
    if item is None:
        flash('Груз не найден', 'error')
        return redirect(url_for('catalog.products_list'))
    if request.method == 'POST':
        data = _product_data()
        if not data[0]:
            flash('Укажите наименование груза', 'error')
        else:
            try:
                db.execute('UPDATE products SET name=?, unit=?, price=? WHERE id=?', data + (item_id,))
                flash('Изменения сохранены', 'success')
                return redirect(url_for('catalog.products_list'))
            except Exception as exc:
                flash(db_error_message(exc), 'error')
    return render_template('products_form.html', item=item, title='Редактирование груза')


@bp.route('/products/<int:item_id>/delete', methods=['POST'])
@login_required
@roles_required('admin')
def products_delete(item_id):
    try:
        db.execute('DELETE FROM products WHERE id = ?', (item_id,))
        flash('Груз удалён', 'success')
    except Exception as exc:
        flash(db_error_message(exc), 'error')
    return redirect(url_for('catalog.products_list'))



ROLE_LIST = ('admin', 'user', 'driver')


def _create_profile(role, user_id, full_name, phone, email):
    if role == 'driver':
        license_number = s('license_number')
        if not license_number:
            return 'Для роли «Водитель» укажите номер водительского удостоверения'
        db.insert('INSERT INTO drivers (user_id, full_name, license_number, phone, status, created_at) VALUES (?,?,?,?,?,?)',
                  (user_id, full_name, license_number, phone, 'Свободен', db.now()))
    elif role == 'user':
        company = s('company') or full_name
        db.insert('INSERT INTO clients (user_id, name, contact_person, phone, email, address, created_at) VALUES (?,?,?,?,?,?,?)',
                  (user_id, company, full_name, phone, email, s('address') or None, db.now()))
    return None


def _sync_profile(role, user_id, full_name, phone, email):
    if role == 'driver':
        license_number = s('license_number')
        if not license_number:
            return 'Для роли «Водитель» укажите номер водительского удостоверения'
        row = db.query_one('SELECT id FROM drivers WHERE user_id = ?', (user_id,))
        if row:
            db.execute('UPDATE drivers SET full_name=?, license_number=?, phone=? WHERE id=?',
                       (full_name, license_number, phone, row['id']))
        else:
            db.insert('INSERT INTO drivers (user_id, full_name, license_number, phone, status, created_at) VALUES (?,?,?,?,?,?)',
                      (user_id, full_name, license_number, phone, 'Свободен', db.now()))
    elif role == 'user':
        company = s('company') or full_name
        row = db.query_one('SELECT id FROM clients WHERE user_id = ?', (user_id,))
        if row:
            db.execute('UPDATE clients SET name=?, contact_person=?, phone=?, email=? WHERE id=?',
                       (company, full_name, phone, email, row['id']))
        else:
            db.insert('INSERT INTO clients (user_id, name, contact_person, phone, email, created_at) VALUES (?,?,?,?,?,?)',
                      (user_id, company, full_name, phone, email, db.now()))
    return None


@bp.route('/users')
@login_required
@roles_required('admin')
def users_list():
    q = request.args.get('q', '').strip()
    sql, params = 'SELECT id, username, full_name, phone, email, role, created_at FROM users', []
    if q:
        clause, params = db.like(['username', 'full_name', 'role'], q)
        sql += f' WHERE ({clause})'
    sql += ' ORDER BY id'
    return render_template('users_list.html', items=db.query(sql, params), q=q)


@bp.route('/users/add', methods=['GET', 'POST'])
@login_required
@roles_required('admin')
def users_add():
    if request.method == 'POST':
        username = s('username')
        full_name = s('full_name')
        phone, email = s('phone') or None, s('email') or None
        role = s('role')
        password = request.form.get('password', '')
        if not username or not full_name or not password:
            flash('Заполните логин, ФИО и пароль', 'error')
        elif role not in ROLE_LIST:
            flash('Выберите корректную роль', 'error')
        else:
            try:
                user_id = db.insert(
                    'INSERT INTO users (username, password_hash, full_name, phone, email, role, created_at) VALUES (?,?,?,?,?,?,?)',
                    (username, generate_password_hash(password, method='pbkdf2:sha256'),
                     full_name, phone, email, role, db.now()))
                error = _create_profile(role, user_id, full_name, phone, email)
                if error:
                    db.execute('DELETE FROM users WHERE id = ?', (user_id,))
                    flash(error, 'error')
                else:
                    if role == 'driver':
                        flash('Пользователь добавлен. Профиль водителя создан', 'success')
                    elif role == 'user':
                        flash('Пользователь добавлен. Профиль клиента создан', 'success')
                    else:
                        flash('Пользователь добавлен', 'success')
                    return redirect(url_for('catalog.users_list'))
            except Exception as exc:
                flash(db_error_message(exc), 'error')
    return render_template('users_form.html', item=None, title='Новый пользователь')


@bp.route('/users/<int:item_id>/edit', methods=['GET', 'POST'])
@login_required
@roles_required('admin')
def users_edit(item_id):
    item = db.query_one('SELECT id, username, full_name, phone, email, role FROM users WHERE id = ?', (item_id,))
    if item is None:
        flash('Пользователь не найден', 'error')
        return redirect(url_for('catalog.users_list'))
    if request.method == 'POST':
        username, full_name = s('username'), s('full_name')
        phone, email = s('phone') or None, s('email') or None
        role = s('role')
        password = request.form.get('password', '')
        if not username or not full_name:
            flash('Заполните логин и ФИО', 'error')
        elif role not in ROLE_LIST:
            flash('Выберите корректную роль', 'error')
        else:
            try:
                if password:
                    db.execute('UPDATE users SET username=?, full_name=?, phone=?, email=?, role=?, password_hash=? WHERE id=?',
                               (username, full_name, phone, email, role,
                                generate_password_hash(password, method='pbkdf2:sha256'), item_id))
                else:
                    db.execute('UPDATE users SET username=?, full_name=?, phone=?, email=?, role=? WHERE id=?',
                               (username, full_name, phone, email, role, item_id))
                error = _sync_profile(role, item_id, full_name, phone, email)
                if error:
                    flash(error, 'error')
                else:
                    flash('Изменения сохранены', 'success')
                    return redirect(url_for('catalog.users_list'))
            except Exception as exc:
                flash(db_error_message(exc), 'error')
    driver_profile = db.query_one('SELECT * FROM drivers WHERE user_id = ?', (item_id,))
    client_profile = db.query_one('SELECT * FROM clients WHERE user_id = ?', (item_id,))
    return render_template('users_form.html', item=item, title='Редактирование пользователя',
                           driver_profile=driver_profile, client_profile=client_profile)


@bp.route('/users/<int:item_id>/delete', methods=['POST'])
@login_required
@roles_required('admin')
def users_delete(item_id):
    if item_id == session_user_id():
        flash('Нельзя удалить свою учётную запись', 'error')
    else:
        try:
            db.execute('DELETE FROM users WHERE id = ?', (item_id,))
            flash('Пользователь удалён', 'success')
        except Exception as exc:
            flash(db_error_message(exc), 'error')
    return redirect(url_for('catalog.users_list'))


def session_user_id():
    from app.helpers import current_user
    user = current_user()
    return user['id'] if user else None
