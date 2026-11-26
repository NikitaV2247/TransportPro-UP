"""Выходная документация TransportPro (учебная практика).

Формирует печатный документ к заказу — заказ-наряд на перевозку груза.
Поддерживаются три формата: Microsoft Word (docx, python-docx), PDF
(reportlab, см. app/pdf.py) и текстовый (txt, build_order_txt ниже).
Документ состоит из двух разделов: сведения о заказе и расчёт стоимости.
Документ собирается в памяти и отдаётся браузеру файлом на скачивание.
"""
import io
from datetime import datetime

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt

# ------------------------------------------------------------ числа словами

_ONES_M = ['', 'один', 'два', 'три', 'четыре', 'пять', 'шесть', 'семь',
           'восемь', 'девять']
_ONES_F = ['', 'одна', 'две', 'три', 'четыре', 'пять', 'шесть', 'семь',
           'восемь', 'девять']
_TEENS = ['', 'одиннадцать', 'двенадцать', 'тринадцать', 'четырнадцать',
          'пятнадцать', 'шестнадцать', 'семнадцать', 'восемнадцать',
          'девятнадцать']
_TENS = ['', '', 'двадцать', 'тридцать', 'сорок', 'пятьдесят', 'шестьдесят',
         'семьдесят', 'восемьдесят', 'девяносто']
_HUNDREDS = ['', 'сто', 'двести', 'триста', 'четыреста', 'пятьсот',
             'шестьсот', 'семьсот', 'восемьсот', 'девятьсот']
_GROUP_FORMS = {
    0: ('рубль', 'рубля', 'рублей'),
    1: ('тысяча', 'тысячи', 'тысяч'),
    2: ('миллион', 'миллиона', 'миллионов'),
}


def _triplet_words(n, feminine):
    """Число от 0 до 999 словами (feminine — для групп «тысяча»)."""
    words = []
    hundreds = n // 100
    rest = n % 100
    if hundreds:
        words.append(_HUNDREDS[hundreds])
    if 10 < rest < 20:
        words.append(_TEENS[rest - 10])
    else:
        tens = rest // 10
        ones = rest % 10
        if tens == 1:
            words.append('десять')
        elif tens >= 2:
            words.append(_TENS[tens])
        if ones:
            words.append(_ONES_F[ones] if feminine else _ONES_M[ones])
    return words


def _pick_form(n, forms):
    if n % 10 == 1 and n % 100 != 11:
        return forms[0]
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return forms[1]
    return forms[2]


def money_in_words(value):
    """Сумма прописью для документов: «Две тысячи триста рубля 00 копеек»."""
    total = round(float(value) * 100)
    rubles, kopecks = divmod(int(total), 100)
    if rubles == 0:
        words = ['ноль рублей']
    else:
        words = []
        groups = []
        n = rubles
        while n:
            groups.append(n % 1000)
            n //= 1000
        for i in range(len(groups) - 1, -1, -1):
            part = groups[i]
            if part == 0:
                continue
            feminine = i == 1  # тысячи
            words += _triplet_words(part, feminine)
            words.append(_pick_form(part, _GROUP_FORMS[i]))
        if rubles % 1000 == 0:
            # круглые суммы: группа рублей пуста, но слово «рублей» нужно
            words.append(_pick_form(rubles, _GROUP_FORMS[0]))
        words[0] = words[0].capitalize()
    kopeck_form = _pick_form(kopecks, ('копейка', 'копейки', 'копеек'))
    return f"{' '.join(words)} {kopecks:02d} {kopeck_form}"


# ------------------------------------------------------------ утилиты текста

def _fmt_num(value, decimals=2):
    return f'{float(value):,.{decimals}f}'.replace(',', ' ').replace('.', ',')


def _fmt_date(value):
    if isinstance(value, datetime):
        return value.strftime('%d.%m.%Y')
    return datetime.strptime(str(value)[:19], '%Y-%m-%d %H:%M:%S').strftime('%d.%m.%Y')


def _set_cell(cell, text, bold=False, width=None, align=None):
    if width is not None:
        cell.width = width
    p = cell.paragraphs[0]
    p.text = ''
    run = p.add_run(text)
    run.bold = bold
    if align is not None:
        p.alignment = align


def _para(doc, text, bold=False, italic=False, align=None, size=None,
          space_after=6):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(space_after)
    run = p.add_run(text)
    run.bold = bold
    run.italic = italic
    if size:
        run.font.size = Pt(size)
    if align is not None:
        p.alignment = align
    return p


def _heading(doc, text):
    _para(doc, text, bold=True, space_after=8)


# ------------------------------------------------------------ документ

