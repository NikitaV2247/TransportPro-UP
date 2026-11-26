"""Бот-помощник TransportPro (учебная практика).

Работает полностью офлайн: понимает вопросы по ключевым словам и
нечёткому совпадению, отвечает на данные из базы (заказы, рейсы,
статистика) и поддерживает разные наборы функций для ролей:

  клиент  — мои заказы и их статусы, как оформить/отменить заказ,
            расчёт стоимости по формуле перевозки, реквизиты;
  водитель — назначенные рейсы, как отметить доставку, закреплённый
            автомобиль, личная статистика;
  администратор — статистика компании и заявки на регистрацию.

Внешние сервисы не используются: бот работает везде, где запущено
само приложение.
"""
import re
from difflib import SequenceMatcher

from flask import url_for

import config
import db
from app.geo import haversine

# ---------------------------------------------------------------- регэкспы

NUM_RE = re.compile(r'\d+(?:[.,]\d+)?')
ORDER_RE = re.compile(r'TP-?\d{4}-?\d{4}', re.IGNORECASE)


def _norm(text):
    """Нижний регистр, только буквы/цифры/пробелы."""
    return re.sub(r'[^\w\s-]', ' ', text.lower()).strip()


def _tokens(text):
    return [t for t in _norm(text).split() if t]


def _fuzzy_hit(token, keywords):
    """Нечёткое совпадение слова с одним из ключевых."""
    for kw in keywords:
        if len(kw) > 3 and len(token) > 3 and SequenceMatcher(None, token, kw).ratio() >= 0.8:
            return True
    return False


def _score(text, phrases):
    """Оценка, насколько сообщение похоже на интент."""
    norm = ' ' + _norm(text) + ' '
    score = 0
    for phrase, weight in phrases:
        if phrase in norm:
            score += weight
    return score


# ---------------------------------------------------------------- тексты

WHOAMI = (
    'Я бот-помощник TransportPro — работаю прямо на сайте и подсказываю, '
    'как пользоваться системой. Внешний интернет мне не нужен: все ответы '
    'я беру из базы данных приложения.'
)

STATUS_LADDER = (
    'Заказ проходит пять состояний:\n'
    '1. «Ожидание» — оформлен клиентом, ждёт назначения рейса\n'
    '2. «В пути» — администратор назначил водителя и транспорт\n'
    '3. «Доставлен» — водитель привёз груз в точку назначения\n'
    '4. «Завершён» — клиент подтвердил получение\n'
    '5. «Отменён» — заказ отменён клиентом или администратором\n'
    'Каждый переход фиксируется в истории заказа с автором и временем.'
)

THEME_HINT = (
    'Переключить светлую и тёмную тему можно кнопкой с изображением луны '
    'в правом верхнем углу любой страницы. Выбор запоминается в браузере.'
)

GREETING = 'Здравствуйте! Чем могу помочь?'

WELCOME = {
    'user': ('Здравствуйте, {name}! Я бот-помощник TransportPro.\n'
             'Подскажу статус ваших заказов, помогу оформить перевозку и рассчитаю её стоимость.'),
    'driver': ('Здравствуйте, {name}! Я бот-помощник TransportPro.\n'
               'Покажу ваши назначенные рейсы, подскажу, как отметить доставку, и выведу статистику работы.'),
    'admin': ('Здравствуйте, {name}! Я бот-помощник TransportPro.\n'
              'Покажу статистику компании по заказам и напомню о заявках на регистрацию.'),
}

CHIPS = {
    'user': ['Мои заказы', 'Как оформить заказ?', 'Рассчитать стоимость', 'Как отменить заказ?'],
    'driver': ['Мои рейсы', 'Как отметить доставку?', 'Мой автомобиль', 'Моя статистика'],
    'admin': ['Статистика компании', 'Ожидающие заявки', 'Статусы заказов'],
}

# ---------------------------------------------------------------- интенты

