-- MediGuard AI – Final Full-Stack Database Schema
-- Run this in phpMyAdmin or MySQL CLI

CREATE DATABASE IF NOT EXISTS smartmed CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE smartmed;

-- Users table
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(150) UNIQUE NOT NULL,
    password VARCHAR(255) NOT NULL,
    age INT,
    gender ENUM('male', 'female', 'other'),
    notifications_enabled BOOLEAN DEFAULT TRUE,
    dark_mode BOOLEAN DEFAULT FALSE,
    language VARCHAR(20) DEFAULT 'en',
    pin VARCHAR(10) DEFAULT NULL,
    reset_token VARCHAR(100) DEFAULT NULL,
    reset_token_expires DATETIME DEFAULT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Patients table (Multi-user Mode)
CREATE TABLE IF NOT EXISTS patients (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    name VARCHAR(100) NOT NULL,
    age INT,
    relation VARCHAR(50),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

-- Medicines table
CREATE TABLE IF NOT EXISTS medicines (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    patient_id INT NULL,
    name VARCHAR(150) NOT NULL,
    dosage VARCHAR(100),
    timing VARCHAR(100),
    frequency VARCHAR(100),
    medicine_type ENUM('tablet','syrup','injection','capsule','drops','other') DEFAULT 'tablet',
    color_tag VARCHAR(30) DEFAULT 'blue',
    stock INT DEFAULT 0,
    start_date DATE,
    end_date DATE,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (patient_id) REFERENCES patients(id) ON DELETE SET NULL
);

-- Reminders table
CREATE TABLE IF NOT EXISTS reminders (
    id INT AUTO_INCREMENT PRIMARY KEY,
    medicine_id INT NOT NULL,
    user_id INT NOT NULL,
    reminder_time TIME NOT NULL,
    scheduled_date DATE DEFAULT (CURRENT_DATE),
    status ENUM('pending', 'taken', 'missed', 'snoozed') DEFAULT 'pending',
    snoozed_until DATETIME,
    taken_at DATETIME,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (medicine_id) REFERENCES medicines(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

-- Reminder logs (history)
CREATE TABLE IF NOT EXISTS reminder_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    reminder_id INT,
    user_id INT NOT NULL,
    medicine_id INT,
    medicine_name VARCHAR(150),
    action ENUM('taken','missed','snoozed') NOT NULL,
    scheduled_time TIME,
    action_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

-- Drug interactions table
CREATE TABLE IF NOT EXISTS interactions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    medicine1 VARCHAR(150) NOT NULL,
    medicine2 VARCHAR(150) NOT NULL,
    severity ENUM('safe', 'moderate', 'severe') NOT NULL DEFAULT 'safe',
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Family contacts table
CREATE TABLE IF NOT EXISTS family_contacts (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    name VARCHAR(100) NOT NULL,
    phone VARCHAR(20),
    email VARCHAR(150),
    relationship VARCHAR(50),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

-- Prescriptions table
CREATE TABLE IF NOT EXISTS prescriptions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    file_path VARCHAR(255) NOT NULL,
    original_filename VARCHAR(255),
    notes TEXT,
    uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

-- Missed dose / family alerts log
CREATE TABLE IF NOT EXISTS alerts_log (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    contact_id INT,
    reminder_id INT,
    alert_type ENUM('missed_dose','emergency','manual') DEFAULT 'missed_dose',
    message TEXT,
    contacts_notified INT DEFAULT 0,
    sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

-- Insert sample interactions if not exist
INSERT IGNORE INTO interactions (medicine1, medicine2, severity, description) VALUES
('Warfarin', 'Aspirin', 'severe', 'Combining Warfarin and Aspirin significantly increases bleeding risk. Avoid this combination unless directed by physician.'),
('Metformin', 'Alcohol', 'moderate', 'Alcohol combined with Metformin can cause lactic acidosis and hypoglycemia. Limit alcohol consumption.'),
('Lisinopril', 'Potassium', 'moderate', 'ACE inhibitors like Lisinopril can raise potassium levels. Monitor potassium intake.'),
('Simvastatin', 'Amiodarone', 'severe', 'This combination increases the risk of muscle damage (myopathy/rhabdomyolysis).'),
('Ibuprofen', 'Aspirin', 'moderate', 'Taking both NSAIDs together increases the risk of stomach bleeding and ulcers.'),
('Clopidogrel', 'Omeprazole', 'moderate', 'Omeprazole may reduce the effectiveness of Clopidogrel. Consider alternative PPIs.'),
('Digoxin', 'Amiodarone', 'severe', 'Amiodarone increases Digoxin levels, risking toxicity. Monitor Digoxin levels closely.'),
('SSRIs', 'MAOIs', 'severe', 'Combining SSRIs and MAOIs can cause serotonin syndrome, a potentially life-threatening condition.'),
('Paracetamol', 'Ibuprofen', 'safe', 'These two can generally be safely taken together when needed for pain relief.'),
('Metformin', 'Lisinopril', 'safe', 'These medications are commonly prescribed together and are generally safe to combine.'),
('Atorvastatin', 'Amlodipine', 'safe', 'This combination is commonly used for cardiovascular conditions and is generally well tolerated.'),
('Omeprazole', 'Metformin', 'safe', 'These medications can be safely taken together.');
