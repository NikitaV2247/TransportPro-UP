"""Географические расчёты TransportPro.

Расстояние считается по формуле гаверсинуса (расстояние по дуге
земного шара между двумя точками, заданными широтой и долготой).
Для перехода к ожидаемому пробегу автомобиля применяется поправочный
коэффициент ROAD_FACTOR из config.py (дороги длиннее прямой линии).
"""
import math

import config

EARTH_RADIUS_KM = 6371.0


def haversine(lat1, lng1, lat2, lng2):
    """Расстояние между двумя точками в километрах."""
    if None in (lat1, lng1, lat2, lng2):
        return None
    rlat1, rlng1, rlat2, rlng2 = map(math.radians, (lat1, lng1, lat2, lng2))
    dlat = rlat2 - rlat1
    dlng = rlng2 - rlng1
    a = math.sin(dlat / 2) ** 2 + math.cos(rlat1) * math.cos(rlat2) * math.sin(dlng / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def road_distance(lat1, lng1, lat2, lng2):
    """Оценка расстояния перевозки по дороге (км, округление до 0.1)."""
    direct = haversine(lat1, lng1, lat2, lng2)
    if direct is None:
        return None
    return round(direct * config.ROAD_FACTOR, 1)


def nearest_warehouse(lat, lng, warehouses):
    """Ближайший склад к точке.

    warehouses — список словарей с ключами id, name, latitude, longitude.
    Возвращает (склад, расстояние_км) или (None, None), если подходящих
    складов с координатами нет.
    """
    best, best_km = None, None
    for wh in warehouses:
        km = haversine(lat, lng, wh.get('latitude'), wh.get('longitude'))
        if km is not None and (best_km is None or km < best_km):
            best, best_km = wh, km
    return best, (round(best_km, 1) if best_km is not None else None)
