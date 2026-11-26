from datetime import datetime
import os

from flask import Flask, render_template

import config
import db
from app.routes import api, auth, catalog, dashboard, orders, profile, requests as reg_requests


def _fmt_dt(value):
    if value in (None, ''):
        return '—'
    if isinstance(value, str):
        try:
            value = datetime.strptime(value[:19], '%Y-%m-%d %H:%M:%S')
        except ValueError:
            return value
    return value.strftime('%d.%m.%Y %H:%M')


def _fmt_date(value):
    if value in (None, ''):
        return '—'
    if isinstance(value, str):
        try:
            value = datetime.strptime(value[:19], '%Y-%m-%d %H:%M:%S')
        except ValueError:
            return value
    return value.strftime('%d.%m.%Y')


def _fmt_num(value):
    if value in (None, ''):
        return '—'
    v = float(value)
    if v == int(v):
        return f'{int(v):,}'.replace(',', ' ')
    s = f'{v:,.2f}'.replace(',', ' ').replace('.', ',')
    return s


def create_app():
    app_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    app = Flask(__name__,
                template_folder=os.path.join(app_root, 'templates'),
                static_folder=os.path.join(app_root, 'static'))
    app.config.from_object('config')
    app.config['SECRET_KEY'] = config.SECRET_KEY

    app.jinja_env.filters['dt'] = _fmt_dt
    app.jinja_env.filters['dt_date'] = _fmt_date
    app.jinja_env.filters['num'] = _fmt_num

    @app.context_processor
    def inject_globals():
        from app.helpers import current_user
        import app.bot as bot_help
        user = current_user()
        pending = 0
        if user and user['role'] == 'admin':
            row = db.query_one("SELECT COUNT(*) AS n FROM registration_requests WHERE status = 'Ожидание'")
            pending = row['n'] if row else 0
        welcome = chips = None
        if user:
            role = user['role']
            name = user['full_name'].split()[0] if user['full_name'] else 'друг'
            welcome = bot_help.WELCOME.get(role, bot_help.WELCOME['user']).format(name=name)
            chips = bot_help.CHIPS.get(role, bot_help.CHIPS['user'])
        return {
            'current_user': user,
            'ROLE_NAMES': config.ROLE_NAMES,
            'PENDING_REQUESTS': pending,
            'bot_welcome': welcome,
            'bot_chips': chips,
        }

    @app.errorhandler(404)
    def not_found(e):
        return render_template('error.html', code=404, title='Страница не найдена',
                               message='Проверьте правильность адреса страницы.'), 404

    @app.errorhandler(500)
    def server_error(e):
        return render_template('error.html', code=500, title='Внутренняя ошибка',
                               message='Попробуйте повторить действие позже.'), 500

    app.register_blueprint(auth.bp)
    app.register_blueprint(dashboard.bp)
    app.register_blueprint(catalog.bp)
    app.register_blueprint(orders.bp)
    app.register_blueprint(profile.bp)
    app.register_blueprint(reg_requests.bp)
    app.register_blueprint(api.bp)

    return app
