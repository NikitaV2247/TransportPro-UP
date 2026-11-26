IF DB_ID(N'TransportPro') IS NULL
    CREATE DATABASE [TransportPro];
GO

USE [TransportPro];
GO

IF OBJECT_ID(N'dbo.registration_requests', N'U') IS NOT NULL DROP TABLE dbo.registration_requests;
IF OBJECT_ID(N'dbo.order_history', N'U') IS NOT NULL DROP TABLE dbo.order_history;
IF OBJECT_ID(N'dbo.orders', N'U') IS NOT NULL DROP TABLE dbo.orders;
IF OBJECT_ID(N'dbo.drivers', N'U') IS NOT NULL DROP TABLE dbo.drivers;
IF OBJECT_ID(N'dbo.clients', N'U') IS NOT NULL DROP TABLE dbo.clients;
IF OBJECT_ID(N'dbo.vehicles', N'U') IS NOT NULL DROP TABLE dbo.vehicles;
IF OBJECT_ID(N'dbo.products', N'U') IS NOT NULL DROP TABLE dbo.products;
IF OBJECT_ID(N'dbo.warehouses', N'U') IS NOT NULL DROP TABLE dbo.warehouses;
IF OBJECT_ID(N'dbo.users', N'U') IS NOT NULL DROP TABLE dbo.users;
IF OBJECT_ID(N'dbo.vw_revenue_by_month', N'V') IS NOT NULL DROP VIEW dbo.vw_revenue_by_month;
GO

CREATE TABLE dbo.users (
    id            INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
    username      NVARCHAR(50)  NOT NULL UNIQUE,
    password_hash NVARCHAR(255) NOT NULL,
    full_name     NVARCHAR(120) NOT NULL,
    phone         NVARCHAR(30)  NULL,
    email         NVARCHAR(100) NULL,
    role          NVARCHAR(20)  NOT NULL
        CONSTRAINT CK_users_role CHECK (role IN (N'admin', N'user', N'driver')),
    created_at    DATETIME NOT NULL DEFAULT GETDATE()
);
GO

CREATE TABLE dbo.clients (
    id             INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
    user_id        INT NULL,
    name           NVARCHAR(150) NOT NULL,
    contact_person NVARCHAR(120) NULL,
    phone          NVARCHAR(30)  NULL,
    email          NVARCHAR(100) NULL,
    address        NVARCHAR(200) NULL,
    created_at     DATETIME NOT NULL DEFAULT GETDATE(),
    CONSTRAINT FK_clients_user FOREIGN KEY (user_id)
        REFERENCES dbo.users (id) ON DELETE SET NULL
);
GO

CREATE TABLE dbo.vehicles (
    id           INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
    plate_number NVARCHAR(20)  NOT NULL UNIQUE,
    model        NVARCHAR(80)  NOT NULL,
    capacity_kg  DECIMAL(10,2) NOT NULL,
    status       NVARCHAR(20)  NOT NULL CONSTRAINT CK_vehicles_status DEFAULT N'Свободен'
        CONSTRAINT CK_vehicles_status_check CHECK (status IN (N'Свободен', N'В рейсе', N'В ремонте'))
);
GO

CREATE TABLE dbo.drivers (
    id             INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
    user_id        INT NULL,
    full_name      NVARCHAR(120) NOT NULL,
    license_number NVARCHAR(30)  NOT NULL UNIQUE,
    phone          NVARCHAR(30)  NULL,
    vehicle_id     INT NULL,
    status         NVARCHAR(20)  NOT NULL CONSTRAINT CK_drivers_status DEFAULT N'Свободен'
        CONSTRAINT CK_drivers_status_check CHECK (status IN (N'Свободен', N'В рейсе', N'В отпуске')),
    created_at     DATETIME NOT NULL DEFAULT GETDATE(),
    CONSTRAINT FK_drivers_user FOREIGN KEY (user_id)
        REFERENCES dbo.users (id) ON DELETE SET NULL,
    CONSTRAINT FK_drivers_vehicle FOREIGN KEY (vehicle_id)
        REFERENCES dbo.vehicles (id)
);
GO

