
-- ============================================
-- ECOTRACK DATABASE
-- Community Waste Pickup & Recycling System
-- ============================================

PRAGMA foreign_keys = ON;

-- 1. AREAS
CREATE TABLE IF NOT EXISTS Areas (
    area_id INTEGER PRIMARY KEY AUTOINCREMENT,
    area_name TEXT NOT NULL UNIQUE,
    description TEXT,
    status TEXT NOT NULL DEFAULT 'Active'
        CHECK(status IN ('Active', 'Inactive')),
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

-- 2. PICKUP LOCATIONS
CREATE TABLE IF NOT EXISTS Pickup_Locations (
    pickup_id INTEGER PRIMARY KEY AUTOINCREMENT,
    area_id INTEGER NOT NULL,
    pickup_name TEXT NOT NULL,
    address TEXT NOT NULL,
    location_type TEXT,
    status TEXT NOT NULL DEFAULT 'Active'
        CHECK(status IN ('Active', 'Inactive')),
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (area_id) REFERENCES Areas(area_id)
);

-- 3. ROUTES
CREATE TABLE IF NOT EXISTS Routes (
    route_id INTEGER PRIMARY KEY AUTOINCREMENT,
    route_name TEXT NOT NULL UNIQUE,
    description TEXT,
    status TEXT NOT NULL DEFAULT 'Active'
        CHECK(status IN ('Active', 'Inactive')),
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

-- 4. ROUTE PICKUPS
CREATE TABLE IF NOT EXISTS Route_Pickups (
    route_pickup_id INTEGER PRIMARY KEY AUTOINCREMENT,
    route_id INTEGER NOT NULL,
    pickup_id INTEGER NOT NULL,
    sequence_number INTEGER NOT NULL CHECK(sequence_number > 0),
    FOREIGN KEY (route_id) REFERENCES Routes(route_id),
    FOREIGN KEY (pickup_id) REFERENCES Pickup_Locations(pickup_id),
    UNIQUE(route_id, pickup_id),
    UNIQUE(route_id, sequence_number)
);

-- 5. WORKERS
CREATE TABLE IF NOT EXISTS Workers (
    worker_id INTEGER PRIMARY KEY AUTOINCREMENT,
    worker_name TEXT NOT NULL,
    phone TEXT NOT NULL UNIQUE,
    shift TEXT NOT NULL
        CHECK(shift IN ('Morning', 'Afternoon', 'Night')),
    status TEXT NOT NULL DEFAULT 'Active'
        CHECK(status IN ('Active', 'Inactive')),
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

-- 6. SCHEDULES
CREATE TABLE IF NOT EXISTS Schedules (
    schedule_id INTEGER PRIMARY KEY AUTOINCREMENT,
    route_id INTEGER NOT NULL,
    worker_id INTEGER NOT NULL,
    collection_date TEXT NOT NULL,
    collection_time TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Scheduled'
        CHECK(status IN (
            'Scheduled', 'In Progress', 'Completed',
            'Partially Completed', 'Cancelled'
        )),
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (route_id) REFERENCES Routes(route_id),
    FOREIGN KEY (worker_id) REFERENCES Workers(worker_id)
);

-- 7. SCHEDULE PICKUPS
CREATE TABLE IF NOT EXISTS Schedule_Pickups (
    schedule_pickup_id INTEGER PRIMARY KEY AUTOINCREMENT,
    schedule_id INTEGER NOT NULL,
    pickup_id INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'Scheduled'
        CHECK(status IN (
            'Scheduled', 'Completed', 'Missed',
            'Partially Completed', 'Rescheduled'
        )),
    FOREIGN KEY (schedule_id) REFERENCES Schedules(schedule_id),
    FOREIGN KEY (pickup_id) REFERENCES Pickup_Locations(pickup_id),
    UNIQUE(schedule_id, pickup_id)
);

-- 8. COLLECTION RECORDS
CREATE TABLE IF NOT EXISTS Collection_Records (
    collection_id INTEGER PRIMARY KEY AUTOINCREMENT,
    schedule_pickup_id INTEGER NOT NULL UNIQUE,
    completion_time TEXT,
    status TEXT NOT NULL
        CHECK(status IN (
            'Completed', 'Missed',
            'Partially Completed', 'Rescheduled'
        )),
    remarks TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (schedule_pickup_id)
        REFERENCES Schedule_Pickups(schedule_pickup_id)
);

-- 9. WASTE CATEGORIES
CREATE TABLE IF NOT EXISTS Waste_Categories (
    category_id INTEGER PRIMARY KEY AUTOINCREMENT,
    category_name TEXT NOT NULL UNIQUE,
    recyclable_status INTEGER NOT NULL DEFAULT 0
        CHECK(recyclable_status IN (0, 1))
);

-- 10. WASTE WEIGHTS
CREATE TABLE IF NOT EXISTS Waste_Weights (
    weight_id INTEGER PRIMARY KEY AUTOINCREMENT,
    collection_id INTEGER NOT NULL,
    category_id INTEGER NOT NULL,
    weight_kg REAL NOT NULL CHECK(weight_kg >= 0),
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (collection_id)
        REFERENCES Collection_Records(collection_id),
    FOREIGN KEY (category_id)
        REFERENCES Waste_Categories(category_id),
    UNIQUE(collection_id, category_id)
);

-- 11. MISSED PICKUPS
CREATE TABLE IF NOT EXISTS Missed_Pickups (
    missed_id INTEGER PRIMARY KEY AUTOINCREMENT,
    schedule_pickup_id INTEGER NOT NULL UNIQUE,
    reason TEXT NOT NULL,
    reported_at TEXT DEFAULT CURRENT_TIMESTAMP,
    status TEXT NOT NULL DEFAULT 'Open'
        CHECK(status IN ('Open', 'Under Review', 'Resolved')),
    FOREIGN KEY (schedule_pickup_id)
        REFERENCES Schedule_Pickups(schedule_pickup_id)
);

-- 12. ESCALATIONS
CREATE TABLE IF NOT EXISTS Escalations (
    escalation_id INTEGER PRIMARY KEY AUTOINCREMENT,
    missed_id INTEGER NOT NULL,
    supervisor_id INTEGER NOT NULL,
    priority TEXT NOT NULL DEFAULT 'Medium'
        CHECK(priority IN ('Low', 'Medium', 'High')),
    escalation_date TEXT DEFAULT CURRENT_TIMESTAMP,
    action_taken TEXT,
    resolution_date TEXT,
    status TEXT NOT NULL DEFAULT 'Pending'
        CHECK(status IN ('Pending', 'In Progress', 'Resolved')),
    FOREIGN KEY (missed_id)
        REFERENCES Missed_Pickups(missed_id),
    FOREIGN KEY (supervisor_id)
        REFERENCES Users(user_id)
);

-- 13. RECYCLING PARTNERS
CREATE TABLE IF NOT EXISTS Recycling_Partners (
    partner_id INTEGER PRIMARY KEY AUTOINCREMENT,
    partner_name TEXT NOT NULL,
    contact_person TEXT,
    phone TEXT,
    address TEXT,
    accepted_categories TEXT,
    status TEXT NOT NULL DEFAULT 'Active'
        CHECK(status IN ('Active', 'Inactive')),
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

-- 14. RECYCLING RECORDS
CREATE TABLE IF NOT EXISTS Recycling_Records (
    recycling_id INTEGER PRIMARY KEY AUTOINCREMENT,
    partner_id INTEGER NOT NULL,
    category_id INTEGER NOT NULL,
    quantity_sent REAL NOT NULL CHECK(quantity_sent > 0),
    quantity_accepted REAL NOT NULL DEFAULT 0
        CHECK(quantity_accepted >= 0),
    quantity_rejected REAL NOT NULL DEFAULT 0
        CHECK(quantity_rejected >= 0),
    dispatch_date TEXT NOT NULL,
    remarks TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (partner_id)
        REFERENCES Recycling_Partners(partner_id),
    FOREIGN KEY (category_id)
        REFERENCES Waste_Categories(category_id),
    CHECK(quantity_accepted + quantity_rejected <= quantity_sent)
);

-- 15. USERS
CREATE TABLE IF NOT EXISTS Users (
    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
    worker_id INTEGER UNIQUE,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL
        CHECK(role IN ('Admin', 'Supervisor', 'Worker')),
    status TEXT NOT NULL DEFAULT 'Active'
        CHECK(status IN ('Active', 'Inactive')),
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (worker_id) REFERENCES Workers(worker_id)
);

-- ============================================
-- INITIAL WASTE CATEGORY DATA
-- ============================================

INSERT OR IGNORE INTO Waste_Categories
(category_name, recyclable_status)
VALUES
('Organic/Wet Waste', 0),
('Plastic', 1),
('Paper', 1),
('Metal', 1),
('Glass', 1),
('Other/Non-recyclable Waste', 0);

-- ============================================
-- DATABASE INDEXES
-- ============================================

CREATE INDEX IF NOT EXISTS idx_pickup_area
ON Pickup_Locations(area_id);

CREATE INDEX IF NOT EXISTS idx_schedule_date
ON Schedules(collection_date);

CREATE INDEX IF NOT EXISTS idx_schedule_worker
ON Schedules(worker_id);

CREATE INDEX IF NOT EXISTS idx_collection_status
ON Collection_Records(status);

CREATE INDEX IF NOT EXISTS idx_missed_status
ON Missed_Pickups(status);

CREATE INDEX IF NOT EXISTS idx_recycling_date
ON Recycling_Records(dispatch_date);

CREATE INDEX IF NOT EXISTS idx_schedule_pickup_status
ON Schedule_Pickups(status);

CREATE INDEX IF NOT EXISTS idx_escalation_status_missed
ON Escalations(status, missed_id);

CREATE INDEX IF NOT EXISTS idx_recycling_partner_category
ON Recycling_Records(partner_id, category_id);

-- ============================================
-- END OF ECOTRACK DATABASE SCHEMA
-- ============================================
