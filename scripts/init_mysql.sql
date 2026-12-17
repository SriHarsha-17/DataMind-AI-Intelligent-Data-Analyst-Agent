-- DataMind AI — MySQL 8 Initialization Script
-- Run this script as MySQL root/admin user:
--   mysql -u root -p < scripts/init_mysql.sql
--
-- IMPORTANT: Replace the placeholder passwords below before running in production
-- and match them in your .env file.

CREATE DATABASE IF NOT EXISTS datamind_ai
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE datamind_ai;

-- 1. Application read/write user (manages metadata & creates/drops uploaded dataset tables)
CREATE USER IF NOT EXISTS 'datamind_app'@'localhost' IDENTIFIED BY 'your_password';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, DROP, ALTER, INDEX, GRANT OPTION
    ON datamind_ai.* TO 'datamind_app'@'localhost';

-- 2. Dedicated read-only analytical user (used exclusively by the SQL Agent)
-- Per-table SELECT grants on approved ds_* dataset tables are issued automatically
-- by the backend when datasets are uploaded or cleaned.
CREATE USER IF NOT EXISTS 'datamind_reader'@'localhost' IDENTIFIED BY 'your_readonly_password';
GRANT USAGE ON *.* TO 'datamind_reader'@'localhost';

FLUSH PRIVILEGES;

-- Metadata Tables
CREATE TABLE IF NOT EXISTS datasets (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    original_filename VARCHAR(255) NOT NULL,
    file_type VARCHAR(20) NOT NULL,
    active_table_name VARCHAR(128) NOT NULL,
    active_version INT NOT NULL DEFAULT 1,
    row_count INT NOT NULL DEFAULT 0,
    column_count INT NOT NULL DEFAULT 0,
    missing_count INT NOT NULL DEFAULT 0,
    duplicate_count INT NOT NULL DEFAULT 0,
    columns_json JSON NOT NULL,
    profile_json JSON NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS dataset_versions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    dataset_id INT NOT NULL,
    version_number INT NOT NULL,
    table_name VARCHAR(128) NOT NULL UNIQUE,
    is_original BOOLEAN NOT NULL DEFAULT FALSE,
    cleaning_summary JSON NULL,
    row_count INT NOT NULL DEFAULT 0,
    column_count INT NOT NULL DEFAULT 0,
    missing_count INT NOT NULL DEFAULT 0,
    duplicate_count INT NOT NULL DEFAULT 0,
    columns_json JSON NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_dv_dataset FOREIGN KEY (dataset_id)
        REFERENCES datasets(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS conversations (
    id INT AUTO_INCREMENT PRIMARY KEY,
    dataset_id INT NOT NULL,
    title VARCHAR(255) NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_conv_dataset FOREIGN KEY (dataset_id)
        REFERENCES datasets(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS messages (
    id INT AUTO_INCREMENT PRIMARY KEY,
    conversation_id INT NOT NULL,
    role VARCHAR(20) NOT NULL,
    content TEXT NOT NULL,
    sql_query TEXT NULL,
    result_preview_json JSON NULL,
    chart_config_json JSON NULL,
    insight_json JSON NULL,
    agent_trace_json JSON NULL,
    execution_time_ms INT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_msg_conversation FOREIGN KEY (conversation_id)
        REFERENCES conversations(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS analysis_history (
    id INT AUTO_INCREMENT PRIMARY KEY,
    dataset_id INT NOT NULL,
    conversation_id INT NULL,
    question TEXT NOT NULL,
    sql_query TEXT NULL,
    status VARCHAR(30) NOT NULL,
    error_message TEXT NULL,
    retry_count INT NOT NULL DEFAULT 0,
    row_count INT NOT NULL DEFAULT 0,
    execution_time_ms INT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_ah_dataset FOREIGN KEY (dataset_id)
        REFERENCES datasets(id) ON DELETE CASCADE,
    CONSTRAINT fk_ah_conversation FOREIGN KEY (conversation_id)
        REFERENCES conversations(id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS generated_reports (
    id INT AUTO_INCREMENT PRIMARY KEY,
    dataset_id INT NOT NULL,
    analysis_id INT NULL,
    title VARCHAR(255) NOT NULL,
    question TEXT NULL,
    sql_query TEXT NULL,
    insights_json JSON NULL,
    numerical_results_json JSON NULL,
    file_path VARCHAR(500) NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_rep_dataset FOREIGN KEY (dataset_id)
        REFERENCES datasets(id) ON DELETE CASCADE,
    CONSTRAINT fk_rep_analysis FOREIGN KEY (analysis_id)
        REFERENCES analysis_history(id) ON DELETE SET NULL
) ENGINE=InnoDB;
