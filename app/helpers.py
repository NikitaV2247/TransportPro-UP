from functools import wraps

from flask import flash, redirect, session, url_for

import db

def current_user():
    if 'user_id' not in session:
        return None
    return db.query_one(
        'SELECT id, username, full_name, phone, email, role FROM users WHERE id = ?',
        (session['user_id'],),
    )

def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if current_user() is None:
            return redirect(url_for('auth.login'))
        return view(*args, **kwargs)
    return wrapped

def roles_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = current_user()
            if user is None:
                return redirect(url_for('auth.login'))
            if user['role'] not in roles:
                flash('У вас нет доступа к этому разделу', 'error')
                return redirect(url_for('dashboard.index'))
            return view(*args, **kwargs)
        return wrapped
    return decorator