HELP = {
    'user': (
        'Я умею:\n'
        '• «Мои заказы» — список ваших заказов со статусами\n'
        '• «Статус заказа TP-2026-0007» — состояние конкретного заказа\n'
        '• «Как оформить заказ?» — пошаговая инструкция\n'
        '• «Рассчитать стоимость» — расчёт по весу и расстоянию\n'
        '• «Как отменить заказ?» — правила отмены\n'
        '• «Мои данные» — карточка вашей организации\n'
        'Задайте вопрос своими словами — я постараюсь понять.'
    ),
    'driver': (
        'Я умею:\n'
        '• «Мои рейсы» — назначенные вам заказы\n'
        '• «Как отметить доставку?» — инструкция по завершению рейса\n'
        '• «Мой автомобиль» — закреплённое транспортное средство\n'
        '• «Моя статистика» — завершённые рейсы, километры, грузы\n'
        '• «Статусы заказов» — шпаргалка по жизненному циклу\n'
        'Задайте вопрос своими словами — я постараюсь понять.'
    ),
    'admin': (
        'Я умею:\n'
        '• «Статистика компании» — заказы по статусам и выручка\n'
        '• «Ожидающие заявки» — заявки водителей на регистрацию\n'
        '• «Статусы заказов» — шпаргалка по жизненному циклу\n'
        'Подсказки для клиентов и водителей вы тоже можете спрашивать — отвечу по их правам.'
    ),
}

HOW_ORDER = (
    'Оформить заказ можно за минуту:\n'
    '1. Откройте раздел «Мои заказы» и нажмите «Оформить заказ».\n'
    '2. Выберите терминал отгрузки и тип груза.\n'
    '3. Укажите пункт назначения, вес партии и расстояние — или отметьте точку доставки '
    'на карте, тогда расстояние рассчитается автоматически.\n'
    '4. Предварительная стоимость показывается сразу в форме.\n'
    'Номер заказу присваивается автоматически.'
)

HOW_CANCEL = (
    'Отменить заказ можно, пока он не доставлен:\n'
    '• в статусе «Ожидание» — отменяете вы сами кнопкой отмены в списке заказов;\n'
    '• в статусе «В пути» — отменяет только администратор.\n'
    'Доставленный и завершённый заказ отменить нельзя.'
)

HOW_DELIVER = (
    'Чтобы завершить рейс:\n'
    '1. Откройте раздел «Мои рейсы».\n'
    '2. Найдите заказ в статусе «В пути».\n'
    '3. Нажмите кнопку «Доставлен» и подтвердите действие.\n'
    'После этого заказ перейдёт в статус «Доставлен» и будет ждать подтверждения клиента.'
)

DELIVERY_TIME = (
    'Срок зависит от маршрута: заказы по Москве и области обычно выполняются в течение дня, '
    'междугородние — по согласованному с логистом графику. Текущий этап всегда виден в статусе: '
    '«Ожидание» — ждёт назначения, «В пути» — машина едет, «Доставлен» — ждёт вашего подтверждения.'
)

TARIFF_HINT = (
    'Стоимость перевозки = вес (кг) × расстояние (км) × {tariff} ₽ + приём заказа {fee} ₽.\n'
    'Напишите вес и расстояние в одном сообщении, например: «1200 кг на 350 км» — посчитаю точную сумму.'
)

CALC_PROMPT = (
    'Записал. Напишите вес (кг) и расстояние (км) в одном сообщении, '
    'например: «1200 кг на 350 км». Если передумали — просто задайте другой вопрос.'
)


# ---------------------------------------------------------------- данные

def _fmt_money(value):
    return f'{value:,.0f}'.replace(',', ' ')


def _client_orders(user_id, active_only=True):
    sql = """
        SELECT o.order_number, o.status, o.origin, o.destination, o.price
        FROM orders o JOIN clients c ON c.id = o.client_id
        WHERE c.user_id = ?
    """
    params = [user_id]
    if active_only:
        sql += " AND o.status IN ('Ожидание', 'В пути', 'Доставлен')"
    sql += ' ORDER BY o.id DESC'
    return db.query(sql, params)


def _driver_orders(user_id, active_only=True):
    sql = """
        SELECT o.order_number, o.status, o.origin, o.destination, o.weight_kg, o.distance_km,
               w.name AS warehouse_name, w.latitude, w.longitude, o.dest_lat, o.dest_lng
        FROM orders o
        JOIN drivers d ON d.id = o.driver_id
        LEFT JOIN warehouses w ON w.id = o.warehouse_id
        WHERE d.user_id = ?
    """
    params = [user_id]
    if active_only:
        sql += " AND o.status IN ('Ожидание', 'В пути')"
    sql += ' ORDER BY o.id DESC'
    return db.query(sql, params)


