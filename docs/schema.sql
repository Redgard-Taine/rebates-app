-- =============================================================
-- Rebates App - Database schema (SQLite)
-- VH5034 Software Engineering & Agile
--
-- Hand-written from the ERD as a design document.
-- The live database is built by Django migrations from the
-- models in rebates/models.py; this file is used to compare
-- against Django's output (python manage.py sqlmigrate rebates 0001).
-- =============================================================

-- Make SQLite enforce foreign keys (it is off by default)
PRAGMA foreign_keys = ON;

-- Drop tables in reverse order so the script can be re-run.
-- Child tables are dropped before the parent tables they point to.
DROP TABLE IF EXISTS audit_log;
DROP TABLE IF EXISTS approval;
DROP TABLE IF EXISTS item;
DROP TABLE IF EXISTS job;
DROP TABLE IF EXISTS step;
DROP TABLE IF EXISTS job_type;
DROP TABLE IF EXISTS customer;
DROP TABLE IF EXISTS login;
DROP TABLE IF EXISTS login_type;


-- -------------------------------------------------------------
-- login_type: the kind of user (Admin, Regular).
-- In Django this is implemented with the built-in Groups.
-- -------------------------------------------------------------
CREATE TABLE login_type (
    login_type_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    login_type_date         DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    login_type_name         VARCHAR(50)  NOT NULL UNIQUE,
    login_type_description  VARCHAR(255),
    login_type_active       BOOLEAN      NOT NULL DEFAULT 1
        CHECK (login_type_active IN (0, 1))
);


-- -------------------------------------------------------------
-- login: a person who uses the app.
-- In Django this is the built-in User table, which also stores
-- the securely hashed password.
-- -------------------------------------------------------------
CREATE TABLE login (
    login_id             INTEGER PRIMARY KEY AUTOINCREMENT,
    login_date           DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    login_name_first     VARCHAR(150) NOT NULL,
    login_name_last      VARCHAR(150) NOT NULL,
    login_email          VARCHAR(254) NOT NULL UNIQUE,
    login_login_type_id  INTEGER      NOT NULL,
    login_active         BOOLEAN      NOT NULL DEFAULT 1
        CHECK (login_active IN (0, 1)),
    FOREIGN KEY (login_login_type_id) REFERENCES login_type (login_type_id)
);


-- -------------------------------------------------------------
-- customer: a customer who can receive rebates.
-- -------------------------------------------------------------
CREATE TABLE customer (
    customer_id              INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_date            DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    customer_name            VARCHAR(150) NOT NULL,
    customer_address_line_1  VARCHAR(150) NOT NULL,
    customer_address_line_2  VARCHAR(150),
    customer_address_line_3  VARCHAR(150),
    customer_town            VARCHAR(100) NOT NULL,
    customer_postcode        VARCHAR(10)  NOT NULL,
    customer_email           VARCHAR(254) NOT NULL,
    customer_active          BOOLEAN      NOT NULL DEFAULT 1
        CHECK (customer_active IN (0, 1)),
    customer_vat_percent     DECIMAL(5,2) NOT NULL
        CHECK (customer_vat_percent BETWEEN 0 AND 100)
);


-- -------------------------------------------------------------
-- job_type: the kind of job, e.g. Rebate, Credit, Refund.
-- -------------------------------------------------------------
CREATE TABLE job_type (
    job_type_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    job_type_date    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    job_type_name    VARCHAR(100) NOT NULL UNIQUE,
    job_type_active  BOOLEAN      NOT NULL DEFAULT 1
        CHECK (job_type_active IN (0, 1))
);


-- -------------------------------------------------------------
-- step: a stage in the workflow, e.g. Draft, Submitted, Approved.
-- -------------------------------------------------------------
CREATE TABLE step (
    step_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    step_date    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    step_name    VARCHAR(100) NOT NULL UNIQUE,
    step_active  BOOLEAN      NOT NULL DEFAULT 1
        CHECK (step_active IN (0, 1))
);


-- -------------------------------------------------------------
-- job: one job for a customer, made up of items.
-- Uses a soft delete: rows are flagged, never removed.
-- -------------------------------------------------------------
CREATE TABLE job (
    job_id                INTEGER PRIMARY KEY AUTOINCREMENT,
    job_date              DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    job_job_type_id       INTEGER       NOT NULL,
    job_name              VARCHAR(150)  NOT NULL,
    job_step_id           INTEGER       NOT NULL,
    job_customer_id       INTEGER       NOT NULL,
    job_created_login_id  INTEGER       NOT NULL,
    job_price             DECIMAL(10,2) NOT NULL DEFAULT 0
        CHECK (job_price >= 0),
    job_invoice_value     DECIMAL(10,2)
        CHECK (job_invoice_value IS NULL OR job_invoice_value >= 0),
    job_invoice_date      DATETIME,
    job_invoice_number    VARCHAR(50),
    job_deleted           BOOLEAN       NOT NULL DEFAULT 0
        CHECK (job_deleted IN (0, 1)),
    job_deleted_login_id  INTEGER,
    job_deleted_date      DATETIME,
    FOREIGN KEY (job_job_type_id)      REFERENCES job_type (job_type_id),
    FOREIGN KEY (job_step_id)          REFERENCES step (step_id),
    FOREIGN KEY (job_customer_id)      REFERENCES customer (customer_id),
    FOREIGN KEY (job_created_login_id) REFERENCES login (login_id),
    FOREIGN KEY (job_deleted_login_id) REFERENCES login (login_id)
);


-- -------------------------------------------------------------
-- item: a line on a job, with a price and notes.
-- If a job is ever hard-deleted, its items go with it (CASCADE).
-- -------------------------------------------------------------
CREATE TABLE item (
    item_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    item_date    DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    item_name    VARCHAR(150)  NOT NULL,
    item_price   DECIMAL(10,2) NOT NULL
        CHECK (item_price > 0),
    item_note    VARCHAR(255),
    item_active  BOOLEAN       NOT NULL DEFAULT 1
        CHECK (item_active IN (0, 1)),
    item_job_id  INTEGER       NOT NULL,
    FOREIGN KEY (item_job_id) REFERENCES job (job_id) ON DELETE CASCADE
);


-- -------------------------------------------------------------
-- approval: the history of approval decisions on a job.
-- One row per decision (e.g. Rejected, then Approved).
-- -------------------------------------------------------------
CREATE TABLE approval (
    approval_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    approval_date      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    approval_job_id    INTEGER      NOT NULL,
    approval_login_id  INTEGER      NOT NULL,
    approval_step_id   INTEGER      NOT NULL,
    approval_reason    VARCHAR(255),
    FOREIGN KEY (approval_job_id)   REFERENCES job (job_id),
    FOREIGN KEY (approval_login_id) REFERENCES login (login_id),
    FOREIGN KEY (approval_step_id)  REFERENCES step (step_id)
);


-- -------------------------------------------------------------
-- audit_log: who changed what, and when.
-- If a login is removed, the log entry is kept (SET NULL).
-- -------------------------------------------------------------
CREATE TABLE audit_log (
    audit_log_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    audit_log_login_id   INTEGER,
    audit_log_date       DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    audit_log_change     VARCHAR(50)  NOT NULL,
    audit_log_details    VARCHAR(255),
    audit_log_table      VARCHAR(50)  NOT NULL,
    audit_log_record_id  INTEGER      NOT NULL,
    FOREIGN KEY (audit_log_login_id) REFERENCES login (login_id) ON DELETE SET NULL
);