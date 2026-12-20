create database if not exists insurance_ai;
use insurance_ai;
CREATE TABLE users (
  id INT AUTO_INCREMENT PRIMARY KEY,
  full_name VARCHAR(100) NOT NULL,
  email VARCHAR(150) NOT NULL UNIQUE,
  mobile VARCHAR(15) NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  role ENUM('user','admin') NOT NULL DEFAULT 'user',
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);





CREATE TABLE family_members (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL,
  full_name VARCHAR(100) NOT NULL,
  relation VARCHAR(30) NOT NULL,
  date_of_birth DATE NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);





CREATE TABLE insurance_companies (
  id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(150) NOT NULL UNIQUE,
  registration_no VARCHAR(60) NULL,
  website VARCHAR(200) NULL,
  verification_status ENUM('Verified','Verification Required','Unverified')
      NOT NULL DEFAULT 'Verification Required',
  notes VARCHAR(255) NULL
);



CREATE TABLE insurance_policies (
  id INT AUTO_INCREMENT PRIMARY KEY,
  member_id INT NOT NULL,
  company_id INT NOT NULL,
  policy_type ENUM('Life','Health','Vehicle','Property') NOT NULL,
  policy_number VARCHAR(60) NOT NULL UNIQUE,
  start_date DATE NOT NULL,
  end_date DATE NOT NULL,
  premium_amount DECIMAL(12,2) NOT NULL,
  coverage_amount DECIMAL(14,2) NOT NULL,
  nominee VARCHAR(100) NULL,
  vehicle_number VARCHAR(20) NULL,
  property_address VARCHAR(255) NULL,
  FOREIGN KEY (member_id) REFERENCES family_members(id) ON DELETE CASCADE,
  FOREIGN KEY (company_id) REFERENCES insurance_companies(id)
);








CREATE TABLE policy_claims (
  id INT AUTO_INCREMENT PRIMARY KEY,
  policy_id INT NOT NULL,
  claim_amount DECIMAL(14,2) NOT NULL,
  reason VARCHAR(500) NOT NULL,
  incident_date DATE NOT NULL,
  document_path VARCHAR(255) NULL,
  status ENUM('Pending','Under Review','Approved','Rejected') NOT NULL DEFAULT 'Pending',
  reviewer_note VARCHAR(500) NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (policy_id) REFERENCES insurance_policies(id) ON DELETE CASCADE
);






CREATE TABLE fraud_predictions (
  id INT AUTO_INCREMENT PRIMARY KEY,
  claim_id INT NOT NULL UNIQUE,
  risk_score INT NOT NULL,
  risk_level ENUM('Low','Medium','High') NOT NULL,
  anomaly_flag TINYINT(1) NOT NULL DEFAULT 0,
  reasons JSON NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (claim_id) REFERENCES policy_claims(id) ON DELETE CASCADE
);


CREATE TABLE notifications (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL,
  title VARCHAR(120) NOT NULL,
  message VARCHAR(300) NOT NULL,
  is_read TINYINT(1) NOT NULL DEFAULT 0,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);



INSERT INTO insurance_companies (name, website, verification_status) VALUES
 ('Life Insurance Corporation of India','https://licindia.in','Verified'),
 ('Star Health and Allied Insurance','https://starhealth.in','Verified'),
 ('ICICI Lombard General Insurance','https://icicilombard.com','Verified'),
 ('ABC Insurance (Demo)',NULL,'Verification Required'),
 ('QuickCover Policies (Demo)',NULL,'Unverified');