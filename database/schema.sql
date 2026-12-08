-- ============================================================================
-- Financial Health Assessment System - MySQL 8+ Database Schema
-- Generated strictly from active JPA @Entity models in financial-be
-- Total tables: 38
-- ============================================================================

CREATE DATABASE IF NOT EXISTS `financial_system`
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;
USE `financial_system`;

SET FOREIGN_KEY_CHECKS = 0;

-- Table: `financial_indicators` (Entity: FinancialIndicator)
CREATE TABLE IF NOT EXISTS `financial_indicators` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `indicator_code` VARCHAR(50) NOT NULL,
    `indicator_name` VARCHAR(255) NOT NULL,
    `indicator_name_en` VARCHAR(255) NULL,
    `statement_type` VARCHAR(50) NOT NULL,
    `data_type` VARCHAR(50) NULL,
    `unit` VARCHAR(50) NOT NULL,
    `description` VARCHAR(500) NULL,
    `is_active` BIT(1) NOT NULL,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    PRIMARY KEY (`id`),
    CONSTRAINT `uk_financial_indicators_indicator_code` UNIQUE (`indicator_code`),
    UNIQUE INDEX `idx_fi_indicator_code` (`indicator_code`),
    INDEX `idx_fi_statement_type` (`statement_type`),
    INDEX `idx_fi_is_active` (`is_active`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `accounting_indicator_mappings` (Entity: AccountingIndicatorMapping)
CREATE TABLE IF NOT EXISTS `accounting_indicator_mappings` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `indicator_id` BIGINT NOT NULL,
    `accounting_standard` VARCHAR(50) NOT NULL,
    `statement_type` VARCHAR(50) NOT NULL,
    `source_code` VARCHAR(50) NULL,
    `source_key` VARCHAR(100) NULL,
    `source_label` VARCHAR(255) NULL,
    `mapping_status` VARCHAR(50) NOT NULL,
    `effective_from` DATE NULL,
    `effective_to` DATE NULL,
    PRIMARY KEY (`id`),
    INDEX `idx_aim_lookup_code` (`accounting_standard`, `statement_type`, `source_code`),
    INDEX `idx_aim_lookup_key` (`accounting_standard`, `statement_type`, `source_key`),
    INDEX `idx_aim_standard_status` (`accounting_standard`, `mapping_status`),
    INDEX `idx_aim_indicator_id` (`indicator_id`),
    CONSTRAINT `fk_accounting_indicator_mappings_indicator_id` FOREIGN KEY (`indicator_id`) REFERENCES `financial_indicators` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `admin_audit_logs` (Entity: AdminAuditLog)
CREATE TABLE IF NOT EXISTS `admin_audit_logs` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `admin_id` BIGINT NULL,
    `admin_email` VARCHAR(255) NULL,
    `action` VARCHAR(60) NOT NULL,
    `target_type` VARCHAR(40) NOT NULL,
    `target_id` BIGINT NULL,
    `detail` VARCHAR(2000) NULL,
    `created_at` DATETIME(6) NOT NULL,
    PRIMARY KEY (`id`),
    INDEX `idx_audit_target` (`target_type`, `target_id`),
    INDEX `idx_audit_created` (`created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `users` (Entity: User)
CREATE TABLE IF NOT EXISTS `users` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `full_name` VARCHAR(255) NOT NULL,
    `email` VARCHAR(255) NOT NULL,
    `password` VARCHAR(255) NULL,
    `phone_number` VARCHAR(255) NULL,
    `avatar_url` VARCHAR(255) NULL,
    `status` VARCHAR(20) NOT NULL,
    `role` varchar(20) not null default 'USER',
    `provider` VARCHAR(20) NOT NULL,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NULL,
    PRIMARY KEY (`id`),
    CONSTRAINT `uk_users_email` UNIQUE (`email`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `companies` (Entity: Company)
CREATE TABLE IF NOT EXISTS `companies` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `user_id` BIGINT NOT NULL,
    `tax_code` VARCHAR(20) NOT NULL,
    `company_name` VARCHAR(255) NOT NULL,
    `company_name_en` VARCHAR(255) NULL,
    `short_name` VARCHAR(100) NULL,
    `company_type` VARCHAR(50) NOT NULL,
    `main_business_line` VARCHAR(255) NOT NULL,
    `established_date` DATE NULL,
    `legal_representative` VARCHAR(255) NULL,
    `address` VARCHAR(255) NOT NULL,
    `ward` VARCHAR(100) NOT NULL,
    `province` VARCHAR(100) NOT NULL,
    `phone` VARCHAR(20) NULL,
    `email` VARCHAR(100) NULL,
    `website` VARCHAR(255) NULL,
    `status` VARCHAR(20) NOT NULL,
    `deleted` BIT(1) NOT NULL,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NULL,
    PRIMARY KEY (`id`),
    CONSTRAINT `uk_companies_user_id` UNIQUE (`user_id`),
    CONSTRAINT `uk_companies_tax_code` UNIQUE (`tax_code`),
    INDEX `idx_companies_user_id` (`user_id`),
    INDEX `idx_companies_tax_code` (`tax_code`),
    CONSTRAINT `fk_companies_user_id` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `industry_groups` (Entity: IndustryGroup)
CREATE TABLE IF NOT EXISTS `industry_groups` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `group_code` VARCHAR(60) NOT NULL,
    `group_name` VARCHAR(255) NOT NULL,
    `description` VARCHAR(500) NULL,
    `is_system_default` BIT(1) NOT NULL,
    `is_active` BIT(1) NOT NULL,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    PRIMARY KEY (`id`),
    CONSTRAINT `uk_industry_groups_group_code` UNIQUE (`group_code`),
    UNIQUE INDEX `idx_ig_group_code` (`group_code`),
    INDEX `idx_ig_is_active` (`is_active`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `loan_applications` (Entity: LoanApplication)
CREATE TABLE IF NOT EXISTS `loan_applications` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `application_code` VARCHAR(50) NOT NULL,
    `created_by_id` BIGINT NOT NULL,
    `industry_group_id` BIGINT NOT NULL,
    `company_name` VARCHAR(255) NOT NULL,
    `tax_code` VARCHAR(30) NULL,
    `company_type` VARCHAR(50) NULL,
    `business_detail` VARCHAR(500) NULL,
    `established_date` DATE NULL,
    `legal_representative` VARCHAR(255) NULL,
    `address` VARCHAR(500) NULL,
    `phone` VARCHAR(30) NULL,
    `email` VARCHAR(150) NULL,
    `website` VARCHAR(255) NULL,
    `loan_purpose` TEXT NULL,
    `requested_amount` DECIMAL(24, 2) NULL,
    `loan_term_months` INT NULL,
    `borrowing_method` VARCHAR(255) NULL,
    `repayment_method` VARCHAR(255) NULL,
    `collateral_info` TEXT NULL,
    `analyst_notes` TEXT NULL,
    `workflow_status` VARCHAR(40) NOT NULL,
    `deleted` BIT(1) NOT NULL,
    `deleted_at` DATETIME(6) NULL,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    PRIMARY KEY (`id`),
    CONSTRAINT `uk_loan_applications_application_code` UNIQUE (`application_code`),
    INDEX `idx_la_created_by` (`created_by_id`),
    INDEX `idx_la_tax_code` (`tax_code`),
    INDEX `idx_la_industry_group` (`industry_group_id`),
    UNIQUE INDEX `idx_la_app_code` (`application_code`),
    CONSTRAINT `fk_loan_applications_created_by_id` FOREIGN KEY (`created_by_id`) REFERENCES `users` (`id`),
    CONSTRAINT `fk_loan_applications_industry_group_id` FOREIGN KEY (`industry_group_id`) REFERENCES `industry_groups` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `financial_statements` (Entity: FinancialStatement)
CREATE TABLE IF NOT EXISTS `financial_statements` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `loan_application_id` BIGINT NULL,
    `company_id` BIGINT NULL,
    `uploaded_by_id` BIGINT NOT NULL,
    `file_name` VARCHAR(255) NOT NULL,
    `file_path` VARCHAR(255) NULL,
    `supabase_storage_path` VARCHAR(500) NULL,
    `supabase_file_url` VARCHAR(1000) NULL,
    `file_size` BIGINT NOT NULL,
    `content_type` VARCHAR(255) NULL,
    `accounting_standard` VARCHAR(255) NULL,
    `fiscal_year` INT NULL,
    `period` VARCHAR(255) NULL,
    `as_of_date` DATE NULL,
    `current_period_label` VARCHAR(255) NULL,
    `previous_period_label` VARCHAR(255) NULL,
    `unit` VARCHAR(255) NULL,
    `processing_status` VARCHAR(30) NOT NULL,
    `ocr_request_id` VARCHAR(255) NULL,
    `original_ocr_response` LONGTEXT NULL,
    `error_code` VARCHAR(255) NULL,
    `error_message` VARCHAR(1000) NULL,
    `uploaded_at` DATETIME(6) NULL,
    `processing_started_at` DATETIME(6) NULL,
    `processing_completed_at` DATETIME(6) NULL,
    `is_draft` BIT(1) NOT NULL,
    `deleted` BIT(1) NOT NULL,
    `deleted_at` DATETIME(6) NULL,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    PRIMARY KEY (`id`),
    CONSTRAINT `fk_financial_statements_loan_application_id` FOREIGN KEY (`loan_application_id`) REFERENCES `loan_applications` (`id`),
    CONSTRAINT `fk_financial_statements_company_id` FOREIGN KEY (`company_id`) REFERENCES `companies` (`id`),
    CONSTRAINT `fk_financial_statements_uploaded_by_id` FOREIGN KEY (`uploaded_by_id`) REFERENCES `users` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `financial_calculations` (Entity: FinancialCalculation)
CREATE TABLE IF NOT EXISTS `financial_calculations` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `financial_statement_id` BIGINT NOT NULL,
    `calculation_version` INT NOT NULL,
    `confirmed_data_version` VARCHAR(100) NULL,
    `status` VARCHAR(30) NOT NULL,
    `calculated_at` DATETIME(6) NOT NULL,
    `created_at` DATETIME(6) NOT NULL,
    PRIMARY KEY (`id`),
    INDEX `idx_fc_statement_version` (`financial_statement_id`, `calculation_version`),
    INDEX `idx_fc_statement_id` (`financial_statement_id`),
    CONSTRAINT `fk_financial_calculations_financial_statement_id` FOREIGN KEY (`financial_statement_id`) REFERENCES `financial_statements` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `validation_executions` (Entity: ValidationExecution)
CREATE TABLE IF NOT EXISTS `validation_executions` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `financial_statement_id` BIGINT NOT NULL,
    `confirmed_data_version` VARCHAR(100) NULL,
    `accounting_standard` VARCHAR(30) NULL,
    `execution_status` VARCHAR(30) NOT NULL,
    `total_rules` INT NOT NULL,
    `passed_rules` INT NOT NULL,
    `warning_rules` INT NOT NULL,
    `failed_rules` INT NOT NULL,
    `review_required_rules` INT NOT NULL,
    `error_rules` INT NOT NULL,
    `not_applicable_rules` INT NOT NULL,
    `executed_at` DATETIME(6) NOT NULL,
    `created_at` DATETIME(6) NOT NULL,
    PRIMARY KEY (`id`),
    INDEX `idx_ve_statement_id` (`financial_statement_id`),
    INDEX `idx_ve_executed_at` (`executed_at`),
    CONSTRAINT `fk_validation_executions_financial_statement_id` FOREIGN KEY (`financial_statement_id`) REFERENCES `financial_statements` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `assessments` (Entity: Assessment)
CREATE TABLE IF NOT EXISTS `assessments` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `financial_statement_id` BIGINT NOT NULL,
    `company_id` BIGINT NULL,
    `assessment_version` INT NOT NULL,
    `confirmed_data_version` VARCHAR(100) NULL,
    `financial_calculation_id` BIGINT NOT NULL,
    `validation_execution_id` BIGINT NULL,
    `assessment_status` VARCHAR(30) NOT NULL,
    `scoring_status` VARCHAR(30) NOT NULL,
    `overall_score` DECIMAL(10, 2) NULL,
    `health_classification` VARCHAR(30) NOT NULL,
    `data_quality_status` VARCHAR(30) NOT NULL,
    `total_ratios` INT NOT NULL,
    `passed_ratios` INT NOT NULL,
    `failed_ratios` INT NOT NULL,
    `insufficient_data_ratios` INT NOT NULL,
    `not_configured_ratios` INT NOT NULL,
    `assessed_by_user_id` BIGINT NULL,
    `assessment_notes` VARCHAR(1000) NULL,
    `assessed_at` DATETIME(6) NOT NULL,
    `created_at` DATETIME(6) NOT NULL,
    PRIMARY KEY (`id`),
    INDEX `idx_as_statement_version` (`financial_statement_id`, `assessment_version`),
    INDEX `idx_as_statement_id` (`financial_statement_id`),
    INDEX `idx_as_company_id` (`company_id`),
    INDEX `idx_as_assessed_at` (`assessed_at`),
    CONSTRAINT `fk_assessments_financial_statement_id` FOREIGN KEY (`financial_statement_id`) REFERENCES `financial_statements` (`id`),
    CONSTRAINT `fk_assessments_company_id` FOREIGN KEY (`company_id`) REFERENCES `companies` (`id`),
    CONSTRAINT `fk_assessments_financial_calculation_id` FOREIGN KEY (`financial_calculation_id`) REFERENCES `financial_calculations` (`id`),
    CONSTRAINT `fk_assessments_validation_execution_id` FOREIGN KEY (`validation_execution_id`) REFERENCES `validation_executions` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `risk_analyses` (Entity: RiskAnalysis)
CREATE TABLE IF NOT EXISTS `risk_analyses` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `financial_statement_id` BIGINT NOT NULL,
    `company_id` BIGINT NULL,
    `assessment_id` BIGINT NOT NULL,
    `financial_calculation_id` BIGINT NOT NULL,
    `validation_execution_id` BIGINT NULL,
    `analysis_version` INT NOT NULL,
    `confirmed_data_version` VARCHAR(100) NULL,
    `execution_status` VARCHAR(30) NOT NULL,
    `total_risks` INT NOT NULL,
    `low_risks` INT NOT NULL,
    `medium_risks` INT NOT NULL,
    `high_risks` INT NOT NULL,
    `critical_risks` INT NOT NULL,
    `resolved_risks` INT NOT NULL,
    `not_configured_count` INT NOT NULL,
    `insufficient_data_count` INT NOT NULL,
    `analyzed_at` DATETIME(6) NOT NULL,
    `analysis_notes` VARCHAR(1000) NULL,
    `created_at` DATETIME(6) NOT NULL,
    PRIMARY KEY (`id`),
    INDEX `idx_ra_statement_version` (`financial_statement_id`, `analysis_version`),
    INDEX `idx_ra_statement_id` (`financial_statement_id`),
    INDEX `idx_ra_company_id` (`company_id`),
    INDEX `idx_ra_analyzed_at` (`analyzed_at`),
    CONSTRAINT `fk_risk_analyses_financial_statement_id` FOREIGN KEY (`financial_statement_id`) REFERENCES `financial_statements` (`id`),
    CONSTRAINT `fk_risk_analyses_company_id` FOREIGN KEY (`company_id`) REFERENCES `companies` (`id`),
    CONSTRAINT `fk_risk_analyses_assessment_id` FOREIGN KEY (`assessment_id`) REFERENCES `assessments` (`id`),
    CONSTRAINT `fk_risk_analyses_financial_calculation_id` FOREIGN KEY (`financial_calculation_id`) REFERENCES `financial_calculations` (`id`),
    CONSTRAINT `fk_risk_analyses_validation_execution_id` FOREIGN KEY (`validation_execution_id`) REFERENCES `validation_executions` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `ai_analyses` (Entity: AIAnalysis)
CREATE TABLE IF NOT EXISTS `ai_analyses` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `assessment_id` BIGINT NOT NULL,
    `financial_statement_id` BIGINT NOT NULL,
    `company_id` BIGINT NULL,
    `financial_calculation_id` BIGINT NULL,
    `validation_execution_id` BIGINT NULL,
    `risk_analysis_id` BIGINT NULL,
    `analysis_version` INT NOT NULL,
    `confirmed_data_version` VARCHAR(100) NULL,
    `provider` VARCHAR(100) NULL,
    `model` VARCHAR(100) NULL,
    `status` VARCHAR(30) NOT NULL,
    `review_status` VARCHAR(30) NOT NULL,
    `executive_summary` TEXT NULL,
    `ai_generated_comment` LONGTEXT NULL,
    `final_comment` LONGTEXT NULL,
    `error_code` VARCHAR(100) NULL,
    `error_message` VARCHAR(1000) NULL,
    `raw_provider_response` LONGTEXT NULL,
    `completed_at` DATETIME(6) NULL,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    PRIMARY KEY (`id`),
    INDEX `idx_aia_assessment_version` (`assessment_id`, `analysis_version`),
    INDEX `idx_aia_assessment_id` (`assessment_id`),
    INDEX `idx_aia_statement_id` (`financial_statement_id`),
    INDEX `idx_aia_company_id` (`company_id`),
    INDEX `idx_aia_status` (`status`),
    INDEX `idx_aia_review_status` (`review_status`),
    CONSTRAINT `fk_ai_analyses_assessment_id` FOREIGN KEY (`assessment_id`) REFERENCES `assessments` (`id`),
    CONSTRAINT `fk_ai_analyses_financial_statement_id` FOREIGN KEY (`financial_statement_id`) REFERENCES `financial_statements` (`id`),
    CONSTRAINT `fk_ai_analyses_company_id` FOREIGN KEY (`company_id`) REFERENCES `companies` (`id`),
    CONSTRAINT `fk_ai_analyses_financial_calculation_id` FOREIGN KEY (`financial_calculation_id`) REFERENCES `financial_calculations` (`id`),
    CONSTRAINT `fk_ai_analyses_validation_execution_id` FOREIGN KEY (`validation_execution_id`) REFERENCES `validation_executions` (`id`),
    CONSTRAINT `fk_ai_analyses_risk_analysis_id` FOREIGN KEY (`risk_analysis_id`) REFERENCES `risk_analyses` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `ai_analysis_limitations` (Entity: AIAnalysisLimitation)
CREATE TABLE IF NOT EXISTS `ai_analysis_limitations` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `ai_analysis_id` BIGINT NOT NULL,
    `description` TEXT NOT NULL,
    `created_at` DATETIME(6) NOT NULL,
    PRIMARY KEY (`id`),
    INDEX `idx_aial_analysis_id` (`ai_analysis_id`),
    CONSTRAINT `fk_ai_analysis_limitations_ai_analysis_id` FOREIGN KEY (`ai_analysis_id`) REFERENCES `ai_analyses` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `ai_analysis_recommendations` (Entity: AIAnalysisRecommendation)
CREATE TABLE IF NOT EXISTS `ai_analysis_recommendations` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `ai_analysis_id` BIGINT NOT NULL,
    `title` VARCHAR(255) NOT NULL,
    `description` TEXT NULL,
    `priority` VARCHAR(30) NOT NULL,
    `related_risk` VARCHAR(255) NULL,
    `related_risk_id` VARCHAR(255) NULL,
    `created_at` DATETIME(6) NOT NULL,
    PRIMARY KEY (`id`),
    INDEX `idx_aiarc_analysis_id` (`ai_analysis_id`),
    CONSTRAINT `fk_ai_analysis_recommendations_ai_analysis_id` FOREIGN KEY (`ai_analysis_id`) REFERENCES `ai_analyses` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `ai_analysis_risks` (Entity: AIAnalysisRisk)
CREATE TABLE IF NOT EXISTS `ai_analysis_risks` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `ai_analysis_id` BIGINT NOT NULL,
    `title` VARCHAR(255) NOT NULL,
    `description` TEXT NULL,
    `severity` VARCHAR(30) NOT NULL,
    `category` VARCHAR(50) NOT NULL,
    `evidence` TEXT NULL,
    `source_risk_id` BIGINT NULL,
    `created_at` DATETIME(6) NOT NULL,
    PRIMARY KEY (`id`),
    INDEX `idx_aiar_analysis_id` (`ai_analysis_id`),
    INDEX `idx_aiar_category_severity` (`category`, `severity`),
    CONSTRAINT `fk_ai_analysis_risks_ai_analysis_id` FOREIGN KEY (`ai_analysis_id`) REFERENCES `ai_analyses` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `ai_analysis_strengths` (Entity: AIAnalysisStrength)
CREATE TABLE IF NOT EXISTS `ai_analysis_strengths` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `ai_analysis_id` BIGINT NOT NULL,
    `title` VARCHAR(255) NOT NULL,
    `description` TEXT NULL,
    `evidence` TEXT NULL,
    `created_at` DATETIME(6) NOT NULL,
    PRIMARY KEY (`id`),
    INDEX `idx_aias_analysis_id` (`ai_analysis_id`),
    CONSTRAINT `fk_ai_analysis_strengths_ai_analysis_id` FOREIGN KEY (`ai_analysis_id`) REFERENCES `ai_analyses` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `assessment_category_scores` (Entity: AssessmentCategoryScore)
CREATE TABLE IF NOT EXISTS `assessment_category_scores` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `assessment_id` BIGINT NOT NULL,
    `category` VARCHAR(50) NOT NULL,
    `category_name` VARCHAR(100) NOT NULL,
    `total_ratios` INT NOT NULL,
    `passed_ratios` INT NOT NULL,
    `failed_ratios` INT NOT NULL,
    `insufficient_data_ratios` INT NOT NULL,
    `not_configured_ratios` INT NOT NULL,
    `category_score` DECIMAL(10, 2) NULL,
    `scoring_status` VARCHAR(30) NOT NULL,
    `created_at` DATETIME(6) NOT NULL,
    PRIMARY KEY (`id`),
    INDEX `idx_acs_assessment_id` (`assessment_id`),
    INDEX `idx_acs_category` (`category`),
    CONSTRAINT `fk_assessment_category_scores_assessment_id` FOREIGN KEY (`assessment_id`) REFERENCES `assessments` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `financial_ratio_definitions` (Entity: FinancialRatioDefinition)
CREATE TABLE IF NOT EXISTS `financial_ratio_definitions` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `ratio_code` VARCHAR(50) NOT NULL,
    `ratio_name` VARCHAR(255) NOT NULL,
    `ratio_name_en` VARCHAR(255) NULL,
    `category` VARCHAR(50) NOT NULL,
    `formula_expression` VARCHAR(255) NULL,
    `unit` VARCHAR(50) NOT NULL,
    `evaluation_direction` VARCHAR(50) NOT NULL,
    `decimal_scale` INT NULL,
    `is_core_kpi` BIT(1) NOT NULL,
    `description` VARCHAR(500) NULL,
    `is_active` BIT(1) NOT NULL,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    PRIMARY KEY (`id`),
    CONSTRAINT `uk_financial_ratio_definitions_ratio_code` UNIQUE (`ratio_code`),
    UNIQUE INDEX `idx_frd_ratio_code` (`ratio_code`),
    INDEX `idx_frd_category` (`category`),
    INDEX `idx_frd_is_core_kpi` (`is_core_kpi`),
    INDEX `idx_frd_is_active` (`is_active`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `evaluation_criteria` (Entity: EvaluationCriteria)
CREATE TABLE IF NOT EXISTS `evaluation_criteria` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `ratio_definition_id` BIGINT NOT NULL,
    `criterion_name` VARCHAR(255) NOT NULL,
    `comparison_operator` VARCHAR(50) NOT NULL,
    `threshold_value` DECIMAL(19, 4) NULL,
    `minimum_value` DECIMAL(19, 4) NULL,
    `maximum_value` DECIMAL(19, 4) NULL,
    `unit` VARCHAR(50) NOT NULL,
    `description` VARCHAR(500) NULL,
    `is_active` BIT(1) NOT NULL,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    PRIMARY KEY (`id`),
    INDEX `idx_ec_ratio_id` (`ratio_definition_id`),
    INDEX `idx_ec_is_active` (`is_active`),
    INDEX `idx_ec_operator` (`comparison_operator`),
    CONSTRAINT `fk_evaluation_criteria_ratio_definition_id` FOREIGN KEY (`ratio_definition_id`) REFERENCES `financial_ratio_definitions` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `assessment_details` (Entity: AssessmentDetail)
CREATE TABLE IF NOT EXISTS `assessment_details` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `assessment_id` BIGINT NOT NULL,
    `ratio_definition_id` BIGINT NULL,
    `ratio_code_snapshot` VARCHAR(50) NOT NULL,
    `ratio_name_snapshot` VARCHAR(255) NOT NULL,
    `category` VARCHAR(50) NOT NULL,
    `calculated_value` DECIMAL(24, 4) NULL,
    `unit` VARCHAR(50) NOT NULL,
    `criterion_id` BIGINT NULL,
    `criterion_snapshot` VARCHAR(255) NULL,
    `comparison_operator_snapshot` VARCHAR(50) NULL,
    `threshold_value_snapshot` DECIMAL(19, 4) NULL,
    `minimum_value_snapshot` DECIMAL(19, 4) NULL,
    `maximum_value_snapshot` DECIMAL(19, 4) NULL,
    `industry_group_name_snapshot` VARCHAR(255) NULL,
    `safe_threshold_snapshot` DECIMAL(19, 4) NULL,
    `warning_threshold_snapshot` DECIMAL(19, 4) NULL,
    `industry_benchmark_snapshot` DECIMAL(19, 4) NULL,
    `band_status_snapshot` VARCHAR(30) NULL,
    `evaluation_status` VARCHAR(30) NOT NULL,
    `evaluation_explanation` VARCHAR(1000) NULL,
    `created_at` DATETIME(6) NOT NULL,
    PRIMARY KEY (`id`),
    INDEX `idx_ad_assessment_id` (`assessment_id`),
    INDEX `idx_ad_ratio_code` (`ratio_code_snapshot`),
    INDEX `idx_ad_category` (`category`),
    INDEX `idx_ad_eval_status` (`evaluation_status`),
    CONSTRAINT `fk_assessment_details_assessment_id` FOREIGN KEY (`assessment_id`) REFERENCES `assessments` (`id`),
    CONSTRAINT `fk_assessment_details_ratio_definition_id` FOREIGN KEY (`ratio_definition_id`) REFERENCES `financial_ratio_definitions` (`id`),
    CONSTRAINT `fk_assessment_details_criterion_id` FOREIGN KEY (`criterion_id`) REFERENCES `evaluation_criteria` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `credit_packs` (Entity: CreditPack)
CREATE TABLE IF NOT EXISTS `credit_packs` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `code` VARCHAR(50) NOT NULL,
    `name` VARCHAR(255) NOT NULL,
    `feature` VARCHAR(20) NOT NULL,
    `quantity` INT NOT NULL,
    `price` DECIMAL(18, 0) NOT NULL,
    `active` BIT(1) NOT NULL,
    `sort_order` INT NOT NULL,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    PRIMARY KEY (`id`),
    CONSTRAINT `uk_credit_packs_code` UNIQUE (`code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `credit_wallets` (Entity: CreditWallet)
CREATE TABLE IF NOT EXISTS `credit_wallets` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `user_id` BIGINT NOT NULL,
    `feature` VARCHAR(20) NOT NULL,
    `source` VARCHAR(20) NOT NULL,
    `balance` INT NOT NULL,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    PRIMARY KEY (`id`),
    CONSTRAINT `uk_wallet_user_feature_source` UNIQUE (`user_id`, `feature`, `source`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `financial_calculation_results` (Entity: FinancialCalculationResult)
CREATE TABLE IF NOT EXISTS `financial_calculation_results` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `financial_calculation_id` BIGINT NOT NULL,
    `ratio_definition_id` BIGINT NULL,
    `ratio_code` VARCHAR(50) NOT NULL,
    `ratio_name` VARCHAR(255) NOT NULL,
    `category` VARCHAR(50) NOT NULL,
    `result_value` DECIMAL(24, 4) NULL,
    `unit` VARCHAR(50) NOT NULL,
    `is_core_kpi` BIT(1) NOT NULL,
    `status` VARCHAR(30) NOT NULL,
    `formula_snapshot` VARCHAR(255) NULL,
    `input_snapshot` TEXT NULL,
    `calculation_note` VARCHAR(500) NULL,
    `created_at` DATETIME(6) NOT NULL,
    PRIMARY KEY (`id`),
    INDEX `idx_fcr_calc_id` (`financial_calculation_id`),
    INDEX `idx_fcr_ratio_code` (`ratio_code`),
    INDEX `idx_fcr_is_core_kpi` (`is_core_kpi`),
    INDEX `idx_fcr_status` (`status`),
    CONSTRAINT `fk_financial_calculation_results_financial_calculation_id` FOREIGN KEY (`financial_calculation_id`) REFERENCES `financial_calculations` (`id`),
    CONSTRAINT `fk_financial_calculation_results_ratio_definition_id` FOREIGN KEY (`ratio_definition_id`) REFERENCES `financial_ratio_definitions` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `financial_ratio_inputs` (Entity: FinancialRatioInput)
CREATE TABLE IF NOT EXISTS `financial_ratio_inputs` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `ratio_definition_id` BIGINT NOT NULL,
    `indicator_id` BIGINT NOT NULL,
    `input_alias` VARCHAR(50) NULL,
    `input_order` INT NOT NULL,
    `required` BIT(1) NOT NULL,
    `period_reference` VARCHAR(50) NOT NULL,
    PRIMARY KEY (`id`),
    INDEX `idx_fri_ratio_order` (`ratio_definition_id`, `input_order`),
    INDEX `idx_fri_indicator_id` (`indicator_id`),
    CONSTRAINT `fk_financial_ratio_inputs_ratio_definition_id` FOREIGN KEY (`ratio_definition_id`) REFERENCES `financial_ratio_definitions` (`id`),
    CONSTRAINT `fk_financial_ratio_inputs_indicator_id` FOREIGN KEY (`indicator_id`) REFERENCES `financial_indicators` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `financial_statement_items` (Entity: FinancialStatementItem)
CREATE TABLE IF NOT EXISTS `financial_statement_items` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `financial_statement_id` BIGINT NOT NULL,
    `statement_type` VARCHAR(30) NOT NULL,
    `accounting_standard` VARCHAR(255) NULL,
    `code` VARCHAR(255) NOT NULL,
    `indicator_key` VARCHAR(255) NULL,
    `label` VARCHAR(255) NULL,
    `raw_label` VARCHAR(255) NULL,
    `current_value` DECIMAL(24, 4) NULL,
    `previous_value` DECIMAL(24, 4) NULL,
    `unit` VARCHAR(255) NULL,
    `source_page` INT NULL,
    `confidence` DECIMAL(6, 4) NULL,
    `mapping_status` VARCHAR(30) NOT NULL,
    `created_at` DATETIME(6) NOT NULL,
    PRIMARY KEY (`id`),
    CONSTRAINT `fk_financial_statement_items_financial_statement_id` FOREIGN KEY (`financial_statement_id`) REFERENCES `financial_statements` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `financial_statement_item_drafts` (Entity: FinancialStatementItemDraft)
CREATE TABLE IF NOT EXISTS `financial_statement_item_drafts` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `financial_statement_item_id` BIGINT NOT NULL,
    `current_value` DECIMAL(24, 4) NULL,
    `previous_value` DECIMAL(24, 4) NULL,
    `edited` BIT(1) NOT NULL,
    `edited_at` DATETIME(6) NULL,
    `updated_at` DATETIME(6) NOT NULL,
    PRIMARY KEY (`id`),
    CONSTRAINT `uk_financial_statement_item_drafts_financial_statement_item_id` UNIQUE (`financial_statement_item_id`),
    CONSTRAINT `fk_financial_statement_item_drafts_financial_statement_item_id` FOREIGN KEY (`financial_statement_item_id`) REFERENCES `financial_statement_items` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `risk_rules` (Entity: RiskRule)
CREATE TABLE IF NOT EXISTS `risk_rules` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `rule_code` VARCHAR(100) NOT NULL,
    `rule_name` VARCHAR(255) NOT NULL,
    `description` TEXT NULL,
    `risk_category` VARCHAR(50) NOT NULL,
    `ratio_code` VARCHAR(50) NULL,
    `comparison_operator` VARCHAR(50) NOT NULL,
    `threshold_value` DECIMAL(19, 4) NULL,
    `minimum_value` DECIMAL(19, 4) NULL,
    `maximum_value` DECIMAL(19, 4) NULL,
    `severity` VARCHAR(30) NOT NULL,
    `explanation_template` TEXT NULL,
    `recommendation_template` TEXT NULL,
    `potential_impact_template` TEXT NULL,
    `is_active` BIT(1) NOT NULL,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    PRIMARY KEY (`id`),
    CONSTRAINT `uk_risk_rules_rule_code` UNIQUE (`rule_code`),
    UNIQUE INDEX `idx_rr_rule_code` (`rule_code`),
    INDEX `idx_rr_category` (`risk_category`),
    INDEX `idx_rr_ratio_code` (`ratio_code`),
    INDEX `idx_rr_is_active` (`is_active`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `identified_risks` (Entity: IdentifiedRisk)
CREATE TABLE IF NOT EXISTS `identified_risks` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `risk_analysis_id` BIGINT NOT NULL,
    `risk_rule_id` BIGINT NULL,
    `rule_code_snapshot` VARCHAR(100) NULL,
    `risk_title` VARCHAR(255) NOT NULL,
    `risk_description` TEXT NULL,
    `risk_category` VARCHAR(50) NOT NULL,
    `severity` VARCHAR(30) NULL,
    `risk_status` VARCHAR(30) NOT NULL,
    `related_ratio_code` VARCHAR(50) NULL,
    `actual_value` DECIMAL(24, 4) NULL,
    `threshold_value` DECIMAL(19, 4) NULL,
    `potential_impact` TEXT NULL,
    `recommendation` TEXT NULL,
    `source_reference` VARCHAR(255) NULL,
    `detected_at` DATETIME(6) NOT NULL,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    PRIMARY KEY (`id`),
    INDEX `idx_ir_analysis_id` (`risk_analysis_id`),
    INDEX `idx_ir_category` (`risk_category`),
    INDEX `idx_ir_severity` (`severity`),
    INDEX `idx_ir_status` (`risk_status`),
    INDEX `idx_ir_ratio_code` (`related_ratio_code`),
    CONSTRAINT `fk_identified_risks_risk_analysis_id` FOREIGN KEY (`risk_analysis_id`) REFERENCES `risk_analyses` (`id`),
    CONSTRAINT `fk_identified_risks_risk_rule_id` FOREIGN KEY (`risk_rule_id`) REFERENCES `risk_rules` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `industry_thresholds` (Entity: IndustryThreshold)
CREATE TABLE IF NOT EXISTS `industry_thresholds` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `industry_group_id` BIGINT NOT NULL,
    `ratio_definition_id` BIGINT NOT NULL,
    `direction` VARCHAR(50) NOT NULL,
    `safe_threshold` DECIMAL(19, 4) NOT NULL,
    `warning_threshold` DECIMAL(19, 4) NOT NULL,
    `industry_benchmark` DECIMAL(19, 4) NOT NULL,
    `unit` VARCHAR(50) NOT NULL,
    `is_key_ratio` BIT(1) NOT NULL,
    `is_active` BIT(1) NOT NULL,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    PRIMARY KEY (`id`),
    CONSTRAINT `uk_it_group_ratio` UNIQUE (`industry_group_id`, `ratio_definition_id`),
    INDEX `idx_it_group_id` (`industry_group_id`),
    INDEX `idx_it_ratio_id` (`ratio_definition_id`),
    INDEX `idx_it_is_active` (`is_active`),
    CONSTRAINT `fk_industry_thresholds_industry_group_id` FOREIGN KEY (`industry_group_id`) REFERENCES `industry_groups` (`id`),
    CONSTRAINT `fk_industry_thresholds_ratio_definition_id` FOREIGN KEY (`ratio_definition_id`) REFERENCES `financial_ratio_definitions` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `payment_orders` (Entity: PaymentOrder)
CREATE TABLE IF NOT EXISTS `payment_orders` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `user_id` BIGINT NOT NULL,
    `item_type` VARCHAR(20) NOT NULL,
    `item_id` BIGINT NOT NULL,
    `item_code` VARCHAR(50) NOT NULL,
    `item_name` VARCHAR(255) NOT NULL,
    `amount` DECIMAL(18, 0) NOT NULL,
    `status` VARCHAR(20) NOT NULL,
    `txn_ref` VARCHAR(64) NOT NULL,
    `provider` VARCHAR(30) NOT NULL,
    `provider_txn_no` VARCHAR(64) NULL,
    `is_mock` BIT(1) NOT NULL,
    `qr_payload` VARCHAR(2000) NULL,
    `qr_image_url` VARCHAR(1000) NULL,
    `bank_code` VARCHAR(30) NULL,
    `bank_account_no` VARCHAR(50) NULL,
    `bank_account_name` VARCHAR(120) NULL,
    `expires_at` DATETIME(6) NOT NULL,
    `paid_at` DATETIME(6) NULL,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    PRIMARY KEY (`id`),
    CONSTRAINT `uk_payment_orders_txn_ref` UNIQUE (`txn_ref`),
    INDEX `idx_po_user_created` (`user_id`, `created_at`),
    INDEX `idx_po_status_expires` (`status`, `expires_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `plans` (Entity: Plan)
CREATE TABLE IF NOT EXISTS `plans` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `code` VARCHAR(50) NOT NULL,
    `name` VARCHAR(255) NOT NULL,
    `description` VARCHAR(1000) NULL,
    `price` DECIMAL(18, 0) NOT NULL,
    `billing_cycle` VARCHAR(20) NOT NULL,
    `ocr_quota` INT NOT NULL,
    `ai_quota` INT NOT NULL,
    `export_quota` INT NOT NULL,
    `active` BIT(1) NOT NULL,
    `sort_order` INT NOT NULL,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    PRIMARY KEY (`id`),
    CONSTRAINT `uk_plans_code` UNIQUE (`code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `refresh_tokens` (Entity: RefreshToken)
CREATE TABLE IF NOT EXISTS `refresh_tokens` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `user_id` BIGINT NOT NULL,
    `token_hash` VARCHAR(64) NOT NULL,
    `expiry_date` VARCHAR(255) NOT NULL,
    `revoked` BIT(1) NOT NULL,
    `created_at` DATETIME(6) NOT NULL,
    PRIMARY KEY (`id`),
    CONSTRAINT `uk_refresh_tokens_token_hash` UNIQUE (`token_hash`),
    UNIQUE INDEX `idx_refresh_tokens_token_hash` (`token_hash`),
    INDEX `idx_refresh_tokens_user_id` (`user_id`),
    CONSTRAINT `fk_refresh_tokens_user_id` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `scoring_configurations` (Entity: ScoringConfiguration)
CREATE TABLE IF NOT EXISTS `scoring_configurations` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `config_name` VARCHAR(100) NOT NULL,
    `description` VARCHAR(500) NULL,
    `ratio_weights_json` TEXT NULL,
    `category_weights_json` TEXT NULL,
    `score_scale` DECIMAL(5, 2) NULL,
    `classification_rules_json` TEXT NULL,
    `is_active` BIT(1) NOT NULL,
    `is_approved` BIT(1) NOT NULL,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    PRIMARY KEY (`id`),
    CONSTRAINT `uk_scoring_configurations_config_name` UNIQUE (`config_name`),
    INDEX `idx_sc_is_active` (`is_active`),
    INDEX `idx_sc_is_approved` (`is_approved`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `subscriptions` (Entity: Subscription)
CREATE TABLE IF NOT EXISTS `subscriptions` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `user_id` BIGINT NOT NULL,
    `plan_id` BIGINT NULL,
    `plan_code` VARCHAR(50) NOT NULL,
    `plan_name` VARCHAR(255) NOT NULL,
    `status` VARCHAR(20) NOT NULL,
    `start_at` DATETIME(6) NOT NULL,
    `end_at` DATETIME(6) NOT NULL,
    `auto_renew` BIT(1) NOT NULL,
    `limit_ocr` INT NOT NULL,
    `limit_ai` INT NOT NULL,
    `limit_export` INT NOT NULL,
    `used_ocr` INT NOT NULL,
    `used_ai` INT NOT NULL,
    `used_export` INT NOT NULL,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    PRIMARY KEY (`id`),
    INDEX `idx_sub_user_status` (`user_id`, `status`, `end_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `usage_logs` (Entity: UsageLog)
CREATE TABLE IF NOT EXISTS `usage_logs` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `user_id` BIGINT NOT NULL,
    `feature` VARCHAR(20) NOT NULL,
    `ref_id` BIGINT NOT NULL,
    `source` VARCHAR(20) NOT NULL,
    `subscription_id` BIGINT NULL,
    `status` VARCHAR(20) NOT NULL,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    PRIMARY KEY (`id`),
    INDEX `idx_usage_user_feature_ref` (`user_id`, `feature`, `ref_id`),
    INDEX `idx_usage_feature_ref` (`feature`, `ref_id`),
    INDEX `idx_usage_created` (`created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `validation_rules` (Entity: ValidationRule)
CREATE TABLE IF NOT EXISTS `validation_rules` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `rule_code` VARCHAR(100) NOT NULL,
    `rule_name` VARCHAR(255) NOT NULL,
    `description` VARCHAR(500) NULL,
    `accounting_standard` VARCHAR(30) NULL,
    `statement_type` VARCHAR(30) NULL,
    `category` VARCHAR(50) NOT NULL,
    `severity` VARCHAR(30) NOT NULL,
    `configuration` TEXT NULL,
    `tolerance_value` DECIMAL(24, 4) NULL,
    `tolerance_type` VARCHAR(30) NULL,
    `is_active` BIT(1) NOT NULL,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    PRIMARY KEY (`id`),
    CONSTRAINT `uk_validation_rules_rule_code` UNIQUE (`rule_code`),
    UNIQUE INDEX `idx_vr_rule_code` (`rule_code`),
    INDEX `idx_vr_standard_cat` (`accounting_standard`, `category`),
    INDEX `idx_vr_is_active` (`is_active`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Table: `validation_results` (Entity: ValidationResult)
CREATE TABLE IF NOT EXISTS `validation_results` (
    `id` BIGINT NOT NULL AUTO_INCREMENT,
    `validation_execution_id` BIGINT NOT NULL,
    `validation_rule_id` BIGINT NULL,
    `rule_code_snapshot` VARCHAR(100) NOT NULL,
    `rule_name_snapshot` VARCHAR(255) NOT NULL,
    `category` VARCHAR(50) NOT NULL,
    `status` VARCHAR(30) NOT NULL,
    `severity` VARCHAR(30) NOT NULL,
    `expected_value` DECIMAL(24, 4) NULL,
    `actual_value` DECIMAL(24, 4) NULL,
    `difference_value` DECIMAL(24, 4) NULL,
    `tolerance_value` DECIMAL(24, 4) NULL,
    `explanation` VARCHAR(1000) NULL,
    `affected_indicators` VARCHAR(500) NULL,
    `source_pages` VARCHAR(100) NULL,
    `created_at` DATETIME(6) NOT NULL,
    PRIMARY KEY (`id`),
    INDEX `idx_vr_execution_id` (`validation_execution_id`),
    INDEX `idx_vr_rule_code_snap` (`rule_code_snapshot`),
    INDEX `idx_vr_status` (`status`),
    INDEX `idx_vr_category` (`category`),
    CONSTRAINT `fk_validation_results_validation_execution_id` FOREIGN KEY (`validation_execution_id`) REFERENCES `validation_executions` (`id`),
    CONSTRAINT `fk_validation_results_validation_rule_id` FOREIGN KEY (`validation_rule_id`) REFERENCES `validation_rules` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

SET FOREIGN_KEY_CHECKS = 1;
