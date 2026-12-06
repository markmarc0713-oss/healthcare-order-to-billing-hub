CREATE DATABASE IF NOT EXISTS hospital_revenue_hub;
USE hospital_revenue_hub;

CREATE TABLE cpt_terminology (
    order_code VARCHAR(20) PRIMARY KEY,
    cpt_code VARCHAR(10) NOT NULL,
    description VARCHAR(255) NOT NULL,
    standard_charge DECIMAL(10, 2) NOT NULL
);

INSERT INTO cpt_terminology (order_code, cpt_code, description, standard_charge) VALUES
('CT-HEAD', '70450', 'CT Head/Brain without contrast', 450.00),
('MRI-BRAIN', '70551', 'MRI Brain without contrast', 1200.00),
('US-ABD', '76700', 'Ultrasound Abdominal', 320.00),
('XR-CHEST', '71046', 'X-Ray Chest 2 views', 150.00),
('ECG-12', '93000', 'Electrocardiogram 12 leads', 95.00);

CREATE TABLE clinical_orders (
    placer_order_num VARCHAR(50) PRIMARY KEY,
    patient_mrn_hash VARCHAR(64) NOT NULL,
    ordering_provider_npi VARCHAR(10) NOT NULL,
    icd10_diagnosis_code VARCHAR(20) NOT NULL,
    order_code VARCHAR(20) NOT NULL,
    order_status ENUM('NW', 'IP', 'CM', 'CA') NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE financial_transactions (
    transaction_id VARCHAR(50) PRIMARY KEY,
    placer_order_num VARCHAR(50) NOT NULL,
    cpt_code VARCHAR(10) NOT NULL,
    charge_amount DECIMAL(10, 2) NOT NULL,
    posted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (placer_order_num) REFERENCES clinical_orders(placer_order_num)
);

CREATE TABLE interface_incident_queue (
    incident_id INT AUTO_INCREMENT PRIMARY KEY,
    msg_control_id VARCHAR(50) NOT NULL,
    business_key VARCHAR(50) NOT NULL,
    violation_type VARCHAR(50) NOT NULL,
    error_detail TEXT NOT NULL,
    status ENUM('OPEN_REJECTED', 'RESOLVED_RESENT') DEFAULT 'OPEN_REJECTED',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    resolved_at TIMESTAMP NULL
);

CREATE TABLE hipaa_audit_trail (
    audit_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    msg_control_id VARCHAR(50) NOT NULL,
    message_type VARCHAR(20) NOT NULL,
    ack_status CHAR(2) NOT NULL,
    payload_sha256 CHAR(64) NOT NULL,
    recorded_at TIMESTAMP(3) DEFAULT CURRENT_TIMESTAMP(3)
);