def build_order_docx(item):
    """Собирает заказ-наряд по заказу и возвращает байты docx-файла.

    item — словарь с данными заказа, клиентом, водителем, ТС,
    грузом и терминалом (см. маршрут orders_docx).
    """
    doc = Document()

    section = doc.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.left_margin, section.right_margin = Cm(2.2), Cm(1.6)
    section.top_margin, section.bottom_margin = Cm(1.8), Cm(1.8)

    normal = doc.styles['Normal']
    normal.font.name = 'Times New Roman'
    normal.font.size = Pt(12)
    normal.paragraph_format.space_after = Pt(6)

    # шапка
    _para(doc, 'Транспортная компания «TransportPro»', bold=True, size=13,
          align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2)
    _para(doc, 'система управления перевозками',
          italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=14)

    _para(doc, f"ЗАКАЗ-НАРЯД № {item['order_number']}", bold=True, size=14,
          align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2)
    _para(doc, f"на перевозку груза от {_fmt_date(item['created_at'])} г.",
          italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=14)

    # 1. Сведения о заказе
    _heading(doc, '1. Сведения о заказе')
    rows = _order_rows(item)
    table = doc.add_table(rows=len(rows), cols=2)
    table.style = 'Table Grid'
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, (label, value) in enumerate(rows):
        _set_cell(table.rows[i].cells[0], label, bold=True, width=Cm(5.8))
        _set_cell(table.rows[i].cells[1], str(value), width=Cm(11.4))
        for c in table.rows[i].cells:
            c.paragraphs[0].paragraph_format.space_after = Pt(2)

    # 2. Стоимость услуги
    _heading(doc, '2. Стоимость услуги')
    _para(doc,
          f"Стоимость перевозки рассчитана по формуле: масса груза × расстояние × тариф "
          f"+ приём заказа, то есть {_fmt_num(item['weight_kg'], 2)} кг × "
          f"{_fmt_num(item['distance_km'], 1)} км × 0,012 руб. + 500,00 руб. = "
          f"{_fmt_num(item['price'])} руб.")
    _para(doc, f"Сумма прописью: {money_in_words(item['price'])}.")
    if item.get('comment'):
        _para(doc, f"Особые условия: {item['comment']}.", italic=True)

    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


def build_order_txt(item):
    """Текстовая версия заказ-наряда (txt) с теми же двумя разделами."""
    rows = _order_rows(item)
    width = 78
    lines = []

    def line(text=''):
        lines.append(text)

    line('Транспортная компания «TransportPro»'.center(width).rstrip())
    line('система управления перевозками'.center(width).rstrip())
    line()
    line(f'ЗАКАЗ-НАРЯД № {item["order_number"]}'.center(width).rstrip())
    line(f'на перевозку груза от {_fmt_date(item["created_at"])} г.'.center(width).rstrip())
    line('=' * width)
    line('1. СВЕДЕНИЯ О ЗАКАЗЕ')
    for label, value in rows:
        line(f'  {label + ":":<26}{value}')
    line('=' * width)
    line('2. СТОИМОСТЬ УСЛУГИ')
    line(f'  Расчёт: масса × расстояние × тариф + приём заказа, то есть '
         f'{_fmt_num(item["weight_kg"], 2)} кг × {_fmt_num(item["distance_km"], 1)} км × '
         f'0,012 руб. + 500,00 руб. = {_fmt_num(item["price"])} руб.')
    line(f'  Сумма прописью: {money_in_words(item["price"])}.')
    if item.get('comment'):
        line(f'  Особые условия: {item["comment"]}.')
    return '\n'.join(lines)


def _order_rows(item):
    """Список строк «Название — значение» для таблицы сведений о заказе."""
    rows = [
        ('Заказчик', item['client_name']),
        ('Маршрут перевозки',
         f"{item['origin']} — {item['destination']}"),
        ('Терминал отгрузки', _join_two(item.get('warehouse_name'),
                                        item.get('warehouse_address'))),
        ('Тип груза', item.get('product_name') or 'не указан'),
        ('Масса груза', f"{_fmt_num(item['weight_kg'])} кг"),
        ('Расстояние перевозки', f"{_fmt_num(item['distance_km'], 1)} км"),
        ('Водитель', item.get('driver_name') or 'не назначен'),
        ('Транспортное средство',
         _join_two(item.get('plate_number'), item.get('model')) or 'не назначено'),
        ('Статус заказа', item['status']),
        ('Стоимость перевозки', f"{_fmt_num(item['price'])} руб."),
    ]
    if item.get('client_phone'):
        rows.insert(1, ('Телефон заказчика', item['client_phone']))
    return rows


def _join_two(first, second):
    """«Значение (уточнение)» или пустая строка, если оба значения пусты."""
    first = (first or '').strip()
    second = (second or '').strip()
    if first and second:
        return f'{first} ({second})'
    return first or second