def _answer_my_orders(user):
    rows = _client_orders(user['id'])
    if not rows:
        return ('У вас пока нет активных заказов. Оформить новый можно в разделе «Мои заказы» '
                'кнопкой «Оформить заказ» — подскажу, если что-то непонятно.')
    lines = [f'У вас активных заказов: {len(rows)}']
    for o in rows:
        lines.append(f"• {o['order_number']} — {o['origin']} → {o['destination']} ({o['status']})")
    lines.append('Подробности и история — по кнопке с часами в списке заказов.')
    return '\n'.join(lines)


def _answer_order_status(user, text):
    match = ORDER_RE.search(text.upper().replace(' ', ''))
    number = None
    if match:
        raw = match.group(0).replace('TP-', '').replace('-', '')
        number = f'TP-{raw[:4]}-{raw[4:]}'
    if not number:
        return None  # не про конкретный заказ
    sql = """
        SELECT o.order_number, o.status, o.origin, o.destination, o.price, o.created_at,
               c.user_id AS client_user_id, d.user_id AS driver_user_id
        FROM orders o
        JOIN clients c ON c.id = o.client_id
        LEFT JOIN drivers d ON d.id = o.driver_id
        WHERE o.order_number = ?
    """
    item = db.query_one(sql, (number,))
    if item is None:
        return f'Заказ {number} не найден. Проверьте номер: например, TP-2026-0007.'
    if user['role'] == 'user' and item['client_user_id'] != user['id']:
        return f'Заказ {number} оформлен другой организацией — подробности по нему доступен только его владельцу.'
    if user['role'] == 'driver' and item['driver_user_id'] != user['id']:
        return f'Заказ {number} назначен другому водителю.'
    return (f"Заказ {item['order_number']}: {item['origin']} → {item['destination']}\n"
            f"Статус: {item['status']}, стоимость {item['price']:,.0f} ₽.".replace(',', ' '))


def _answer_calc(text):
    """Расчёт стоимости по двум числам из сообщения; None, если чисел меньше двух."""
    numbers = [float(n.replace(',', '.')) for n in NUM_RE.findall(text)]
    if len(numbers) < 2:
        return None
    weight, distance = numbers[0], numbers[1]
    price = round(weight * distance * config.TARIFF_PER_KG_KM + config.BASE_FEE, 2)
    return (f'Расчёт для {weight:g} кг и {distance:g} км:\n'
            f'{weight:g} × {distance:g} × {config.TARIFF_PER_KG_KM} ₽ + {config.BASE_FEE:g} ₽ '
            f'= {_fmt_money(price)} ₽\n'
            f'Столько же покажет форма оформления заказа при вводе этих данных.')


def _answer_my_data(user):
    client = db.query_one('SELECT * FROM clients WHERE user_id = ?', (user['id'],))
    if client is None:
        return 'Профиль клиента не найден. Обратитесь к администратору системы.'
    parts = [f"Организация: {client['name']}"]
    if client['contact_person']:
        parts.append(f"Контактное лицо: {client['contact_person']}")
    if client['phone']:
        parts.append(f"Телефон: {client['phone']}")
    if client['email']:
        parts.append(f"Эл. почта: {client['email']}")
    if client['address']:
        parts.append(f"Адрес: {client['address']}")
    parts.append('Изменить данные можно на странице «Мой профиль».')
    return '\n'.join(parts)


def _answer_my_trips(user):
    rows = _driver_orders(user['id'])
    if not rows:
        return 'У вас нет назначенных рейсов. Новые заказы появятся в разделе «Мои рейсы» после назначения администратором.'
    lines = [f'Вам назначено рейсов: {len(rows)}']
    for o in rows:
        line = f"• {o['order_number']} — {o['origin']} → {o['destination']}, {o['weight_kg']:g} кг ({o['status']})"
        km = haversine(o.get('latitude'), o.get('longitude'), o.get('dest_lat'), o.get('dest_lng'))
        if km is not None:
            line += f', по прямой {km:.0f} км'
        lines.append(line)
    lines.append('После доставки нажмите «Доставлен» в списке рейсов.')
    return '\n'.join(lines)


