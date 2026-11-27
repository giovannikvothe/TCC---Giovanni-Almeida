-- Schema do banco de dados para o sistema de autenticação Wi-Fi por tokens
-- 
-- Este schema cria as tabelas necessárias para:
-- 1. Armazenar dados dos usuários (nome, CPF, matrícula, etc.)
-- 2. Integração com FreeRADIUS (radcheck, radreply, radacct)
-- 3. Controle temporario de tokens usados (anti-replay)
--
-- Para importar no MySQL:
-- mysql -u usuario -p nome_do_banco < schema.sql
-- ou
-- mysql -u usuario -p < schema.sql (se o banco já existir e estiver selecionado)

-- Desabilitar verificações de foreign key durante o import
SET FOREIGN_KEY_CHECKS = 0;
SET SQL_MODE = "NO_AUTO_VALUE_ON_ZERO";
SET AUTOCOMMIT = 0;
START TRANSACTION;
SET time_zone = "+00:00";

-- Criar banco de dados (descomente e ajuste o nome se necessário)
CREATE DATABASE IF NOT EXISTS `radius` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE `radius`;

-- Tabela de usuários
CREATE TABLE IF NOT EXISTS usuarios (
    id INT AUTO_INCREMENT PRIMARY KEY,
    matricula VARCHAR(20) NOT NULL UNIQUE COMMENT 'Número de matrícula do usuário',
    nome VARCHAR(255) NOT NULL COMMENT 'Nome completo do usuário',
    cpf VARCHAR(11) NOT NULL UNIQUE COMMENT 'CPF apenas números (11 dígitos)',
    data_nascimento DATE NOT NULL COMMENT 'Data de nascimento do usuário',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP COMMENT 'Data de criação do registro',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT 'Data de última atualização',
    INDEX idx_matricula (matricula),
    INDEX idx_cpf (cpf)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='Tabela de usuários do sistema';

-- Tabela de tokens usados para auditoria e proteção contra replay
-- Nota: tokens continuam sendo gerados dinamicamente; esta tabela registra
-- a impressao SHA-256 do token aceito, nao a credencial copiavel.
CREATE TABLE IF NOT EXISTS tokens (
    id INT AUTO_INCREMENT PRIMARY KEY,
    matricula VARCHAR(20) NOT NULL COMMENT 'Matrícula do usuário',
    token_hash VARCHAR(64) NOT NULL COMMENT 'Hash SHA-256 do token aceito',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP COMMENT 'Data de criação',
    expires_at TIMESTAMP NULL COMMENT 'Data de expiração do registro anti-replay',
    used_at TIMESTAMP NULL COMMENT 'Data de primeiro uso',
    is_revoked BOOLEAN DEFAULT FALSE COMMENT 'Se o token foi revogado',
    INDEX idx_matricula (matricula),
    UNIQUE KEY uq_token_hash (token_hash),
    INDEX idx_expires_at (expires_at),
    FOREIGN KEY (matricula) REFERENCES usuarios(matricula) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='Tabela de tokens (auditoria)';

-- Tabelas do FreeRADIUS (se não existirem)
-- Estruturas historicas simplificadas. Para habilitar o modulo SQL/accounting,
-- importar o schema oficial da versao instalada do FreeRADIUS.

-- Tabela radcheck (credenciais de autenticação)
-- Nota: No sistema atual, não inserimos tokens aqui porque são gerados dinamicamente
-- Mas esta tabela pode ser usada para autenticação tradicional (CPF/senha)
CREATE TABLE IF NOT EXISTS radcheck (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(64) NOT NULL DEFAULT '' COMMENT 'Nome de usuário (matrícula ou token)',
    attribute VARCHAR(64) NOT NULL DEFAULT '' COMMENT 'Atributo RADIUS',
    op CHAR(2) NOT NULL DEFAULT '==' COMMENT 'Operador',
    value VARCHAR(253) NOT NULL DEFAULT '' COMMENT 'Valor do atributo',
    INDEX username (username(32))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='Tabela de credenciais RADIUS';

-- Tabela radreply (respostas RADIUS)
CREATE TABLE IF NOT EXISTS radreply (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(64) NOT NULL DEFAULT '' COMMENT 'Nome de usuário',
    attribute VARCHAR(64) NOT NULL DEFAULT '' COMMENT 'Atributo RADIUS',
    op CHAR(2) NOT NULL DEFAULT '=' COMMENT 'Operador',
    value VARCHAR(253) NOT NULL DEFAULT '' COMMENT 'Valor do atributo',
    INDEX username (username(32))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='Tabela de respostas RADIUS';

-- Tabela radacct (accounting - sessões)
CREATE TABLE IF NOT EXISTS radacct (
    radacctid BIGINT AUTO_INCREMENT PRIMARY KEY,
    acctsessionid VARCHAR(64) NOT NULL DEFAULT '' COMMENT 'ID da sessão',
    acctuniqueid VARCHAR(32) NOT NULL DEFAULT '' COMMENT 'ID único da sessão',
    username VARCHAR(64) NOT NULL DEFAULT '' COMMENT 'Nome de usuário',
    realm VARCHAR(64) DEFAULT '' COMMENT 'Realm',
    nasipaddress VARCHAR(15) NOT NULL DEFAULT '' COMMENT 'IP do NAS (Access Point)',
    nasportid VARCHAR(15) DEFAULT NULL COMMENT 'Porta do NAS',
    nasporttype VARCHAR(32) DEFAULT NULL COMMENT 'Tipo de porta',
    acctstarttime DATETIME DEFAULT NULL COMMENT 'Início da sessão',
    acctstoptime DATETIME DEFAULT NULL COMMENT 'Fim da sessão',
    acctsessiontime INT DEFAULT NULL COMMENT 'Duração da sessão (segundos)',
    acctauthentic VARCHAR(32) DEFAULT NULL COMMENT 'Método de autenticação',
    connectinfo_start VARCHAR(50) DEFAULT NULL COMMENT 'Info de conexão inicial',
    connectinfo_stop VARCHAR(50) DEFAULT NULL COMMENT 'Info de conexão final',
    acctinputoctets BIGINT DEFAULT NULL COMMENT 'Bytes recebidos',
    acctoutputoctets BIGINT DEFAULT NULL COMMENT 'Bytes enviados',
    calledstationid VARCHAR(50) NOT NULL DEFAULT '' COMMENT 'SSID',
    callingstationid VARCHAR(50) NOT NULL DEFAULT '' COMMENT 'MAC do cliente',
    acctterminatecause VARCHAR(32) NOT NULL DEFAULT '' COMMENT 'Causa do término',
    servicetype VARCHAR(32) DEFAULT NULL COMMENT 'Tipo de serviço',
    framedprotocol VARCHAR(32) DEFAULT NULL COMMENT 'Protocolo',
    framedipaddress VARCHAR(15) NOT NULL DEFAULT '' COMMENT 'IP atribuído',
    INDEX acctsessionid (acctsessionid),
    INDEX acctuniqueid (acctuniqueid),
    INDEX username (username),
    INDEX framedipaddress (framedipaddress),
    INDEX acctstarttime (acctstarttime),
    INDEX acctstoptime (acctstoptime),
    INDEX nasipaddress (nasipaddress)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='Tabela de accounting RADIUS';

-- Reabilitar verificações de foreign key
SET FOREIGN_KEY_CHECKS = 1;

-- Commit da transação
COMMIT;

-- Exemplo de inserção de usuário de teste
-- Descomente e ajuste conforme necessário
/*
INSERT INTO usuarios (matricula, nome, cpf, data_nascimento) 
VALUES 
    ('202012345', 'Maria Silva Santos', '12345678901', '1995-05-15');
*/