CREATE TABLE dbo.products (
    id    INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
    name  NVARCHAR(150) NOT NULL,
    unit  NVARCHAR(20)  NOT NULL,
    price DECIMAL(12,2) NOT NULL
);
GO

CREATE TABLE dbo.warehouses (
    id        INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
    name      NVARCHAR(120) NOT NULL,
    address   NVARCHAR(200) NULL,
    latitude  DECIMAL(9,6)  NULL,
    longitude DECIMAL(9,6)  NULL
);
GO

CREATE TABLE dbo.orders (
    id           INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
    order_number NVARCHAR(20)  NOT NULL UNIQUE,
    client_id    INT           NOT NULL,
    driver_id    INT           NULL,
    vehicle_id   INT           NULL,
    origin       NVARCHAR(150) NOT NULL,
    destination  NVARCHAR(150) NOT NULL,
    distance_km  DECIMAL(10,1) NOT NULL,
    weight_kg    DECIMAL(10,2) NOT NULL,
    price        DECIMAL(12,2) NOT NULL,
    status       NVARCHAR(20)  NOT NULL CONSTRAINT CK_orders_status DEFAULT N'Ожидание'
        CONSTRAINT CK_orders_status_check CHECK
            (status IN (N'Ожидание', N'В пути', N'Доставлен', N'Завершён', N'Отменён')),
    product_id   INT           NULL,
    warehouse_id INT           NULL,
    comment      NVARCHAR(300) NULL,
    dest_lat     DECIMAL(9,6)  NULL,
    dest_lng     DECIMAL(9,6)  NULL,
    created_at   DATETIME      NOT NULL DEFAULT GETDATE(),
    updated_at   DATETIME      NULL,

    CONSTRAINT FK_orders_client    FOREIGN KEY (client_id)    REFERENCES dbo.clients (id),
    CONSTRAINT FK_orders_driver    FOREIGN KEY (driver_id)    REFERENCES dbo.drivers (id),
    CONSTRAINT FK_orders_vehicle   FOREIGN KEY (vehicle_id)   REFERENCES dbo.vehicles (id),
    CONSTRAINT FK_orders_product   FOREIGN KEY (product_id)   REFERENCES dbo.products (id),
    CONSTRAINT FK_orders_warehouse FOREIGN KEY (warehouse_id) REFERENCES dbo.warehouses (id)
);
GO

CREATE TABLE dbo.order_history (
    id         INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
    order_id   INT           NOT NULL,
    status     NVARCHAR(20)  NOT NULL,
    comment    NVARCHAR(300) NULL,
    user_id    INT           NULL,
    created_at DATETIME      NOT NULL DEFAULT GETDATE(),

    CONSTRAINT FK_history_order FOREIGN KEY (order_id) REFERENCES dbo.orders (id) ON DELETE CASCADE,
    CONSTRAINT FK_history_user  FOREIGN KEY (user_id)  REFERENCES dbo.users (id)
);
GO

CREATE TABLE dbo.registration_requests (
    id             INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
    username       NVARCHAR(50)  NOT NULL,
    password_hash  NVARCHAR(255) NOT NULL,
    full_name      NVARCHAR(120) NOT NULL,
    phone          NVARCHAR(30)  NULL,
    email          NVARCHAR(100) NULL,
    role           NVARCHAR(20)  NOT NULL
        CONSTRAINT CK_reg_role CHECK (role IN (N'user', N'driver')),
    license_number NVARCHAR(30)  NULL,
    status         NVARCHAR(20)  NOT NULL CONSTRAINT CK_reg_status DEFAULT N'Ожидание'
        CONSTRAINT CK_reg_status_check CHECK (status IN (N'Ожидание', N'Принята', N'Отклонена')),
    created_at     DATETIME      NOT NULL DEFAULT GETDATE(),
    reviewed_by    INT           NULL,
    reviewed_at    DATETIME      NULL,

    CONSTRAINT FK_reg_reviewer FOREIGN KEY (reviewed_by) REFERENCES dbo.users (id)
);
GO