def _answer_my_vehicle(user):
    driver = db.query_one("""
        SELECT d.full_name, v.plate_number, v.model, v.capacity_kg, v.status AS v_status
        FROM drivers d LEFT JOIN vehicles v ON v.id = d.vehicle_id
        WHERE d.user_id = ?
    """, (user['id'],))
    if driver is None:
        return 'Профиль водителя не найден. Обратитесь к администратору системы.'
    if not driver['plate_number']:
        return 'За вами пока не закреплено транспортное средство. Машина назначается администратором вместе с рейсом.'
    return (f"Закреплённый автомобиль: {driver['model']}, гос. номер {driver['plate_number']}.\n"
            f"Грузоподъёмность: {driver['capacity_kg']:g} кг. Состояние: {driver['v_status']}.")


def _answer_driver_stats(user):
    row = db.query_one("""
        SELECT COUNT(*) AS trips, SUM(o.distance_km) AS km, SUM(o.weight_kg) AS tons
        FROM orders o JOIN drivers d ON d.id = o.driver_id
        WHERE d.user_id = ? AND o.status = 'Завершён'
    """, (user['id'],))
    active = db.query_one("""
        SELECT COUNT(*) AS n FROM orders o JOIN drivers d ON d.id = o.driver_id
        WHERE d.user_id = ? AND o.status = 'В пути'
    """, (user['id'],))
    if not row or not row['trips']:
        return ('У вас пока нет завершённых рейсов. Как только отметите первую доставку '
                'и клиент подтвердит получение, статистика появится.')
    return (f"Ваша статистика:\n"
            f"• завершённых рейсов: {row['trips']}\n"
            f"• пройдено километров: {row['km']:g}\n"
            f"• перевезено груза: {row['tons']:g} кг\n"
            f"• рейсов в пути сейчас: {active['n'] if active else 0}")


def _answer_admin_stats():
    rows = db.query('SELECT status, COUNT(*) AS n, SUM(price) AS total FROM orders GROUP BY status')
    by_status = {r['status']: r for r in rows}
    total = sum((r['n'] or 0) for r in rows)
    done = by_status.get('Завершён')
    revenue = done['total'] or 0 if done else 0
    lines = [f'Всего заказов в базе: {total}']
    for status in config.ORDER_STATUSES:
        r = by_status.get(status)
        lines.append(f"• {status}: {r['n'] if r else 0}")
    if done:
        lines.append(f"Выручка по завершённым заказам: {_fmt_money(revenue)} ₽")
    lines.append('Сводка по месяцам — на панели мониторинга.')
    return '\n'.join(lines)


def _answer_pending_requests():
    row = db.query_one("SELECT COUNT(*) AS n FROM registration_requests WHERE status = 'Ожидание'")
    n = row['n'] if row else 0
    if n:
        return (f'Заявок на регистрацию, ожидающих рассмотрения: {n}.\n'
                f'Раздел «Заявки» в меню — там же принимается или отклоняется каждая.')
    return 'Новых заявок на регистрацию нет — все рассмотрены.'


# ---------------------------------------------------------------- маршрутизация

def _buttons_for(role):
    return CHIPS.get(role, CHIPS['user'])


