"""Слой доступа к базе данных TransportPro.

Microsoft SQL Server через pyodbc: параметризованные запросы «?»,
для INSERT возвращается SCOPE_IDENTITY, для постраничного вывода — TOP n.
"""
from datetime import datetime

import pyodbc

import config


def now():
    """Текущий момент для записи в БД."""
    return datetime.now()


def get_conn():
    return pyodbc.connect(config.mssql_connection_string(), timeout=15)


def _to_dicts(cursor, rows):
    cols = [c[0] for c in cursor.description]
    return [dict(zip(cols, row)) for row in rows]


def query(sql, params=()):
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute(sql, params)
        return _to_dicts(cur, cur.fetchall())
    finally:
        conn.close()


def query_one(sql, params=()):
    rows = query(sql, params)
    return rows[0] if rows else None


def execute(sql, params=()):
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute(sql, params)
        affected = cur.rowcount
        conn.commit()
        return affected
    finally:
        conn.close()


def insert(sql, params=()):
    """Выполняет INSERT и возвращает id новой записи."""
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute('SET NOCOUNT ON; ' + sql + '; SELECT CAST(SCOPE_IDENTITY() AS INT) AS new_id;', params)
        new_id = int(cur.fetchone()[0])
        conn.commit()
        return new_id
    finally:
        conn.close()


def limit(sql, n):
    """Добавляет к запросу ограничение числа строк."""
    return sql.replace('SELECT', f'SELECT TOP {n}', 1)


def like(fields, term):
    pattern = f'%{term}%'
    clause = ' OR '.join(f'LOWER({f}) LIKE LOWER(?)' for f in fields)
    return clause, [pattern] * len(fields)


def check_connection():
    try:
        get_conn().close()
        return True, ''
    except Exception as exc:
        return False, str(exc)
