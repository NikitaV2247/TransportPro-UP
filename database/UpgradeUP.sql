-- ============================================================
-- TransportPro — миграция базы данных курсового проекта
-- до версии учебной практики (УП).
--
-- Добавляет координаты складов и точек доставки, которые
-- используются картой маршрута и подбором ближайшего терминала.
--
-- Порядок применения: SQL Server Management Studio -> Открыть файл
-- -> Выполнить (F5). Скрипт можно запускать повторно.
-- ============================================================

USE [TransportPro];
GO

-- 1. Координаты терминалов отгрузки
IF COL_LENGTH('dbo.warehouses', 'latitude') IS NULL
    ALTER TABLE dbo.warehouses ADD latitude DECIMAL(9,6) NULL;
IF COL_LENGTH('dbo.warehouses', 'longitude') IS NULL
    ALTER TABLE dbo.warehouses ADD longitude DECIMAL(9,6) NULL;
GO

-- 2. Координаты точки доставки в заказе
IF COL_LENGTH('dbo.orders', 'dest_lat') IS NULL
    ALTER TABLE dbo.orders ADD dest_lat DECIMAL(9,6) NULL;
IF COL_LENGTH('dbo.orders', 'dest_lng') IS NULL
    ALTER TABLE dbo.orders ADD dest_lng DECIMAL(9,6) NULL;
GO

-- 3. Координаты существующих терминалов (Москва / Санкт-Петербург / Краснодар)
UPDATE dbo.warehouses SET latitude = 55.755800, longitude = 37.617300
WHERE name = N'Терминал «Центральный»' AND latitude IS NULL;
UPDATE dbo.warehouses SET latitude = 60.021200, longitude = 30.391400
WHERE name = N'Терминал «Северный»' AND latitude IS NULL;
UPDATE dbo.warehouses SET latitude = 45.035500, longitude = 38.975300
WHERE name = N'Терминал «Южный»' AND latitude IS NULL;
GO

PRINT N'Миграция УП выполнена: добавлены координаты складов и заказов.';
GO
