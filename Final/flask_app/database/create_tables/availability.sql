CREATE TABLE IF NOT EXISTS `availability` (
`availability_id` INT          NOT NULL AUTO_INCREMENT    COMMENT 'Unique availability record identifier',
`event_id`        INT          NOT NULL                   COMMENT 'Event this availability is for',
`user_email`      VARCHAR(255) NOT NULL                   COMMENT 'User providing availability',
`date`            DATE         NOT NULL                   COMMENT 'Date of this availability slot',
`start_time`      TIME         NOT NULL                   COMMENT 'Start time of 30-minute slot',
`end_time`        TIME         NOT NULL                   COMMENT 'End time of 30-minute slot',
`status`          ENUM('available', 'maybe', 'unavailable') NOT NULL DEFAULT 'unavailable' COMMENT 'User availability status',
`updated_at`      TIMESTAMP    DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT 'Last update timestamp',
PRIMARY KEY (`availability_id`),
KEY `idx_event` (`event_id`),
KEY `idx_user` (`user_email`),
KEY `idx_date` (`date`),
UNIQUE KEY `unique_slot` (`event_id`, `user_email`, `date`, `start_time`),
FOREIGN KEY (`event_id`) REFERENCES events(`event_id`) ON DELETE CASCADE,
FOREIGN KEY (`user_email`) REFERENCES users(`email`) ON DELETE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=1 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='User availability for time slots';