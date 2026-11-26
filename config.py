import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# --- Параметры подключения к SQL Server ---
SQL_SERVER = os.environ.get('TP_SERVER', r'localhost\SQLEXPRESS')
SQL_DATABASE = 'TransportPro'
SQL_DRIVER = os.environ.get('TP_DRIVER', 'ODBC Driver 17 for SQL Server')
WINDOWS_AUTH = os.environ.get('TP_WIN_AUTH', '1') == '1'
SQL_USERNAME = os.environ.get('TP_USER', 'sa')
SQL_PASSWORD = os.environ.get('TP_PASSWORD', '')

SECRET_KEY = 'tp-2026-x7Kq92Lm4Vb8Zn3Rt5Py1Wd'

# Параметры расчёта стоимости доставки:
# цена = вес_кг * расстояние_км * ТАРИФ + БАЗОВЫЙ_СБОР
TARIFF_PER_KG_KM = 0.012
BASE_FEE = 500.0

# Поправочный коэффициент «расстояние по прямой → расстояние по дорогам»,
# используется при автоматическом расчёте расстояния по карте.
ROAD_FACTOR = 1.3

ROLE_NAMES = {
    'admin': 'Администратор',
    'user': 'Пользователь',
    'driver': 'Водитель',
}

ORDER_STATUSES = ['Ожидание', 'В пути', 'Доставлен', 'Завершён', 'Отменён']

REQUEST_STATUSES = ['Ожидание', 'Принята', 'Отклонена']


def mssql_connection_string():
    parts = [
        f'DRIVER={{{SQL_DRIVER}}}',
        f'SERVER={SQL_SERVER}',
        f'DATABASE={SQL_DATABASE}',
        'TrustServerCertificate=yes',
    ]
    if WINDOWS_AUTH:
        parts.append('Trusted_Connection=yes')
    else:
        parts.append(f'UID={SQL_USERNAME}')
        parts.append(f'PWD={SQL_PASSWORD}')
    return ';'.join(parts) + ';'
