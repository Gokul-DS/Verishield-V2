-- =============================================================================
-- VeriShield Database Schema & Initial Data
-- Hackathon Prototype: AI-Based Fake Identity & Document Screening System
-- =============================================================================

CREATE DATABASE IF NOT EXISTS verishield CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE verishield;

-- 1. USERS TABLE
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) NOT NULL UNIQUE,
    email VARCHAR(100) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(20) DEFAULT 'screener',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 2. SCREENINGS TABLE
CREATE TABLE IF NOT EXISTS screenings (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NULL,
    full_name VARCHAR(120) NOT NULL,
    dob DATE NULL,
    gender VARCHAR(20) NULL,
    document_type VARCHAR(50) NOT NULL,
    document_number VARCHAR(100) NOT NULL,
    document_filename VARCHAR(255) NOT NULL,
    screening_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_screenings_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_doc_number (document_number),
    INDEX idx_screening_date (screening_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 3. SCREENING RESULTS TABLE
CREATE TABLE IF NOT EXISTS screening_results (
    id INT AUTO_INCREMENT PRIMARY KEY,
    screening_id INT NOT NULL UNIQUE,
    risk_score INT NOT NULL,
    risk_level VARCHAR(20) NOT NULL,
    recommendation VARCHAR(255) NOT NULL,
    ocr_status VARCHAR(30) NOT NULL,
    ocr_text MEDIUMTEXT NULL,
    image_width INT NULL,
    image_height INT NULL,
    blur_score FLOAT NULL,
    is_blurry BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_results_screening FOREIGN KEY (screening_id) REFERENCES screenings(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 4. RISK INDICATORS TABLE
CREATE TABLE IF NOT EXISTS risk_indicators (
    id INT AUTO_INCREMENT PRIMARY KEY,
    screening_result_id INT NOT NULL,
    indicator_code VARCHAR(50) NOT NULL,
    indicator_name VARCHAR(150) NOT NULL,
    category VARCHAR(50) NOT NULL,
    score_impact INT NOT NULL,
    status VARCHAR(20) NOT NULL, -- 'PASS', 'WARN', 'FAIL'
    details TEXT NULL,
    CONSTRAINT fk_indicators_result FOREIGN KEY (screening_result_id) REFERENCES screening_results(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 5. INITIAL SEED: DEMO USER (Password: admin123)
-- Hash generated using Werkzeug generate_password_hash('admin123')
INSERT INTO users (username, email, password_hash, role)
VALUES ('admin', 'admin@verishield.local', 'scrypt:32768:8:1', 'administrator')
ON DUPLICATE KEY UPDATE username=username;