def _match_intent(text, role):
    """Возвращает (имя_интента, счёт) — лучший интент для сообщения."""
    t = _norm(text)
    intents = [
        ('help', [('помощь', 5), ('что ты умеешь', 6), ('умеешь', 3), ('возможности', 4),
                  ('функции', 4), ('команды', 3), ('help', 4)]),
        ('greeting', [('привет', 5), ('здравствуй', 5), ('добрый день', 5), ('доброе утро', 5),
                      ('добрый вечер', 5), ('салют', 3), ('hello', 3), (' hi ', 3)]),
        ('thanks', [('спасибо', 5), ('благодарю', 5), ('спс', 4), ('выручил', 3)]),
        ('who', [('кто ты', 6), ('ты бот', 5), ('ты человек', 5), ('ты робот', 5), ('как тебя зовут', 5)]),
        ('theme', [('тема', 4), ('тёмная', 4), ('темная', 4), ('светлая', 4), ('оформление интерфейса', 5), ('ночной режим', 4)]),
        ('statuses', [('статусы', 5), ('этапы заказа', 5), ('жизненный цикл', 6), ('какие бывают статусы', 6)]),
        # клиентские
        ('my_orders', [('мои заказы', 7), ('мои заказ', 6), ('активные заказы', 6), ('список заказов', 5), ('мои перевозки', 6)]),
        ('how_order', [('как оформить заказ', 8), ('как создать заказ', 8), ('как заказать', 7),
                       ('оформить перевозку', 6), ('новый заказ', 4), ('сделать заказ', 7)]),
        ('calc', [('рассчитать стоимость', 8), ('рассчитай', 6), ('стоимость', 4), ('посчитай', 5),
                  ('сколько стоит', 7), ('тариф', 5), ('цена', 4)]),
        ('how_cancel', [('как отменить', 7), ('отменить заказ', 7), ('правила отмены', 6), ('отмена заказа', 6)]),
        ('my_data', [('мои данные', 7), ('мой профиль', 6), ('реквизиты', 6), ('моя организация', 7), ('мои контакты', 6)]),
        ('delivery_time', [('сроки', 5), ('сколько идёт доставка', 7), ('сколько идет доставка', 7),
                           ('когда приедет', 6), ('когда доставят', 6), ('время доставки', 6)]),
        # водительские
        ('my_trips', [('мои рейсы', 8), ('мои рейс', 7), ('назначенные заказы', 7), ('назначен рейс', 6),
                      ('что мне везти', 6), ('заказы водителю', 6)]),
        ('how_deliver', [('как отметить доставку', 9), ('отметить доставку', 8), ('отметить доставлен', 8),
                         ('я доставил', 6), ('завершить рейс', 7), ('закончил рейс', 6)]),
        ('my_vehicle', [('мой автомобиль', 8), ('моя машина', 7), ('мое авто', 6), ('моё авто', 6),
                        ('закрепленный транспорт', 7), ('закреплённый автомобиль', 8), ('мой транспорт', 7)]),
        ('driver_stats', [('моя статистика', 8), ('моя выработка', 7), ('сколько заработал', 7),
                          ('мои результаты', 7), ('статистика водителя', 8), ('сколько рейсов', 6)]),
        # администраторские
        ('admin_stats', [('статистика компании', 8), ('статистика', 5), ('выручка', 6), ('сколько заказов', 6),
                         ('итоги', 4), ('сводка', 5)]),
        ('pending_requests', [('ожидающие заявки', 8), ('заявки на регистрацию', 8), ('новые заявки', 7),
                              ('заявки водителей', 7), ('заявки', 4)]),
    ]
    best, best_score = None, 0
    for name, phrases in intents:
        score = _score(t, phrases)
        if score > best_score:
            best, best_score = name, score
    if best is None or best_score < 3:
        # нечёткий запасной вариант: совпадение отдельных слов
        tokens = _tokens(text)
        kw_bank = {
            'help': ['помощь', 'умеешь'], 'calc': ['стоимость', 'тариф'], 'my_orders': ['заказы'],
            'my_trips': ['рейсы'], 'my_vehicle': ['автомобиль', 'машина'], 'how_order': ['заказ', 'оформить'],
        }
        for name, kws in kw_bank.items():
            if any(tok == kw or _fuzzy_hit(tok, [kw]) for tok in tokens for kw in kws):
                return name, 3
        return None, 0
    return best, best_score


