-- =====================================================================
-- AI-Based Job Placement Prediction System — MySQL Initialization Script
-- Candidate-only application (NO admin tables, roles, or attendance).
-- Engine: InnoDB | Charset: utf8mb4
-- =====================================================================

CREATE DATABASE IF NOT EXISTS `job_placement_db`
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE `job_placement_db`;

-- 1. users
CREATE TABLE IF NOT EXISTS `users` (
  `id` INT AUTO_INCREMENT PRIMARY KEY,
  `full_name` VARCHAR(120) NOT NULL,
  `email` VARCHAR(180) NOT NULL UNIQUE,
  `password_hash` VARCHAR(255) NOT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX `ix_users_email` (`email`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. candidate_profiles
CREATE TABLE IF NOT EXISTS `candidate_profiles` (
  `id` INT AUTO_INCREMENT PRIMARY KEY,
  `user_id` INT NOT NULL UNIQUE,
  `qualification` VARCHAR(100) NOT NULL DEFAULT '',
  `degree` VARCHAR(120) NULL,
  `department` VARCHAR(120) NOT NULL DEFAULT '',
  `college` VARCHAR(200) NULL,
  `graduation_year` INT NULL,
  `academic_score_type` VARCHAR(20) NULL DEFAULT 'percentage',
  `academic_score_value` FLOAT NULL,
  `academic_percentage` FLOAT NULL,
  `internships_json` TEXT NULL,
  `projects_json` TEXT NULL,
  `experience_summary` TEXT NULL,
  `experience_score` FLOAT NULL,
  `is_self_reported` TINYINT(1) NOT NULL DEFAULT 1,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX `ix_candidate_profiles_user_id` (`user_id`),
  CONSTRAINT `fk_candidate_profiles_user` FOREIGN KEY (`user_id`) REFERENCES `users`(`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. resumes
CREATE TABLE IF NOT EXISTS `resumes` (
  `id` INT AUTO_INCREMENT PRIMARY KEY,
  `user_id` INT NOT NULL,
  `original_filename` VARCHAR(255) NOT NULL,
  `stored_filename` VARCHAR(255) NOT NULL UNIQUE,
  `file_path` VARCHAR(500) NOT NULL,
  `file_size_bytes` INT NOT NULL,
  `mime_type` VARCHAR(100) NOT NULL DEFAULT 'application/pdf',
  `extraction_status` VARCHAR(40) NOT NULL DEFAULT 'pending',
  `extraction_message` TEXT NULL,
  `page_count` INT NULL DEFAULT 0,
  `extracted_text` LONGTEXT NULL,
  `analysis_json` LONGTEXT NULL,
  `is_active` TINYINT(1) NOT NULL DEFAULT 1,
  `uploaded_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX `ix_resumes_user_id` (`user_id`),
  CONSTRAINT `fk_resumes_user` FOREIGN KEY (`user_id`) REFERENCES `users`(`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. skills
CREATE TABLE IF NOT EXISTS `skills` (
  `id` INT AUTO_INCREMENT PRIMARY KEY,
  `name` VARCHAR(100) NOT NULL UNIQUE,
  `normalized_name` VARCHAR(100) NOT NULL UNIQUE,
  `category` VARCHAR(60) NOT NULL DEFAULT 'Other',
  `aliases_json` TEXT NULL,
  `has_question_bank` TINYINT(1) NOT NULL DEFAULT 0,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX `ix_skills_normalized_name` (`normalized_name`),
  INDEX `ix_skills_category` (`category`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. candidate_skills
CREATE TABLE IF NOT EXISTS `candidate_skills` (
  `id` INT AUTO_INCREMENT PRIMARY KEY,
  `user_id` INT NOT NULL,
  `skill_id` INT NOT NULL,
  `source` VARCHAR(20) NOT NULL DEFAULT 'manual',
  `is_confirmed` TINYINT(1) NOT NULL DEFAULT 0,
  `is_selected_for_assessment` TINYINT(1) NOT NULL DEFAULT 1,
  `added_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY `uq_candidate_skill` (`user_id`, `skill_id`),
  INDEX `ix_candidate_skills_user_id` (`user_id`),
  INDEX `ix_candidate_skills_skill_id` (`skill_id`),
  CONSTRAINT `fk_candidate_skills_user` FOREIGN KEY (`user_id`) REFERENCES `users`(`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_candidate_skills_skill` FOREIGN KEY (`skill_id`) REFERENCES `skills`(`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. questions
CREATE TABLE IF NOT EXISTS `questions` (
  `id` INT AUTO_INCREMENT PRIMARY KEY,
  `skill_id` INT NOT NULL,
  `question_text` TEXT NOT NULL,
  `option_a` VARCHAR(500) NOT NULL,
  `option_b` VARCHAR(500) NOT NULL,
  `option_c` VARCHAR(500) NOT NULL,
  `option_d` VARCHAR(500) NOT NULL,
  `correct_option` CHAR(1) NOT NULL,
  `explanation` TEXT NOT NULL,
  `difficulty_level` VARCHAR(20) NOT NULL DEFAULT 'beginner',
  `source` VARCHAR(30) NOT NULL DEFAULT 'seeded',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX `ix_questions_skill_id` (`skill_id`),
  INDEX `ix_questions_difficulty` (`difficulty_level`),
  CONSTRAINT `fk_questions_skill` FOREIGN KEY (`skill_id`) REFERENCES `skills`(`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 7. assessments
CREATE TABLE IF NOT EXISTS `assessments` (
  `id` INT AUTO_INCREMENT PRIMARY KEY,
  `user_id` INT NOT NULL,
  `assessment_type` VARCHAR(30) NOT NULL,
  `skill_id` INT NULL,
  `skill_name` VARCHAR(100) NULL,
  `status` VARCHAR(30) NOT NULL DEFAULT 'in_progress',
  `total_questions` INT NOT NULL DEFAULT 0,
  `correct_answers` INT NOT NULL DEFAULT 0,
  `score_percentage` FLOAT NULL,
  `metadata_json` TEXT NULL,
  `started_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `completed_at` DATETIME NULL,
  INDEX `ix_assessments_user_id` (`user_id`),
  INDEX `ix_assessments_type` (`assessment_type`),
  INDEX `ix_assessments_status` (`status`),
  CONSTRAINT `fk_assessments_user` FOREIGN KEY (`user_id`) REFERENCES `users`(`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_assessments_skill` FOREIGN KEY (`skill_id`) REFERENCES `skills`(`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 8. assessment_questions
CREATE TABLE IF NOT EXISTS `assessment_questions` (
  `id` INT AUTO_INCREMENT PRIMARY KEY,
  `assessment_id` INT NOT NULL,
  `question_source` VARCHAR(30) NOT NULL,
  `question_ref_id` INT NOT NULL,
  `category_or_skill` VARCHAR(100) NOT NULL,
  `display_order` INT NOT NULL DEFAULT 1,
  INDEX `ix_assessment_questions_assessment_id` (`assessment_id`),
  CONSTRAINT `fk_assessment_questions_assessment` FOREIGN KEY (`assessment_id`) REFERENCES `assessments`(`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 9. candidate_answers
CREATE TABLE IF NOT EXISTS `candidate_answers` (
  `id` INT AUTO_INCREMENT PRIMARY KEY,
  `assessment_id` INT NOT NULL,
  `assessment_question_id` INT NOT NULL,
  `selected_option` CHAR(1) NULL,
  `is_correct` TINYINT(1) NOT NULL DEFAULT 0,
  `answered_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY `uq_assessment_question_answer` (`assessment_id`, `assessment_question_id`),
  INDEX `ix_candidate_answers_assessment_id` (`assessment_id`),
  CONSTRAINT `fk_candidate_answers_assessment` FOREIGN KEY (`assessment_id`) REFERENCES `assessments`(`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_candidate_answers_item` FOREIGN KEY (`assessment_question_id`) REFERENCES `assessment_questions`(`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 10. assessment_scores
CREATE TABLE IF NOT EXISTS `assessment_scores` (
  `id` INT AUTO_INCREMENT PRIMARY KEY,
  `user_id` INT NOT NULL,
  `assessment_id` INT NOT NULL,
  `assessment_type` VARCHAR(30) NOT NULL,
  `skill_or_category` VARCHAR(100) NOT NULL,
  `total_questions` INT NOT NULL DEFAULT 0,
  `correct_answers` INT NOT NULL DEFAULT 0,
  `score_percentage` FLOAT NOT NULL DEFAULT 0,
  `completion_status` VARCHAR(30) NOT NULL DEFAULT 'completed',
  `assessed_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX `ix_assessment_scores_user_id` (`user_id`),
  INDEX `ix_assessment_scores_assessment_id` (`assessment_id`),
  INDEX `ix_assessment_scores_type` (`assessment_type`),
  INDEX `ix_assessment_scores_skill_cat` (`skill_or_category`),
  CONSTRAINT `fk_assessment_scores_user` FOREIGN KEY (`user_id`) REFERENCES `users`(`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_assessment_scores_assessment` FOREIGN KEY (`assessment_id`) REFERENCES `assessments`(`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 11. aptitude_questions
CREATE TABLE IF NOT EXISTS `aptitude_questions` (
  `id` INT AUTO_INCREMENT PRIMARY KEY,
  `category` VARCHAR(60) NOT NULL,
  `question_text` TEXT NOT NULL,
  `option_a` VARCHAR(500) NOT NULL,
  `option_b` VARCHAR(500) NOT NULL,
  `option_c` VARCHAR(500) NOT NULL,
  `option_d` VARCHAR(500) NOT NULL,
  `correct_option` CHAR(1) NOT NULL,
  `explanation` TEXT NOT NULL,
  `difficulty_level` VARCHAR(20) NOT NULL DEFAULT 'beginner',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX `ix_aptitude_questions_category` (`category`),
  INDEX `ix_aptitude_questions_difficulty` (`difficulty_level`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 12. communication_questions
CREATE TABLE IF NOT EXISTS `communication_questions` (
  `id` INT AUTO_INCREMENT PRIMARY KEY,
  `category` VARCHAR(60) NOT NULL,
  `passage` TEXT NULL,
  `question_text` TEXT NOT NULL,
  `option_a` VARCHAR(500) NOT NULL,
  `option_b` VARCHAR(500) NOT NULL,
  `option_c` VARCHAR(500) NOT NULL,
  `option_d` VARCHAR(500) NOT NULL,
  `correct_option` CHAR(1) NOT NULL,
  `explanation` TEXT NOT NULL,
  `difficulty_level` VARCHAR(20) NOT NULL DEFAULT 'beginner',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX `ix_communication_questions_category` (`category`),
  INDEX `ix_communication_questions_difficulty` (`difficulty_level`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 13. placement_records
CREATE TABLE IF NOT EXISTS `placement_records` (
  `id` INT AUTO_INCREMENT PRIMARY KEY,
  `user_id` INT NULL,
  `record_type` VARCHAR(40) NOT NULL DEFAULT 'prediction',
  `technical_score` FLOAT NULL,
  `aptitude_score` FLOAT NULL,
  `communication_score` FLOAT NULL,
  `academic_percentage` FLOAT NULL,
  `experience_score` FLOAT NULL,
  `predicted_status` TINYINT NULL,
  `placement_probability` FLOAT NULL,
  `model_version` VARCHAR(60) NULL,
  `is_demo_model` TINYINT(1) NOT NULL DEFAULT 1,
  `actual_placement_status` TINYINT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX `ix_placement_records_user_id` (`user_id`),
  INDEX `ix_placement_records_record_type` (`record_type`),
  CONSTRAINT `fk_placement_records_user` FOREIGN KEY (`user_id`) REFERENCES `users`(`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 14. model_training_history
CREATE TABLE IF NOT EXISTS `model_training_history` (
  `id` INT AUTO_INCREMENT PRIMARY KEY,
  `model_version` VARCHAR(60) NOT NULL UNIQUE,
  `algorithm` VARCHAR(100) NOT NULL DEFAULT 'Logistic Regression',
  `data_source` VARCHAR(60) NOT NULL DEFAULT 'synthetic_demo',
  `is_synthetic_demo` TINYINT(1) NOT NULL DEFAULT 1,
  `sample_count` INT NOT NULL DEFAULT 0,
  `train_count` INT NOT NULL DEFAULT 0,
  `test_count` INT NOT NULL DEFAULT 0,
  `accuracy` FLOAT NOT NULL DEFAULT 0,
  `precision_score` FLOAT NOT NULL DEFAULT 0,
  `recall_score` FLOAT NOT NULL DEFAULT 0,
  `f1_score` FLOAT NOT NULL DEFAULT 0,
  `roc_auc` FLOAT NULL,
  `confusion_matrix_json` TEXT NULL,
  `feature_names_json` TEXT NULL,
  `model_artifact_path` VARCHAR(500) NULL,
  `notes` TEXT NULL,
  `trained_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 15. recommendations
CREATE TABLE IF NOT EXISTS `recommendations` (
  `id` INT AUTO_INCREMENT PRIMARY KEY,
  `user_id` INT NOT NULL,
  `category` VARCHAR(40) NOT NULL,
  `topic` VARCHAR(100) NOT NULL,
  `current_score` FLOAT NULL,
  `priority` VARCHAR(20) NOT NULL DEFAULT 'medium',
  `title` VARCHAR(180) NOT NULL,
  `suggestion_text` TEXT NOT NULL,
  `action_items_json` TEXT NULL,
  `generated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX `ix_recommendations_user_id` (`user_id`),
  INDEX `ix_recommendations_category` (`category`),
  CONSTRAINT `fk_recommendations_user` FOREIGN KEY (`user_id`) REFERENCES `users`(`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
