-- Migration: Monetization (Plans, Subscriptions, Credit Wallets, Usage Logs, Payment Orders, Admin Audit Logs)
-- Target DBMS: MySQL 8+ (ready for Flyway/Liquibase or manual production rollout)

ALTER TABLE users
    ADD COLUMN IF NOT EXISTS role VARCHAR(20) NOT NULL DEFAULT 'USER';

CREATE TABLE IF NOT EXISTS plans (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    code VARCHAR(50) NOT NULL,
    name VARCHAR(255) NOT NULL,
    description VARCHAR(1000) NULL,
    price DECIMAL(18, 0) NOT NULL,
    billing_cycle VARCHAR(20) NOT NULL,
    ocr_quota INT NOT NULL DEFAULT 0,
    ai_quota INT NOT NULL DEFAULT 0,
    export_quota INT NOT NULL DEFAULT 0,
    active BIT(1) NOT NULL DEFAULT b'1',
    sort_order INT NOT NULL DEFAULT 0,
    created_at DATETIME(6) NOT NULL,
    updated_at DATETIME(6) NOT NULL,
    CONSTRAINT uk_plans_code UNIQUE (code)
);

CREATE TABLE IF NOT EXISTS credit_packs (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    code VARCHAR(50) NOT NULL,
    name VARCHAR(255) NOT NULL,
    feature VARCHAR(20) NOT NULL,
    quantity INT NOT NULL,
    price DECIMAL(18, 0) NOT NULL,
    active BIT(1) NOT NULL DEFAULT b'1',
    sort_order INT NOT NULL DEFAULT 0,
    created_at DATETIME(6) NOT NULL,
    updated_at DATETIME(6) NOT NULL,
    CONSTRAINT uk_credit_packs_code UNIQUE (code)
);

CREATE TABLE IF NOT EXISTS subscriptions (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    plan_id BIGINT NULL,
    plan_code VARCHAR(50) NOT NULL,
    plan_name VARCHAR(255) NOT NULL,
    status VARCHAR(20) NOT NULL,
    start_at DATETIME(6) NOT NULL,
    end_at DATETIME(6) NOT NULL,
    auto_renew BIT(1) NOT NULL DEFAULT b'0',
    limit_ocr INT NOT NULL DEFAULT 0,
    limit_ai INT NOT NULL DEFAULT 0,
    limit_export INT NOT NULL DEFAULT 0,
    used_ocr INT NOT NULL DEFAULT 0,
    used_ai INT NOT NULL DEFAULT 0,
    used_export INT NOT NULL DEFAULT 0,
    created_at DATETIME(6) NOT NULL,
    updated_at DATETIME(6) NOT NULL,
    INDEX idx_sub_user_status (user_id, status, end_at)
);

CREATE TABLE IF NOT EXISTS credit_wallets (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    feature VARCHAR(20) NOT NULL,
    source VARCHAR(20) NOT NULL,
    balance INT NOT NULL DEFAULT 0,
    created_at DATETIME(6) NOT NULL,
    updated_at DATETIME(6) NOT NULL,
    CONSTRAINT uk_wallet_user_feature_source UNIQUE (user_id, feature, source)
);

CREATE TABLE IF NOT EXISTS usage_logs (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    feature VARCHAR(20) NOT NULL,
    ref_id BIGINT NOT NULL,
    source VARCHAR(20) NOT NULL,
    subscription_id BIGINT NULL,
    status VARCHAR(20) NOT NULL,
    created_at DATETIME(6) NOT NULL,
    updated_at DATETIME(6) NOT NULL,
    INDEX idx_usage_user_feature_ref (user_id, feature, ref_id),
    INDEX idx_usage_feature_ref (feature, ref_id),
    INDEX idx_usage_created (created_at)
);

CREATE TABLE IF NOT EXISTS payment_orders (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    item_type VARCHAR(20) NOT NULL,
    item_id BIGINT NOT NULL,
    item_code VARCHAR(50) NOT NULL,
    item_name VARCHAR(255) NOT NULL,
    amount DECIMAL(18, 0) NOT NULL,
    status VARCHAR(20) NOT NULL,
    txn_ref VARCHAR(64) NOT NULL,
    provider VARCHAR(30) NOT NULL,
    provider_txn_no VARCHAR(64) NULL,
    is_mock BIT(1) NOT NULL DEFAULT b'1',
    qr_payload VARCHAR(2000) NULL,
    qr_image_url VARCHAR(1000) NULL,
    bank_code VARCHAR(30) NULL,
    bank_account_no VARCHAR(50) NULL,
    bank_account_name VARCHAR(120) NULL,
    expires_at DATETIME(6) NOT NULL,
    paid_at DATETIME(6) NULL,
    created_at DATETIME(6) NOT NULL,
    updated_at DATETIME(6) NOT NULL,
    CONSTRAINT uk_payment_orders_txn_ref UNIQUE (txn_ref),
    INDEX idx_po_user_created (user_id, created_at),
    INDEX idx_po_status_expires (status, expires_at)
);

CREATE TABLE IF NOT EXISTS admin_audit_logs (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    admin_id BIGINT NULL,
    admin_email VARCHAR(255) NULL,
    action VARCHAR(60) NOT NULL,
    target_type VARCHAR(40) NOT NULL,
    target_id BIGINT NULL,
    detail VARCHAR(2000) NULL,
    created_at DATETIME(6) NOT NULL,
    INDEX idx_audit_target (target_type, target_id),
    INDEX idx_audit_created (created_at)
);