CREATE INDEX IX_orders_client  ON dbo.orders (client_id);
CREATE INDEX IX_orders_driver  ON dbo.orders (driver_id);
CREATE INDEX IX_orders_status  ON dbo.orders (status);
CREATE INDEX IX_history_order  ON dbo.order_history (order_id);
CREATE INDEX IX_reg_status     ON dbo.registration_requests (status);
CREATE INDEX IX_clients_user   ON dbo.clients (user_id);
CREATE INDEX IX_drivers_user   ON dbo.drivers (user_id);
CREATE UNIQUE INDEX UX_clients_user ON dbo.clients (user_id) WHERE user_id IS NOT NULL;
CREATE UNIQUE INDEX UX_drivers_user ON dbo.drivers (user_id) WHERE user_id IS NOT NULL;
GO

CREATE VIEW dbo.vw_revenue_by_month
AS
SELECT
    FORMAT(created_at, 'yyyy-MM') AS month_key,
    COUNT(*)                      AS orders_done,
    SUM(price)                    AS revenue
FROM dbo.orders
WHERE status = N'Завершён'
GROUP BY FORMAT(created_at, 'yyyy-MM');
GO

INSERT INTO dbo.users (username, password_hash, full_name, phone, email, role, created_at) VALUES
(N'admin',   N'pbkdf2:sha256:600000$2eXa6LsJQndW9NfX$fb505a4f4a492d81d4209947e87175d6296f9949f5162950d3d2413b01103fcc', N'Администратор Системы',   N'+7 (495) 100-00-01', N'admin@transportpro.ru',  N'admin',  CAST('20260801 09:00:00' AS DATETIME)),
(N'user1',   N'pbkdf2:sha256:1000000$isf7oqXAyVvbHHuu$a5564e7ad907d5de47559dc736c27a848cc1759b4f09dd32966a027521dcd728', N'Соколова Марина Ильинична', N'+7 (495) 120-33-44', N'info@romashka.ru',     N'user',   CAST('20260805 11:00:00' AS DATETIME)),
(N'user2',   N'pbkdf2:sha256:1000000$OGX9Pv9LRQ1jfsVF$3d98a5dab8fa549a7d5d00fc05f2aa8a7a75cca256f19ae43ade69256677c308', N'Лебедева Ольга Дмитриевна', N'+7 (495) 981-22-77', N'logist@promtech.ru',   N'user',   CAST('20260812 10:15:00' AS DATETIME)),
(N'driver1', N'pbkdf2:sha256:1000000$R5yvRnpjLcVJ8eGJ$337e6efb294bf3f9b18492b97d621d2898f19d2c2e95cb7bcb40eaceeaf47a62', N'Иванов Сергей Петрович',    N'+7 (916) 301-45-67', NULL,                    N'driver', CAST('20260801 10:00:00' AS DATETIME)),
(N'driver2', N'pbkdf2:sha256:1000000$KwRYT75JY5eGg4Ng$36174e8989dc4cd94f4e51d31d1ad3cd6750bbd6abfdb459f8c0928f52b47130', N'Петров Дмитрий Алексеевич', N'+7 (925) 118-22-90', NULL,                    N'driver', CAST('20260801 10:10:00' AS DATETIME));

