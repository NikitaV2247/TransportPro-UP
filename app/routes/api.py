from flask import Blueprint, jsonify, request, session

import app.bot as bot
from app.helpers import current_user, login_required

bp = Blueprint('api', __name__)


@bp.route('/api/bot', methods=['POST'])
@login_required
def bot_message():
    """Ответ бота-помощника на сообщение текущего пользователя."""
    user = current_user()
    data = request.get_json(silent=True) or {}
    message = (data.get('message') or '').strip()
    if not message:
        return jsonify({'text': 'Введите вопрос — и я подскажу, что делать.',
                        'buttons': bot.CHIPS.get(user['role'], bot.CHIPS['user']),
                        'link': None})
    try:
        reply = bot.get_reply(message, user, session)
    except Exception:
        reply = {'text': 'Не удалось получить данные из базы. Проверьте подключение и попробуйте ещё раз.',
                 'buttons': bot.CHIPS.get(user['role'], bot.CHIPS['user']),
                 'link': None}
    return jsonify(reply)
