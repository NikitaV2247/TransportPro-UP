from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from werkzeug.security import check_password_hash, generate_password_hash

import db
from app.helpers import current_user

bp = Blueprint('auth', __name__)

@bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user() is not None:
        return redirect(url_for('dashboard.index'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        user = db.query_one('SELECT * FROM users WHERE username = ?', (username,))
        if user is None or not check_password_hash(user['password_hash'], password):
            req = db.query_one('SELECT status FROM registration_requests WHERE username = ?', (username,))
            if req and req['status'] == 'Ожидание':
                flash('Ваша заявка на регистрацию ещё не рассмотрена администратором', 'error')
            elif req and req['status'] == 'Отклонена':
                flash('Ваша заявка на регистрацию была отклонена', 'error')
            else:
                flash('Неверный логин или пароль', 'error')
            return render_template('login.html', username=username)
        session.clear()
        session['user_id'] = user['id']
        return redirect(url_for('dashboard.index'))

    return render_template('login.html')

@bp.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('auth.login'))


@bp.route('/register', methods=['GET', 'POST'])
def register():
    if current_user() is not None:
        return redirect(url_for('dashboard.index'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        full_name = request.form.get('full_name', '').strip()
        phone = request.form.get('phone', '').strip() or None
        email = request.form.get('email', '').strip() or None
        role = request.form.get('role', '')
        password = request.form.get('password', '')
        password2 = request.form.get('password2', '')
        license_number = request.form.get('license_number', '').strip()

        if role not in ('user', 'driver'):
            flash('Выберите роль для регистрации', 'error')
        elif not username or not full_name or not password:
            flash('Заполните логин, ФИО и пароль', 'error')
        elif password != password2:
            flash('Пароли не совпадают', 'error')
        elif len(password) < 6:
            flash('Пароль должен содержать минимум 6 символов', 'error')
        elif db.query_one('SELECT id FROM users WHERE username = ?', (username,)):
            flash('Этот логин уже занят', 'error')
        elif db.query_one("SELECT id FROM registration_requests WHERE username = ? AND status = 'Ожидание'", (username,)):
            flash('Заявка с таким логином уже находится на рассмотрении', 'error')
        elif role == 'driver' and not license_number:
            flash('Укажите номер водительского удостоверения', 'error')
        elif role == 'driver' and db.query_one('SELECT id FROM drivers WHERE license_number = ?', (license_number,)):
            flash('Водительское удостоверение уже зарегистрировано в системе', 'error')
        elif role == 'driver' and db.query_one("SELECT id FROM registration_requests WHERE license_number = ? AND status = 'Ожидание'", (license_number,)):
            flash('Заявка с таким удостоверением уже находится на рассмотрении', 'error')
        elif role == 'user':
            user_id = db.insert(
                'INSERT INTO users (username, password_hash, full_name, phone, email, role, created_at) VALUES (?,?,?,?,?,?,?)',
                (username, generate_password_hash(password, method='pbkdf2:sha256'),
                 full_name, phone, email, 'user', db.now()))
            company = request.form.get('company', '').strip() or full_name
            address = request.form.get('address', '').strip() or None
            db.insert('INSERT INTO clients (user_id, name, contact_person, phone, email, address, created_at) VALUES (?,?,?,?,?,?,?)',
                      (user_id, company, full_name, phone, email, address, db.now()))
            flash('Регистрация завершена. Войдите под своим логином и паролем', 'success')
            return redirect(url_for('auth.login'))
        else:
            db.insert(
                'INSERT INTO registration_requests (username, password_hash, full_name, phone, email, role, license_number, status, created_at) VALUES (?,?,?,?,?,?,?,?,?)',
                (username, generate_password_hash(password, method='pbkdf2:sha256'),
                 full_name, phone, email, 'driver', license_number, 'Ожидание', db.now()))
            flash('Заявка отправлена администратору. После её одобрения вы сможете войти в систему', 'success')
            return redirect(url_for('auth.login'))

    return render_template('register.html')
