from flask import Blueprint, flash, redirect, render_template, request, url_for

import db
from app.helpers import login_required, roles_required, current_user
from app.routes.catalog import db_error_message

bp = Blueprint('requests', __name__)


@bp.route('/requests')
@login_required
@roles_required('admin')
def requests_list():
    q = request.args.get('q', '').strip()

    where, params = '', []
    if q:
        clause, like_params = db.like(['r.username', 'r.full_name', 'r.license_number', 'r.email'], q)
        where = f' WHERE ({clause})'
        params += like_params

    sql = f"""
        SELECT r.*, u.username AS reviewer
        FROM registration_requests r
        LEFT JOIN users u ON u.id = r.reviewed_by
        {where}
        ORDER BY CASE WHEN r.status = 'Ожидание' THEN 0 ELSE 1 END, r.id DESC
    """
    items = db.query(sql, params)
    pending = db.query_one("SELECT COUNT(*) AS n FROM registration_requests WHERE status = 'Ожидание'")
    return render_template('requests_list.html', items=items, q=q,
                           pending_count=pending['n'] if pending else 0)


@bp.route('/requests/<int:item_id>/accept', methods=['POST'])
@login_required
@roles_required('admin')
def requests_accept(item_id):
    req = db.query_one('SELECT * FROM registration_requests WHERE id = ?', (item_id,))
    if req is None:
        flash('Заявка не найдена', 'error')
        return redirect(url_for('requests.requests_list'))
    if req['status'] != 'Ожидание':
        flash('Эта заявка уже обработана', 'error')
        return redirect(url_for('requests.requests_list'))

    if db.query_one('SELECT id FROM users WHERE username = ?', (req['username'],)):
        flash('Логин уже занят другим пользователем', 'error')
        return redirect(url_for('requests.requests_list'))
    if db.query_one('SELECT id FROM drivers WHERE license_number = ?', (req['license_number'],)):
        flash('Водитель с таким удостоверением уже зарегистрирован', 'error')
        return redirect(url_for('requests.requests_list'))

    try:
        user_id = db.insert(
            'INSERT INTO users (username, password_hash, full_name, phone, email, role, created_at) VALUES (?,?,?,?,?,?,?)',
            (req['username'], req['password_hash'], req['full_name'], req['phone'], req['email'], req['role'], db.now()))
    except Exception as exc:
        flash(db_error_message(exc), 'error')
        return redirect(url_for('requests.requests_list'))

    try:
        db.insert('INSERT INTO drivers (user_id, full_name, license_number, phone, status, created_at) VALUES (?,?,?,?,?,?)',
                  (user_id, req['full_name'], req['license_number'], req['phone'], 'Свободен', db.now()))
    except Exception as exc:
        db.execute('DELETE FROM users WHERE id = ?', (user_id,))
        flash(db_error_message(exc), 'error')
        return redirect(url_for('requests.requests_list'))

    db.execute('UPDATE registration_requests SET status=?, reviewed_by=?, reviewed_at=? WHERE id=?',
               ('Принята', current_user()['id'], db.now(), item_id))
    flash(f'Заявка принята. Создана учётная запись водителя «{req["username"]}»', 'success')
    return redirect(url_for('requests.requests_list'))


@bp.route('/requests/<int:item_id>/reject', methods=['POST'])
@login_required
@roles_required('admin')
def requests_reject(item_id):
    req = db.query_one('SELECT * FROM registration_requests WHERE id = ?', (item_id,))
    if req is None:
        flash('Заявка не найдена', 'error')
        return redirect(url_for('requests.requests_list'))
    if req['status'] != 'Ожидание':
        flash('Эта заявка уже обработана', 'error')
        return redirect(url_for('requests.requests_list'))

    db.execute('UPDATE registration_requests SET status=?, reviewed_by=?, reviewed_at=? WHERE id=?',
               ('Отклонена', current_user()['id'], db.now(), item_id))
    flash(f'Заявка пользователя «{req["username"]}» отклонена', 'success')
    return redirect(url_for('requests.requests_list'))
