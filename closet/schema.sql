-- Digital Closet - CS348 Stage 2 schema (SQLite)
-- Run once:  sqlite3 closet.db < schema.sql
-- NOTE: SQLite only enforces foreign keys if every connection runs
--       PRAGMA foreign_keys = ON;   

PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS WearEvents;
DROP TABLE IF EXISTS OutfitItems;
DROP TABLE IF EXISTS Outfits;
DROP TABLE IF EXISTS Items;
DROP TABLE IF EXISTS Occasions;
DROP TABLE IF EXISTS Seasons;
DROP TABLE IF EXISTS Brands;
DROP TABLE IF EXISTS Colors;
DROP TABLE IF EXISTS Categories;

-- ---------- Lookup tables (these fill the drop-downs) ----------
CREATE TABLE Categories (
    id   INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE Colors (
    id   INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    hex  TEXT
);

CREATE TABLE Brands (
    id   INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE Seasons (
    id   INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE          -- Spring, Summer, Fall, Winter, All-season
);

CREATE TABLE Occasions (
    id   INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE          -- Casual, Work, Formal, Gym, Going out
);

-- ---------- Clothing items ----------
CREATE TABLE Items (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT    NOT NULL,
    category_id   INTEGER NOT NULL REFERENCES Categories(id),
    color_id      INTEGER NOT NULL REFERENCES Colors(id),
    brand_id      INTEGER          REFERENCES Brands(id),
    season_id     INTEGER NOT NULL REFERENCES Seasons(id),
    price         REAL    CHECK (price >= 0),
    purchase_date TEXT,                -- 'YYYY-MM-DD'
    image_url     TEXT
);

-- ---------- MAIN TABLE for Requirement 1 ----------
CREATE TABLE Outfits (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    name         TEXT    NOT NULL,
    occasion_id  INTEGER NOT NULL REFERENCES Occasions(id),
    season_id    INTEGER NOT NULL REFERENCES Seasons(id),
    rating       INTEGER CHECK (rating BETWEEN 1 AND 5),
    created_date TEXT    NOT NULL DEFAULT (date('now')),
    version      INTEGER NOT NULL DEFAULT 1   -- bumped on every edit (optimistic concurrency control)
);

-- Junction table: which items are in which outfit (like MeetingOrganizers)
CREATE TABLE OutfitItems (
    outfit_id INTEGER NOT NULL REFERENCES Outfits(id) ON DELETE CASCADE,
    item_id   INTEGER NOT NULL REFERENCES Items(id)   ON DELETE CASCADE,
    PRIMARY KEY (outfit_id, item_id)
);

-- Each time an outfit is worn
CREATE TABLE WearEvents (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    outfit_id INTEGER NOT NULL REFERENCES Outfits(id) ON DELETE CASCADE,
    date      TEXT    NOT NULL,        -- 'YYYY-MM-DD'
    weather   TEXT,
    notes     TEXT
);

-- ======================= Indexes (Stage 3) =======================
-- Primary keys are indexed automatically. In particular the OutfitItems primary key
-- (outfit_id, item_id) already serves "all items in outfit X" lookups
-- (my-outfits gallery, edit page, deleting an outfit's items).

-- 1. Items by category (+ color).
--    get_closet():   SELECT ... FROM Items WHERE category_id = ?           (outfit builder)
--    report():       WHERE i.category_id = ? [AND i.color_id = ?]           (closet insights filters)
CREATE INDEX idx_items_category_color ON Items(category_id, color_id);

-- 2. OutfitItems by item. The primary key starts with outfit_id, so it can't find
--    "which outfits contain item X". The report needs exactly that for every item:
--    report():       LEFT JOIN OutfitItems oi ON oi.item_id = i.id
CREATE INDEX idx_outfititems_item ON OutfitItems(item_id);

-- 3. WearEvents by outfit, then date. One index lookup finds an outfit's wears AND
--    range-scans only the ones inside the chosen dates:
--    report():       LEFT JOIN WearEvents w ON w.outfit_id = oi.outfit_id
--                                          AND w.date BETWEEN :start AND :end
--    Also used by ON DELETE CASCADE when an outfit is deleted.
CREATE INDEX idx_wearevents_outfit_date ON WearEvents(outfit_id, date);

-- ======================= Seed data =======================
INSERT INTO Categories (name) VALUES ('Top'),('Bottom'),('Shoes'),('Outerwear'),('Accessory');
INSERT INTO Colors (name, hex) VALUES
  ('Black','#000000'),('White','#FFFFFF'),('Navy','#1F2A44'),
  ('Beige','#D8C8A8'),('Olive','#6B6E3A'),('Red','#B22222'),('Gray','#888888');
INSERT INTO Brands (name) VALUES ('Uniqlo'),('Levi''s'),('Nike'),('Zara'),('Thrifted'),('H&M');
INSERT INTO Seasons (name) VALUES ('Spring'),('Summer'),('Fall'),('Winter'),('All-season');
INSERT INTO Occasions (name) VALUES ('Casual'),('Work'),('Formal'),('Gym'),('Going out');

INSERT INTO Items (name, category_id, color_id, brand_id, season_id, price, purchase_date) VALUES
  ('White oxford shirt',   1, 2, 1, 5, 39.90, '2025-09-01'),   -- 1
  ('Black graphic tee',    1, 1, 6, 2, 12.99, '2025-06-10'),   -- 2
  ('Navy crewneck sweater',1, 3, 1, 3, 49.90, '2025-10-05'),   -- 3
  ('Red flannel',          1, 6, 5, 3,  8.00, '2025-11-12'),   -- 4
  ('501 straight jeans',   2, 3, 2, 5, 79.50, '2024-12-20'),   -- 5
  ('Beige chinos',         2, 4, 1, 5, 39.90, '2025-03-14'),   -- 6
  ('Black trousers',       2, 1, 4, 5, 45.90, '2025-08-30'),   -- 7
  ('Gray joggers',         2, 7, 3, 5, 55.00, '2025-01-05'),   -- 8
  ('White sneakers',       3, 2, 3, 5, 110.00,'2025-02-02'),   -- 9
  ('Black boots',          3, 1, 5, 4, 30.00, '2024-11-01'),   -- 10
  ('Olive field jacket',   4, 5, 5, 3, 25.00, '2025-10-20'),   -- 11
  ('Black wool coat',      4, 1, 4, 4, 149.00,'2024-12-01'),   -- 12
  ('Gray beanie',          5, 7, 6, 4,  9.99, '2025-11-01'),   -- 13
  ('Silver watch',         5, 7, NULL, 5, 120.00,'2023-05-15'); -- 14 (never in an outfit)

INSERT INTO Outfits (name, occasion_id, season_id, rating, created_date) VALUES
  ('Classic class day',  1, 3, 4, '2026-09-01'),   -- 1
  ('Career fair',        2, 5, 5, '2026-09-10'),   -- 2
  ('Cozy fall',          1, 3, 5, '2026-10-01'),   -- 3
  ('Gym run',            4, 5, 3, '2026-09-05'),   -- 4
  ('Night out',          5, 4, 4, '2026-10-15');   -- 5

INSERT INTO OutfitItems (outfit_id, item_id) VALUES
  (1,2),(1,5),(1,9),
  (2,1),(2,7),(2,10),(2,12),
  (3,3),(3,6),(3,9),(3,11),
  (4,2),(4,8),(4,9),
  (5,4),(5,5),(5,10),(5,13);

INSERT INTO WearEvents (outfit_id, date, weather, notes) VALUES
  (1,'2026-09-02','Sunny',NULL),(1,'2026-09-09','Cloudy',NULL),(1,'2026-09-23','Sunny',NULL),
  (1,'2026-10-07','Rainy',NULL),(1,'2026-10-21','Cloudy',NULL),
  (2,'2026-09-18','Sunny','Career fair'),
  (3,'2026-10-02','Cold',NULL),(3,'2026-10-14','Cold',NULL),(3,'2026-10-28','Cold',NULL),
  (4,'2026-09-06','Sunny',NULL),(4,'2026-09-13','Sunny',NULL),(4,'2026-09-20','Sunny',NULL),
  (4,'2026-10-04','Cloudy',NULL),
  (5,'2026-10-17','Cold','Concert'),(5,'2026-10-31','Cold','Halloween party');
