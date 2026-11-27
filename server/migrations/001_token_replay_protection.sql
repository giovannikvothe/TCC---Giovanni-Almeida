-- Migração para bancos criados antes da proteção contra replay.
-- Execute depois de selecionar o banco `radius`:
--
--   mysql -u root -p radius < server/migrations/001_token_replay_protection.sql

CREATE TABLE IF NOT EXISTS tokens (
    id INT AUTO_INCREMENT PRIMARY KEY,
    matricula VARCHAR(20) NOT NULL COMMENT 'Matrícula do usuário',
    token_hash VARCHAR(64) NOT NULL COMMENT 'Hash SHA-256 do token aceito',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP COMMENT 'Data de criação',
    expires_at TIMESTAMP NULL COMMENT 'Data de expiração do registro anti-replay',
    used_at TIMESTAMP NULL COMMENT 'Data de primeiro uso',
    is_revoked BOOLEAN DEFAULT FALSE COMMENT 'Se o token foi revogado',
    INDEX idx_matricula (matricula),
    INDEX idx_expires_at (expires_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='Tabela de tokens (auditoria)';

SET @current_database = DATABASE();

SET @add_unique_token_hash = (
    SELECT IF(
        EXISTS (
            SELECT 1
            FROM information_schema.statistics
            WHERE table_schema = @current_database
              AND table_name = 'tokens'
              AND index_name = 'uq_token_hash'
        ),
        'SELECT ''uq_token_hash já existe'' AS status',
        'ALTER TABLE tokens ADD UNIQUE KEY uq_token_hash (token_hash)'
    )
);

PREPARE add_unique_token_hash_stmt FROM @add_unique_token_hash;
EXECUTE add_unique_token_hash_stmt;
DEALLOCATE PREPARE add_unique_token_hash_stmt;
