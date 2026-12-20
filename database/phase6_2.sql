-- Phase 6.2: ML model registry, reviewer fraud labels (learning from real decisions), stored scoring features
USE insurance_ai;

CREATE TABLE IF NOT EXISTS ml_models (
  id INT AUTO_INCREMENT PRIMARY KEY,
  version VARCHAR(20) NOT NULL,
  source VARCHAR(40) NOT NULL,
  samples INT NOT NULL,
  fraud_share DECIMAL(5,3) NOT NULL,
  rf_auc DECIMAL(5,3) NULL,
  lr_auc DECIMAL(5,3) NULL,
  precision_at_flag DECIMAL(5,3) NULL,
  recall_at_flag DECIMAL(5,3) NULL,
  metrics JSON NULL,
  file_name VARCHAR(80) NOT NULL,
  is_active TINYINT(1) NOT NULL DEFAULT 0,
  notes VARCHAR(255) NULL,
  trained_by INT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (trained_by) REFERENCES users(id) ON DELETE SET NULL
);

ALTER TABLE policy_claims ADD COLUMN fraud_label TINYINT(1) NULL;
ALTER TABLE fraud_predictions ADD COLUMN features JSON NULL;
ALTER TABLE fraud_predictions ADD COLUMN model_version VARCHAR(20) NULL;