INSERT INTO dbo.clients (user_id, name, contact_person, phone, email, address, created_at) VALUES
(2, N'ООО «Ромашка»',   N'Соколова Марина Ильинична', N'+7 (495) 120-33-44', N'info@romashka.ru',   N'г. Москва, ул. Заводская, 8',     CAST('20260805 11:00:00' AS DATETIME)),
(3, N'АО «ПромТех»',    N'Лебедева Ольга Дмитриевна', N'+7 (495) 981-22-77', N'logist@promtech.ru', N'г. Москва, ш. Энтузиастов, 31',   CAST('20260812 10:15:00' AS DATETIME)),
(NULL, N'ООО «СтройТорг»',  N'Гаврилов Пётр Егорович',  N'+7 (812) 445-90-10', N'sales@stroytorg.ru', N'г. Санкт-Петербург, пр. Энергетиков, 59', CAST('20260806 12:30:00' AS DATETIME)),
(NULL, N'ИП Ковалёв А.С.',  N'Ковалёв Артём Сергеевич', N'+7 (903) 780-56-21', N'kovalev.as@mail.ru', N'г. Тула, ул. Пролетарская, 14',   CAST('20260810 14:00:00' AS DATETIME)),
(NULL, N'ООО «ФудМаркет»',  N'Титов Роман Валерьевич',  N'+7 (499) 210-44-88', N'zakaz@foodmarket.ru',N'г. Москва, ул. Продовольственная, 3', CAST('20260815 16:45:00' AS DATETIME)),
(NULL, N'ООО «ЭлектроБыт»', N'Никитина Вера Павловна',  N'+7 (861) 290-13-56', N'office@electrobyt.ru',N'г. Краснодар, ул. Красная, 152', CAST('20260820 09:50:00' AS DATETIME));

INSERT INTO dbo.vehicles (plate_number, model, capacity_kg, status) VALUES
(N'А123ВС777', N'ГАЗель NEXT',  1500.00,  N'Свободен'),
(N'В456ЕК777', N'МАЗ 4371',     4500.00,  N'Свободен'),
(N'Е789МН750', N'КАМАЗ 5320',   8000.00,  N'Свободен'),
(N'К321ХО777', N'Volvo FH16',   20000.00, N'Свободен'),
(N'М654РТ780', N'ГАЗель NEXT',  1500.00,  N'В рейсе'),
(N'Н987УА750', N'Scania R450',  22000.00, N'В рейсе');

INSERT INTO dbo.drivers (user_id, full_name, license_number, phone, vehicle_id, status, created_at) VALUES
(4, N'Иванов Сергей Петрович',    N'77 12 345678', N'+7 (916) 301-45-67', NULL, N'Свободен', CAST('20260801 10:00:00' AS DATETIME)),
(5, N'Петров Дмитрий Алексеевич', N'77 25 118934', N'+7 (925) 118-22-90', NULL, N'Свободен', CAST('20260801 10:10:00' AS DATETIME)),
(NULL, N'Сидоров Николай Иванович',  N'50 41 907311', N'+7 (906) 744-18-32', NULL, N'Свободен', CAST('20260802 09:00:00' AS DATETIME)),
(NULL, N'Кузнецов Андрей Викторович',N'77 03 662845', N'+7 (985) 620-74-19', NULL, N'Свободен', CAST('20260802 09:10:00' AS DATETIME)),
(NULL, N'Смирнов Павел Олегович',    N'99 18 530176', N'+7 (903) 155-38-04', NULL, N'Свободен', CAST('20260802 09:20:00' AS DATETIME)),
(NULL, N'Волков Игорь Анатольевич',  N'78 07 244958', N'+7 (921) 930-86-75', NULL, N'В рейсе',  CAST('20260802 09:30:00' AS DATETIME));

INSERT INTO dbo.warehouses (name, address, latitude, longitude) VALUES
(N'Терминал «Центральный»', N'г. Москва, ул. Складская, 1',          55.755800, 37.617300),
(N'Терминал «Северный»',    N'г. Санкт-Петербург, Выборгское ш., 15', 60.021200, 30.391400),
(N'Терминал «Южный»',       N'г. Краснодар, ул. Промышленная, 42',    45.035500, 38.975300);

INSERT INTO dbo.products (name, unit, price) VALUES
(N'Бытовая техника',      N'шт', 500.00),
(N'Продукты питания',     N'кг', 50.00),
(N'Стройматериалы',       N'кг', 30.00),
(N'Мебель',               N'шт', 400.00),
(N'Одежда и текстиль',    N'кг', 80.00),
(N'Хрупкие товары',       N'шт', 250.00);