def get_reply(message, user, session):
    """Ответ бота на сообщение пользователя.

    Возвращает словарь: text — текст ответа, buttons — быстрые вопросы,
    link — необязательная кнопка-ссылка {'label', 'url'}.
    """
    role = user['role']
    text = (message or '').strip()
    if not text:
        return {'text': 'Введите вопрос — и я подскажу, что делать.',
                'buttons': _buttons_for(role), 'link': None}

    flow = session.pop('bot_flow', None)
    intent, _score_value = _match_intent(text, role)

    # заказ по номеру — точный запрос, проверяем до общих интентов
    status_answer = _answer_order_status(user, text)
    if status_answer:
        return {'text': status_answer, 'buttons': _buttons_for(role), 'link': None}

    # диалоговый расчёт стоимости: ждём от пользователя два числа;
    # явная смена темы (другой интент) отменяет ввод
    if flow == 'calc' and intent in (None, 'calc'):
        calc = _answer_calc(text)
        if calc:
            return {'text': calc, 'buttons': _buttons_for(role), 'link': None}
        session['bot_flow'] = 'calc'
        return {'text': CALC_PROMPT, 'buttons': _buttons_for(role), 'link': None}

    if intent == 'help':
        return {'text': HELP.get(role, HELP['user']), 'buttons': _buttons_for(role), 'link': None}
    if intent == 'greeting':
        return {'text': GREETING, 'buttons': _buttons_for(role), 'link': None}
    if intent == 'thanks':
        return {'text': 'Всегда рад помочь! Обращайтесь ещё.', 'buttons': _buttons_for(role), 'link': None}
    if intent == 'who':
        return {'text': WHOAMI, 'buttons': _buttons_for(role), 'link': None}
    if intent == 'theme':
        return {'text': THEME_HINT, 'buttons': _buttons_for(role), 'link': None}
    if intent == 'statuses':
        return {'text': STATUS_LADDER, 'buttons': _buttons_for(role), 'link': None}
    if intent == 'delivery_time':
        return {'text': DELIVERY_TIME, 'buttons': _buttons_for(role), 'link': None}

    if intent == 'my_orders':
        if role == 'user':
            return {'text': _answer_my_orders(user), 'buttons': _buttons_for(role), 'link': None}
        if role == 'driver':
            return {'text': _answer_my_trips(user), 'buttons': _buttons_for(role), 'link': None}
        return {'text': _answer_admin_stats(), 'buttons': _buttons_for(role), 'link': None}
    if intent == 'how_order':
        link = {'label': 'Перейти к оформлению', 'url': url_for('orders.orders_add')} \
            if role in ('user', 'admin') else None
        return {'text': HOW_ORDER, 'buttons': _buttons_for(role), 'link': link}
    if intent == 'calc':
        calc = _answer_calc(text)
        if calc:
            return {'text': calc, 'buttons': _buttons_for(role), 'link': None}
        session['bot_flow'] = 'calc'
        return {'text': TARIFF_HINT.format(tariff=config.TARIFF_PER_KG_KM, fee=config.BASE_FEE),
                'buttons': _buttons_for(role), 'link': None}
    if intent == 'how_cancel':
        return {'text': HOW_CANCEL, 'buttons': _buttons_for(role), 'link': None}
    if intent == 'my_data':
        if role == 'user':
            return {'text': _answer_my_data(user), 'buttons': _buttons_for(role), 'link': None}
        return {'text': 'Мои данные показываются в профиле и в правом верхнем углу экрана.',
                'buttons': _buttons_for(role), 'link': None}
    if intent == 'my_trips':
        if role == 'driver':
            return {'text': _answer_my_trips(user), 'buttons': _buttons_for(role), 'link': None}
        if role == 'user':
            return {'text': _answer_my_orders(user), 'buttons': _buttons_for(role), 'link': None}
        return {'text': _answer_admin_stats(), 'buttons': _buttons_for(role), 'link': None}
    if intent == 'how_deliver':
        return {'text': HOW_DELIVER, 'buttons': _buttons_for(role), 'link': None}
    if intent == 'my_vehicle':
        if role == 'driver':
            return {'text': _answer_my_vehicle(user), 'buttons': _buttons_for(role), 'link': None}
        return {'text': 'Закрепление автомобилей за водителями доступно администратору в разделе «Водители».',
                'buttons': _buttons_for(role), 'link': None}
    if intent == 'driver_stats':
        if role == 'driver':
            return {'text': _answer_driver_stats(user), 'buttons': _buttons_for(role), 'link': None}
        return {'text': _answer_admin_stats(), 'buttons': _buttons_for(role), 'link': None}
    if intent == 'admin_stats':
        return {'text': _answer_admin_stats(), 'buttons': _buttons_for(role), 'link': None}
    if intent == 'pending_requests':
        return {'text': _answer_pending_requests(), 'buttons': _buttons_for(role), 'link': None}

    return {'text': 'Не совсем понял вопрос. Попробуйте выбрать один из быстрых вопросов ниже.',
            'buttons': _buttons_for(role), 'link': None}
