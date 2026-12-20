-- Phase 8: invoice duplicate detection, company verification history (additive only)
USE insurance_ai;

ALTER TABLE policy_claims ADD COLUMN invoice_no VARCHAR(60) NULL;
CREATE INDEX idx_claims_invoice ON policy_claims (invoice_no);

CREATE TABLE IF NOT EXISTS company_verification_history (
  id INT AUTO_INCREMENT PRIMARY KEY,
  company_id INT NOT NULL,
  status VARCHAR(30) NOT NULL,
  previous_status VARCHAR(30) NULL,
  registration_number VARCHAR(60) NULL,
  reason VARCHAR(255) NULL,
  changed_by INT NULL,
  changed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_cvh_company (company_id, changed_at),
  FOREIGN KEY (company_id) REFERENCES insurance_companies(id) ON DELETE CASCADE,
  FOREIGN KEY (changed_by) REFERENCES users(id) ON DELETE SET NULL
);

-- Explainable AI (per-claim feature contributions), exact-duplicate document detection
ALTER TABLE fraud_predictions ADD COLUMN contributions JSON NULL;
ALTER TABLE policy_claims ADD COLUMN file_hash CHAR(64) NULL;
CREATE INDEX idx_claims_filehash ON policy_claims (file_hash);
