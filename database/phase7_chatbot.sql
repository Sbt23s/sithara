-- Phase 7: Universal Role-Based Voice & Bilingual AI Chatbot, Admin Config, Knowledge Base (RAG), Analytics
USE insurance_ai;

CREATE TABLE IF NOT EXISTS chatbot_settings (
  setting_key VARCHAR(80) PRIMARY KEY,
  setting_value TEXT NOT NULL,
  is_secret TINYINT(1) NOT NULL DEFAULT 0,
  updated_by INT NULL,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS chatbot_kb_documents (
  id INT AUTO_INCREMENT PRIMARY KEY,
  title VARCHAR(200) NOT NULL,
  doc_type ENUM('document','faq','app_info','policy_guide') NOT NULL DEFAULT 'document',
  category VARCHAR(80) NOT NULL DEFAULT 'General',
  source_filename VARCHAR(255) NULL,
  file_ext VARCHAR(20) NULL,
  file_size INT NULL,
  content LONGTEXT NOT NULL,
  question VARCHAR(500) NULL,
  answer TEXT NULL,
  tags VARCHAR(300) NULL,
  language ENUM('en','ta','bilingual') NOT NULL DEFAULT 'en',
  allowed_roles VARCHAR(100) NOT NULL DEFAULT 'all',
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  chunk_count INT NOT NULL DEFAULT 0,
  created_by INT NULL,
  updated_by INT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX idx_kb_type_active (doc_type, is_active),
  FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS chatbot_kb_chunks (
  id INT AUTO_INCREMENT PRIMARY KEY,
  document_id INT NOT NULL,
  chunk_index INT NOT NULL,
  chunk_text TEXT NOT NULL,
  chunk_tokens INT NOT NULL DEFAULT 0,
  embedding_json MEDIUMTEXT NULL,
  allowed_roles VARCHAR(100) NOT NULL DEFAULT 'all',
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_kb_chunk_doc (document_id),
  FOREIGN KEY (document_id) REFERENCES chatbot_kb_documents(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS chatbot_conversations (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL,
  user_role VARCHAR(30) NOT NULL,
  title VARCHAR(200) NOT NULL DEFAULT 'New Conversation',
  language VARCHAR(10) NOT NULL DEFAULT 'auto',
  is_archived TINYINT(1) NOT NULL DEFAULT 0,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX idx_chat_conv_user (user_id, updated_at),
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS chatbot_messages (
  id INT AUTO_INCREMENT PRIMARY KEY,
  conversation_id INT NOT NULL,
  user_id INT NOT NULL,
  role ENUM('user','assistant') NOT NULL,
  content LONGTEXT NOT NULL,
  translated_content LONGTEXT NULL,
  detected_lang VARCHAR(10) NOT NULL DEFAULT 'en',
  response_lang VARCHAR(10) NOT NULL DEFAULT 'en',
  input_mode ENUM('text','voice') NOT NULL DEFAULT 'text',
  provider_used VARCHAR(40) NULL,
  model_used VARCHAR(100) NULL,
  latency_ms INT NULL,
  tokens_used INT NULL,
  sources_json JSON NULL,
  feedback TINYINT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_chat_msg_conv (conversation_id, id),
  INDEX idx_chat_msg_user (user_id, created_at),
  FOREIGN KEY (conversation_id) REFERENCES chatbot_conversations(id) ON DELETE CASCADE,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
