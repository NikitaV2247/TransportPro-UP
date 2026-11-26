/* TransportPro — геоданные (учебная практика).
   Общие помощники для карт Яндекс (JS API ymaps 2.1): формула гаверсинуса,
   выбор точки доставки в форме заказа и показ маршрута в карточке.
   Интерфейс TPmap сохранён прежним, чтобы шаблоны не менялись. */
(function () {
  'use strict';

  function haversine(lat1, lng1, lat2, lng2) {
    var toRad = function (v) { return v * Math.PI / 180; };
    var dLat = toRad(lat2 - lat1);
    var dLng = toRad(lng2 - lng1);
    var a = Math.sin(dLat / 2) * Math.sin(dLat / 2) +
            Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) *
            Math.sin(dLng / 2) * Math.sin(dLng / 2);
    return 2 * 6371 * Math.asin(Math.sqrt(a));
  }

  function fmtKm(km) {
    return km.toLocaleString('ru-RU', { maximumFractionDigits: 1 }) + ' км';
  }

  var RU_CENTER = [55.7558, 37.6173];

  /* API подключается скриптом api-maps.yandex.ru/2.1 — инициализируем карты
     только после ymaps.ready(); без сети карта просто не появится. */
  function whenReady(fn) {
    if (!window.ymaps) return;
    ymaps.ready(fn);
  }

  function baseMap(id) {
    return new ymaps.Map(id, {
      center: RU_CENTER,
      zoom: 5,
      controls: ['zoomControl']
    });
  }

  /* --- Карта в форме заказа: выбор точки доставки --- */
  function initPicker(cfg) {
    whenReady(function () {
      var mapEl = document.getElementById(cfg.mapId);
      if (!mapEl) return;
      var map = baseMap(cfg.mapId);
      var warehouses = cfg.warehouses || [];
      var info = document.getElementById('mapInfo');
      var select = document.getElementById('warehouse_id');
      var latInput = document.getElementById('dest_lat');
      var lngInput = document.getElementById('dest_lng');
      var btnNearest = document.getElementById('useNearest');
      var btnCalc = document.getElementById('calcDistance');
      var distanceInput = document.getElementById('distance_km');
      var destMarker = null;

      warehouses.forEach(function (wh) {
        if (wh.lat === null || wh.lng === null) return;
        var placemark = new ymaps.Placemark([wh.lat, wh.lng], {
          hintContent: wh.name,
          balloonContent: '<b>' + wh.name + '</b><br>терминал отгрузки'
        }, { preset: 'islands#blueCircleDotIcon', iconColor: '#2563eb' });
        placemark.events.add('click', function () {
          if (select) { select.value = String(wh.id); updateInfo(); }
        });
        map.geoObjects.add(placemark);
      });

      function selectedWarehouse() {
        var id = select ? parseInt(select.value, 10) : 0;
        for (var i = 0; i < warehouses.length; i++) {
          if (warehouses[i].id === id) return warehouses[i];
        }
        return null;
      }

      function nearestWarehouse(lat, lng) {
        var best = null, bestKm = null;
        warehouses.forEach(function (wh) {
          if (wh.lat === null || wh.lng === null) return;
          var km = haversine(lat, lng, wh.lat, wh.lng);
          if (bestKm === null || km < bestKm) { best = wh; bestKm = km; }
        });
        return best ? { wh: best, km: bestKm } : null;
      }

      function updateInfo() {
        if (!info) return;
        var lat = latInput ? parseFloat(latInput.value) : NaN;
        var lng = lngInput ? parseFloat(lngInput.value) : NaN;
        if (!isFinite(lat) || !isFinite(lng)) {
          info.textContent = 'Точка доставки не отмечена — кликните по карте.';
          if (btnNearest) btnNearest.disabled = true;
          if (btnCalc) btnCalc.disabled = true;
          return;
        }
        var sel = selectedWarehouse();
        var near = nearestWarehouse(lat, lng);
        var parts = [];
        if (near) {
          parts.push('Ближайший терминал: ' + near.wh.name + ' (' + fmtKm(near.km) + ' по прямой)');
        }
        if (sel && sel.lat !== null) {
          var km = haversine(lat, lng, sel.lat, sel.lng);
          parts.push('От «' + sel.name + '» до точки: ' + fmtKm(km) + ' по прямой');
        } else {
          parts.push('Терминал отгрузки не выбран');
        }
        info.textContent = parts.join('. ') + '.';
        if (btnNearest) btnNearest.disabled = !near;
        if (btnCalc) btnCalc.disabled = !(sel && sel.lat !== null);
      }

      function setDestination(lat, lng) {
        if (destMarker) {
          destMarker.geometry.setCoordinates([lat, lng]);
        } else {
          destMarker = new ymaps.Placemark([lat, lng], {
            hintContent: 'Точка доставки',
            balloonContent: '<b>Точка доставки</b><br>перетащите, если нужно'
          }, { preset: 'islands#redCircleDotIcon', iconColor: '#e11d48', draggable: true });
          destMarker.events.add('dragend', function (e) {
            var coords = e.get('target').geometry.getCoordinates();
            setDestination(coords[0], coords[1]);
          });
          map.geoObjects.add(destMarker);
        }
        if (latInput) latInput.value = lat.toFixed(6);
        if (lngInput) lngInput.value = lng.toFixed(6);
        updateInfo();
      }

      map.events.add('click', function (e) {
        var coords = e.get('coords');
        if (coords) setDestination(coords[0], coords[1]);
      });

      if (btnNearest) {
        btnNearest.addEventListener('click', function () {
          var lat = parseFloat(latInput.value), lng = parseFloat(lngInput.value);
          var near = nearestWarehouse(lat, lng);
          if (near && select) {
            select.value = String(near.wh.id);
            updateInfo();
          }
        });
      }

      if (btnCalc) {
        btnCalc.addEventListener('click', function () {
          var sel = selectedWarehouse();
          if (!sel || sel.lat === null || !distanceInput) return;
          var lat = parseFloat(latInput.value), lng = parseFloat(lngInput.value);
          if (!isFinite(lat) || !isFinite(lng)) return;
          var road = Math.round(haversine(lat, lng, sel.lat, sel.lng) * cfg.roadFactor * 10) / 10;
          distanceInput.value = road.toFixed(1);
          distanceInput.dispatchEvent(new Event('input', { bubbles: true }));
          if (info) {
            info.textContent = 'Расстояние рассчитано по карте: ' + road.toFixed(1) +
              ' км (с учётом дорожного коэффициента ' + cfg.roadFactor + ').';
          }
        });
      }

      if (select) select.addEventListener('change', updateInfo);

      var points = [];
      warehouses.forEach(function (wh) {
        if (wh.lat !== null && wh.lng !== null) points.push([wh.lat, wh.lng]);
      });
      if (cfg.destLat && cfg.destLng) setDestination(cfg.destLat, cfg.destLng);
      if (points.length > 1) {
        map.setBounds([[Math.min.apply(null, points.map(function (p) { return p[0]; })),
                        Math.min.apply(null, points.map(function (p) { return p[1]; }))],
                       [Math.max.apply(null, points.map(function (p) { return p[0]; })),
                        Math.max.apply(null, points.map(function (p) { return p[1]; }))]],
                      { checkZoomRange: true, zoomMargin: 30 });
      } else if (cfg.destLat && cfg.destLng) {
        map.setCenter([cfg.destLat, cfg.destLng], 10);
      } else if (points.length === 1) {
        map.setCenter(points[0], 10);
      } else {
        map.setCenter(RU_CENTER, 5);
      }
      updateInfo();
    });
  }

  /* --- Карта маршрута в карточке заказа --- */
  function initRoute(cfg) {
    whenReady(function () {
      var mapEl = document.getElementById(cfg.mapId);
      if (!mapEl) return;
      var map = baseMap(cfg.mapId);
      var points = [];

      if (cfg.from) {
        map.geoObjects.add(new ymaps.Placemark([cfg.from.lat, cfg.from.lng], {
          hintContent: cfg.from.name,
          balloonContent: '<b>' + cfg.from.name + '</b><br>терминал отгрузки'
        }, { preset: 'islands#blueCircleDotIcon', iconColor: '#2563eb' }));
        points.push([cfg.from.lat, cfg.from.lng]);
      }
      if (cfg.to) {
        map.geoObjects.add(new ymaps.Placemark([cfg.to.lat, cfg.to.lng], {
          hintContent: cfg.to.name,
          balloonContent: '<b>' + cfg.to.name + '</b><br>точка доставки'
        }, { preset: 'islands#redCircleDotIcon', iconColor: '#e11d48' }));
        points.push([cfg.to.lat, cfg.to.lng]);
      }
      var line = new ymaps.Polyline(points, {}, {
        strokeColor: '2563ebCC', strokeWidth: 3, strokeStyle: 'shortdash' });
      map.geoObjects.add(line);
      var bounds = line.geometry.getBounds();
      if (points.length > 1 && bounds) {
        map.setBounds(bounds, { checkZoomRange: true, zoomMargin: 30 });
      } else if (points.length === 1) {
        map.setCenter(points[0], 10);
      }
    });
  }

  /* --- Мини-карта в форме склада: клик задаёт координаты --- */
  function initPickerFields(cfg) {
    whenReady(function () {
      var mapEl = document.getElementById(cfg.mapId);
      if (!mapEl) return;
      var map = baseMap(cfg.mapId);
      var latInput = document.getElementById('latitude');
      var lngInput = document.getElementById('longitude');
      var marker = null;

      function sync(lat, lng) {
        if (marker) {
          marker.geometry.setCoordinates([lat, lng]);
        } else {
          marker = new ymaps.Placemark([lat, lng], {
            hintContent: 'Координаты склада'
          }, { preset: 'islands#blueCircleDotIcon', iconColor: '#2563eb', draggable: true });
          marker.events.add('dragend', function (e) {
            var coords = e.get('target').geometry.getCoordinates();
            sync(coords[0], coords[1]);
          });
          map.geoObjects.add(marker);
        }
        latInput.value = lat.toFixed(6);
        lngInput.value = lng.toFixed(6);
      }

      map.events.add('click', function (e) {
        var coords = e.get('coords');
        if (coords) sync(coords[0], coords[1]);
      });

      var lat = parseFloat(latInput.value), lng = parseFloat(lngInput.value);
      if (isFinite(lat) && isFinite(lng)) {
        sync(lat, lng);
        map.setCenter([lat, lng], 12);
      } else {
        map.setCenter(RU_CENTER, 5);
      }
    });
  }

  window.TPmap = {
    haversine: haversine,
    fmtKm: fmtKm,
    initPicker: initPicker,
    initRoute: initRoute,
    initPickerFields: initPickerFields
  };
})();
