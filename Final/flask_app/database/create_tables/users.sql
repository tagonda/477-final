CREATE TABLE IF NOT EXISTS `users` (
`email`          VARCHAR(255) NOT NULL COMMENT 'User email address (primary key)',
`password`       VARCHAR(255) NOT NULL COMMENT 'Encrypted password',
`role`           VARCHAR(50)  DEFAULT 'user' COMMENT 'User role',
`created_at`     TIMESTAMP    DEFAULT CURRENT_TIMESTAMP COMMENT 'Account creation timestamp',
PRIMARY KEY (`email`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='User accounts';