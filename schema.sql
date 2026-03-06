-- ============================================================
-- GharMol – Indian House Price Predictor
-- MySQL Database Schema
-- ============================================================
-- SETUP STEPS:
--   1. Open MySQL Workbench or command line
--   2. Run:  mysql -u root -p < schema.sql
--      OR paste this entire file into MySQL Workbench and click ⚡ Execute
-- ============================================================

-- Create and select the database
CREATE DATABASE IF NOT EXISTS `gharmol`
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE `gharmol`;

-- ============================================================
-- TABLE 1: users
-- ============================================================
CREATE TABLE IF NOT EXISTS `users` (
    `id`            INT          NOT NULL AUTO_INCREMENT,
    `full_name`     VARCHAR(120) NOT NULL,
    `email`         VARCHAR(200) NOT NULL,
    `password_hash` VARCHAR(256) NOT NULL,
    `role`          VARCHAR(20)  NOT NULL DEFAULT 'user',
    `created_at`    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_email` (`email`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================
-- TABLE 2: properties  (admin adds real properties here)
--          This data trains the ML model
-- ============================================================
CREATE TABLE IF NOT EXISTS `properties` (
    `id`            INT           NOT NULL AUTO_INCREMENT,
    `area_sqft`     FLOAT         NOT NULL,
    `bedrooms`      INT           NOT NULL,
    `bathrooms`     INT           NOT NULL,
    `location`      VARCHAR(150)  NOT NULL,
    `city`          VARCHAR(100)  NOT NULL,
    `parking`       INT           NOT NULL DEFAULT 1,
    `furnishing`    VARCHAR(50)   NOT NULL,
    `property_type` VARCHAR(60)   NOT NULL,
    `floor_number`  INT           NOT NULL DEFAULT 0,
    `age_years`     INT           NOT NULL DEFAULT 0,
    `facing`        VARCHAR(30)   NOT NULL DEFAULT 'East',
    `price_inr`     FLOAT         NOT NULL,
    `added_by`      INT           DEFAULT NULL,
    `added_at`      DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    CONSTRAINT `fk_prop_user`
        FOREIGN KEY (`added_by`) REFERENCES `users`(`id`)
        ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================
-- TABLE 3: predictions  (every prediction saved here)
--          Powers the dashboard charts
-- ============================================================
CREATE TABLE IF NOT EXISTS `predictions` (
    `id`              INT          NOT NULL AUTO_INCREMENT,
    `user_id`         INT          DEFAULT NULL,
    `area_sqft`       FLOAT        DEFAULT NULL,
    `bedrooms`        INT          DEFAULT NULL,
    `bathrooms`       INT          DEFAULT NULL,
    `location`        VARCHAR(150) DEFAULT NULL,
    `city`            VARCHAR(100) DEFAULT NULL,
    `parking`         INT          DEFAULT NULL,
    `furnishing`      VARCHAR(50)  DEFAULT NULL,
    `property_type`   VARCHAR(60)  DEFAULT NULL,
    `floor_number`    INT          DEFAULT 0,
    `age_years`       INT          DEFAULT 0,
    `facing`          VARCHAR(30)  DEFAULT 'East',
    `society_name`    VARCHAR(200) DEFAULT NULL,
    `predicted_price` FLOAT        DEFAULT NULL,
    `created_at`      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    CONSTRAINT `fk_pred_user`
        FOREIGN KEY (`user_id`) REFERENCES `users`(`id`)
        ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================
-- SAMPLE PROPERTY DATA (37 real Indian properties)
-- These let you train the ML model immediately after setup
-- ============================================================

INSERT INTO `properties`
  (area_sqft,bedrooms,bathrooms,location,city,parking,furnishing,property_type,floor_number,age_years,facing,price_inr)
VALUES
-- Mumbai
(650,  1, 1, 'Andheri East',    'Mumbai', 1, 'Semi-Furnished',  'Apartment',        3,  5, 'East',   2800000),
(950,  2, 2, 'Andheri West',    'Mumbai', 1, 'Semi-Furnished',  'Apartment',        5,  3, 'West',   5500000),
(1200, 2, 2, 'Andheri West',    'Mumbai', 1, 'Fully Furnished', 'Apartment',        8,  2, 'East',   7200000),
(1400, 3, 2, 'Bandra West',     'Mumbai', 2, 'Fully Furnished', 'Apartment',       10,  1, 'South', 18000000),
(1800, 3, 3, 'Bandra West',     'Mumbai', 2, 'Fully Furnished', 'Apartment',       12,  0, 'West',  22000000),
(900,  2, 1, 'Borivali West',   'Mumbai', 1, 'Semi-Furnished',  'Apartment',        4,  6, 'East',   4200000),
(1100, 2, 2, 'Malad West',      'Mumbai', 1, 'Semi-Furnished',  'Apartment',        6,  4, 'North',  4800000),
(1300, 3, 2, 'Mumbai Powai',    'Mumbai', 2, 'Fully Furnished', 'Apartment',        7,  2, 'East',   9500000),
(750,  1, 1, 'Thane',           'Mumbai', 1, 'Unfurnished',     'Apartment',        2,  8, 'South',  2200000),
(1050, 2, 2, 'Navi Mumbai',     'Mumbai', 1, 'Semi-Furnished',  'Apartment',        3,  5, 'East',   3100000),
-- Delhi / NCR
(1100, 2, 2, 'Delhi Dwarka',      'Delhi', 1, 'Semi-Furnished',  'Apartment',       4,  7, 'East',   4500000),
(1400, 3, 2, 'Delhi Rohini',      'Delhi', 2, 'Semi-Furnished',  'Apartment',       6,  5, 'North',  5800000),
(1800, 3, 3, 'Delhi Vasant Kunj', 'Delhi', 2, 'Fully Furnished', 'Apartment',       8,  3, 'East',  12000000),
(2200, 4, 3, 'Delhi Saket',       'Delhi', 2, 'Fully Furnished', 'Apartment',       5,  2, 'South', 15000000),
(900,  2, 1, 'Noida Sector 62',   'Delhi', 1, 'Semi-Furnished',  'Apartment',       3,  4, 'West',   3200000),
(1200, 2, 2, 'Noida Sector 18',   'Delhi', 1, 'Fully Furnished', 'Apartment',       7,  2, 'East',   4800000),
(1500, 3, 2, 'Gurgaon DLF City',  'Delhi', 2, 'Fully Furnished', 'Apartment',       9,  1, 'North',  7500000),
(1000, 2, 2, 'Gurgaon Sohna Road','Delhi', 1, 'Semi-Furnished',  'Apartment',       4,  3, 'East',   3800000),
-- Bangalore
(900,  2, 1, 'Bangalore Whitefield',  'Bangalore', 1, 'Semi-Furnished',  'Apartment', 3, 4, 'East',  4200000),
(1100, 2, 2, 'Bangalore Koramangala', 'Bangalore', 1, 'Fully Furnished', 'Apartment', 5, 2, 'West',  7800000),
(1300, 3, 2, 'Bangalore HSR Layout',  'Bangalore', 2, 'Fully Furnished', 'Apartment', 4, 1, 'East',  8500000),
(850,  1, 1, 'Bangalore Electronic City','Bangalore',1,'Unfurnished',    'Apartment', 2, 6, 'South', 2900000),
(1200, 2, 2, 'Bangalore Indiranagar',  'Bangalore', 1, 'Fully Furnished', 'Apartment',6, 3, 'East',  7000000),
(1000, 2, 2, 'Bangalore Marathahalli', 'Bangalore', 1, 'Semi-Furnished',  'Apartment',3, 5, 'North', 4500000),
-- Pune
(950,  2, 2, 'Pune Baner',       'Pune', 1, 'Semi-Furnished',  'Apartment', 4, 3, 'East',  4000000),
(1100, 2, 2, 'Pune Wakad',       'Pune', 1, 'Semi-Furnished',  'Apartment', 5, 2, 'West',  4200000),
(1300, 3, 2, 'Hinjewadi',        'Pune', 2, 'Fully Furnished', 'Apartment', 3, 1, 'East',  5200000),
(1000, 2, 2, 'Pune Kharadi',     'Pune', 1, 'Fully Furnished', 'Apartment', 6, 2, 'South', 4800000),
(1400, 3, 2, 'Pune Viman Nagar', 'Pune', 2, 'Fully Furnished', 'Apartment', 7, 1, 'East',  6500000),
-- Hyderabad
(1100, 2, 2, 'Hyderabad Gachibowli', 'Hyderabad', 1, 'Fully Furnished', 'Apartment', 5, 2, 'East',  5500000),
(950,  2, 1, 'Hyderabad Kondapur',   'Hyderabad', 1, 'Semi-Furnished',  'Apartment', 3, 4, 'North', 4000000),
(1200, 3, 2, 'Hyderabad Madhapur',   'Hyderabad', 2, 'Fully Furnished', 'Apartment', 6, 1, 'East',  5800000),
(800,  2, 1, 'Hyderabad Miyapur',    'Hyderabad', 1, 'Unfurnished',     'Apartment', 2, 5, 'West',  2800000),
-- Other cities
(1100, 2, 2, 'Chennai Anna Nagar',   'Chennai',   1, 'Semi-Furnished',  'Apartment', 4, 4, 'East',  5200000),
(900,  2, 1, 'Chennai Velachery',    'Chennai',   1, 'Semi-Furnished',  'Apartment', 3, 5, 'South', 3800000),
(1000, 2, 2, 'Ahmedabad Satellite',  'Ahmedabad', 1, 'Semi-Furnished',  'Apartment', 3, 3, 'East',  3200000),
(1200, 3, 2, 'Kolkata Salt Lake',    'Kolkata',   1, 'Semi-Furnished',  'Apartment', 4, 6, 'North', 4500000);

-- ============================================================
-- HOW TO USE
-- ============================================================
-- 1. Run this file:  mysql -u root -p < schema.sql
-- 2. Update DB_CONFIG in app.py with your MySQL credentials
-- 3. Run:  pip install -r requirements.txt
-- 4. Run:  python app.py
-- 5. Open: http://localhost:5000/register  (first user = Admin)
-- 6. Open: http://localhost:5000/admin
-- 7. Click "Train Model Now" (37 sample properties are ready)
-- 8. Open: http://localhost:5000/predict
-- ============================================================
