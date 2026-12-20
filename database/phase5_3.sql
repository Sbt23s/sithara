-- Phase 5.3: remember WHO reviewed a claim and WHEN
USE insurance_ai;

ALTER TABLE policy_claims
  ADD COLUMN reviewed_by INT NULL AFTER reviewer_note,
  ADD COLUMN reviewed_at TIMESTAMP NULL AFTER reviewed_by,
  ADD CONSTRAINT fk_claims_reviewed_by FOREIGN KEY (reviewed_by) REFERENCES users(id) ON DELETE SET NULL;
