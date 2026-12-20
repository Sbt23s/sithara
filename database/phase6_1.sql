-- Phase 6.1: runtime settings, password reset, email verification, email outbox,
-- premium payments, OCR result storage, de-duplicated notifications
USE insurance_ai;

CREATE TABLE IF NOT EXISTS app_settings (
  setting_key VARCHAR(60) PRIMARY KEY,
  setting_value VARCHAR(500) NOT NULL,
  updated_by INT NULL,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS password_resets (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL,
  token_hash CHAR(64) NOT NULL,
  expires_at DATETIME NOT NULL,
  used_at DATETIME NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_pr_hash (token_hash),
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS email_outbox (
  id INT AUTO_INCREMENT PRIMARY KEY,
  to_email VARCHAR(150) NOT NULL,
  subject VARCHAR(200) NOT NULL,
  body TEXT NOT NULL,
  status ENUM('sent','logged','failed') NOT NULL,
  error VARCHAR(300) NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

ALTER TABLE users ADD COLUMN email_verified TINYINT(1) NOT NULL DEFAULT 0 AFTER mobile;
ALTER TABLE users ADD COLUMN verify_token_hash CHAR(64) NULL AFTER email_verified;

CREATE TABLE IF NOT EXISTS premium_payments (
  id INT AUTO_INCREMENT PRIMARY KEY,
  policy_id INT NOT NULL,
  amount DECIMAL(12,2) NOT NULL,
  paid_on DATE NOT NULL,
  period_label VARCHAR(40) NULL,
  method VARCHAR(30) NOT NULL DEFAULT 'Online',
  reference_no VARCHAR(60) NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (policy_id) REFERENCES insurance_policies(id) ON DELETE CASCADE
);

ALTER TABLE insurance_policies ADD COLUMN premium_frequency ENUM('Monthly','Quarterly','Half-yearly','Yearly') NOT NULL DEFAULT 'Yearly';

ALTER TABLE policy_claims ADD COLUMN ocr_json JSON NULL;

ALTER TABLE notifications ADD COLUMN dedupe_key VARCHAR(80) NULL;
ALTER TABLE notifications ADD UNIQUE INDEX uq_notif_dedupe (user_id, dedupe_key);

INSERT IGNORE INTO app_settings (setting_key, setting_value) VALUES ('seeded','1');