INSERT INTO dbo.orders
(order_number, client_id, driver_id, vehicle_id, origin, destination, distance_km, weight_kg, price, status, product_id, warehouse_id, comment, dest_lat, dest_lng, created_at, updated_at) VALUES
(N'TP-2026-0001', 1, 1, 1, N'г. Москва',          N'г. Санкт-Петербург', 710.0,  1200.00, 10724.00, N'Завершён', 2, 1, NULL, 59.939800, 30.314600, CAST('20260901 10:30:00' AS DATETIME), CAST('20260903 18:00:00' AS DATETIME)),
(N'TP-2026-0002', 3, 3, 3, N'г. Москва',          N'г. Казань',          820.0,  8000.00, 79220.00, N'Завершён', 3, 1, N'Стройматериалы в обрешётке', 55.796300, 49.108800, CAST('20260903 09:15:00' AS DATETIME), CAST('20260905 15:30:00' AS DATETIME)),
(N'TP-2026-0003', 5, 2, 2, N'г. Москва',          N'г. Нижний Новгород', 420.0,  3500.00, 18140.00, N'Завершён', 1, 1, NULL, 56.326900, 44.005900, CAST('20260907 13:40:00' AS DATETIME), CAST('20260908 12:00:00' AS DATETIME)),
(N'TP-2026-0004', 2, 6, 6, N'г. Санкт-Петербург', N'г. Мурманск',       1430.0,  4200.00, 72572.00, N'В пути',   2, 2, N'Срочная доставка', 68.958500, 33.082700, CAST('20261007 07:45:00' AS DATETIME), CAST('20261007 09:00:00' AS DATETIME)),
(N'TP-2026-0005', 4, 4, 4, N'г. Тула',            N'г. Москва',          180.0,  6000.00, 13400.00, N'Доставлен',3, 3, NULL, 55.755800, 37.617300, CAST('20261010 11:20:00' AS DATETIME), CAST('20261011 17:40:00' AS DATETIME)),
(N'TP-2026-0006', 6, NULL, NULL, N'г. Краснодар',  N'г. Ростов-на-Дону',  270.0,  5000.00, 16700.00, N'Ожидание', 1, 3, NULL, 47.235700, 39.701500, CAST('20260928 15:30:00' AS DATETIME), NULL),
(N'TP-2026-0007', 1, NULL, NULL, N'г. Москва',     N'г. Воронеж',         520.0,  2200.00, 14228.00, N'Ожидание', 5, 1, NULL, 51.672000, 39.184300, CAST('20261003 10:00:00' AS DATETIME), NULL),
(N'TP-2026-0008', 2, 5, 5, N'г. Москва',          N'г. Ярославль',       270.0,  1800.00,  6332.00, N'Отменён',  6, 1, N'Отменён клиентом', 57.626100, 39.884500, CAST('20261010 12:10:00' AS DATETIME), CAST('20261012 09:00:00' AS DATETIME)),
(N'TP-2026-0009', 1, NULL, NULL, N'г. Москва',     N'г. Тверь',           170.0,   950.00,  2438.00, N'Ожидание', 2, 1, NULL, 56.858700, 35.917600, CAST('20261014 16:25:00' AS DATETIME), NULL),
(N'TP-2026-0010', 5, 1, 1, N'г. Москва',          N'г. Сочи',           1600.0,  3000.00, 58400.00, N'В пути',   4, 1, N'Требуется верхняя загрузка', 43.585500, 39.723100, CAST('20261015 09:50:00' AS DATETIME), CAST('20261015 11:05:00' AS DATETIME));

