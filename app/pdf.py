"""Выходная документация TransportPro: заказ-наряд в формате PDF (reportlab).

Повторяет разделы docx-версии (app/docs.py): сведения о заказе и расчёт
стоимости с суммой прописью.

Кириллица не входит в базовые шрифты PDF, поэтому подключается системный
TTF: DejaVuSans на Linux, arial/times на Windows — первый найденный.
"""
import io
import os
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Paragraph, SimpleDocTemplate, Spacer,
                                Table, TableStyle)

from app.docs import _fmt_date, _fmt_num, _order_rows, money_in_words

_FONT_CANDIDATES = [
    ('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
     '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'),
    ('/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf',
     '/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf'),
    ('C:/Windows/Fonts/arial.ttf', 'C:/Windows/Fonts/arialbd.ttf'),
    ('C:/Windows/Fonts/times.ttf', 'C:/Windows/Fonts/timesbd.ttf'),
    ('/Library/Fonts/Arial.ttf', '/Library/Fonts/Arial Bold.ttf'),
]


def _register_font():
    """Подключает TTF с кириллицей; True, если шрифт найден."""
    for regular, bold in _FONT_CANDIDATES:
        if os.path.isfile(regular) and (bold is None or os.path.isfile(bold)):
            pdfmetrics.registerFont(TTFont('DocFont', regular))
            pdfmetrics.registerFont(TTFont('DocFont-Bold', bold or regular))
            return True
    return False


def build_order_pdf(item):
    """Собирает заказ-наряд по заказу и возвращает байты PDF-файла."""
    if not _register_font():
        raise ValueError('Не найден шрифт с кириллицей (нужен DejaVuSans или arial.ttf)')

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4,
        leftMargin=2.2 * cm, rightMargin=1.6 * cm, topMargin=1.8 * cm, bottomMargin=1.8 * cm,
        title=f'Заказ-наряд {item["order_number"]}')

    st = ParagraphStyle('p', fontName='DocFont', fontSize=11, leading=15)
    stb = ParagraphStyle('pb', parent=st, fontName='DocFont-Bold')
    sth = ParagraphStyle('ph', parent=stb, fontSize=13, alignment=TA_CENTER)
    sti = ParagraphStyle('pi', parent=st, fontSize=10, alignment=TA_CENTER)
    stt = ParagraphStyle('pt', parent=stb, fontSize=14, alignment=TA_CENTER)

    story = [
        Paragraph('Транспортная компания «TransportPro»', sth),
        Paragraph('система управления перевозками', sti),
        Spacer(1, 14),
        Paragraph(f'ЗАКАЗ-НАРЯД № {escape(item["order_number"])}', stt),
        Paragraph(f'на перевозку груза от {_fmt_date(item["created_at"])} г.', sti),
        Spacer(1, 14),
        Paragraph('1. Сведения о заказе', stb),
    ]

    data = [[Paragraph(f'<b>{escape(label)}:</b>', st), Paragraph(escape(str(value)), st)]
            for label, value in _order_rows(item)]
    table = Table(data, colWidths=[5.8 * cm, 11.4 * cm])
    table.setStyle(TableStyle([
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
    ]))
    story.append(table)
    story.append(Spacer(1, 12))
    story.append(Paragraph('2. Стоимость услуги', stb))
    story.append(Paragraph(
        f'Стоимость перевозки рассчитана по формуле: масса груза × расстояние × тариф '
        f'+ приём заказа, то есть {_fmt_num(item["weight_kg"], 2)} кг × '
        f'{_fmt_num(item["distance_km"], 1)} км × 0,012 руб. + 500,00 руб. = '
        f'{_fmt_num(item["price"])} руб.', st))
    story.append(Paragraph(f'Сумма прописью: {money_in_words(item["price"])}.', st))
    if item.get('comment'):
        story.append(Paragraph(f'Особые условия: {escape(item["comment"])}.', sti))

    doc.build(story)
    return buffer.getvalue()