INSERT INTO dbo.order_history (order_id, status, comment, user_id, created_at) VALUES
(1, N'Ожидание',  N'Заказ создан клиентом',              2, CAST('20260901 10:30:00' AS DATETIME)),
(1, N'В пути',    N'Назначен водитель: Иванов С.П.',     1, CAST('20260901 12:00:00' AS DATETIME)),
(1, N'Доставлен', N'Водитель отметил доставку',          4, CAST('20260903 16:30:00' AS DATETIME)),
(1, N'Завершён',  N'Клиент получил груз',                2, CAST('20260903 18:00:00' AS DATETIME)),
(2, N'Ожидание',  N'Заказ создан клиентом',              1, CAST('20260903 09:15:00' AS DATETIME)),
(2, N'В пути',    N'Назначен водитель: Сидоров Н.И.',    1, CAST('20260903 11:00:00' AS DATETIME)),
(2, N'Доставлен', N'Водитель отметил доставку',          1, CAST('20260905 14:00:00' AS DATETIME)),
(2, N'Завершён',  N'Клиент получил груз',                1, CAST('20260905 15:30:00' AS DATETIME)),
(3, N'Ожидание',  N'Заказ создан клиентом',              1, CAST('20260907 13:40:00' AS DATETIME)),
(3, N'В пути',    N'Назначен водитель: Петров Д.А.',     1, CAST('20260907 15:00:00' AS DATETIME)),
(3, N'Доставлен', N'Водитель отметил доставку',          5, CAST('20260908 10:30:00' AS DATETIME)),
(3, N'Завершён',  N'Клиент получил груз',                1, CAST('20260908 12:00:00' AS DATETIME)),
(4, N'Ожидание',  N'Заказ создан клиентом',              3, CAST('20261007 07:45:00' AS DATETIME)),
(4, N'В пути',    N'Назначен водитель: Волков И.А.',     1, CAST('20261007 09:00:00' AS DATETIME)),
(5, N'Ожидание',  N'Заказ создан клиентом',              1, CAST('20261010 11:20:00' AS DATETIME)),
(5, N'В пути',    N'Назначен водитель: Кузнецов А.В.',   1, CAST('20261010 13:00:00' AS DATETIME)),
(5, N'Доставлен', N'Водитель отметил доставку',          1, CAST('20261011 17:40:00' AS DATETIME)),
(6, N'Ожидание',  N'Заказ создан клиентом',              1, CAST('20260928 15:30:00' AS DATETIME)),
(7, N'Ожидание',  N'Заказ создан клиентом',              2, CAST('20261003 10:00:00' AS DATETIME)),
(8, N'Ожидание',  N'Заказ создан клиентом',              3, CAST('20261010 12:10:00' AS DATETIME)),
(8, N'Отменён',   N'Отменён клиентом',                   3, CAST('20261012 09:00:00' AS DATETIME)),
(9, N'Ожидание',  N'Заказ создан клиентом',              2, CAST('20261014 16:25:00' AS DATETIME)),
(10, N'Ожидание', N'Заказ создан клиентом',              1, CAST('20261015 09:50:00' AS DATETIME)),
(10, N'В пути',   N'Назначен водитель: Иванов С.П.',     1, CAST('20261015 11:05:00' AS DATETIME));

INSERT INTO dbo.registration_requests
(username, password_hash, full_name, phone, email, role, license_number, status, created_at, reviewed_by, reviewed_at) VALUES
(N'driver3', N'pbkdf2:sha256:1000000$98IGmZedhjW7n0Ce$33569cfac076cfbf6fc49f78d8b9f277e11495449389f630273623c3806fb6b5', N'Орлов Виктор Сергеевич',   N'+7 (926) 512-77-41', N'orlov.v@mail.ru',     N'driver', N'77 88 445566', N'Ожидание',  CAST('20261016 14:20:00' AS DATETIME), NULL, NULL),
(N'driver4', N'pbkdf2:sha256:1000000$dUoF2oVnp9lXqQ4p$630c7b5efe78b81c8328acd23ff64d6acf4ac8fbb525ab2d71db32c97117c9c4', N'Белов Артём Игоревич',     N'+7 (903) 771-05-92', N'belov.a@mail.ru',     N'driver', N'50 12 908377', N'Отклонена', CAST('20261013 11:05:00' AS DATETIME), 1, CAST('20261013 18:40:00' AS DATETIME));
GO
