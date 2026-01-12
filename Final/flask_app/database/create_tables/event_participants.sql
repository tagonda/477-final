CREATE TABLE IF NOT EXISTS `event_participants` (
`participant_id` INT          NOT NULL AUTO_INCREMENT    COMMENT 'Unique participant record identifier',
`event_id`       INT          NOT NULL                   COMMENT 'Event this participant is invited to',
`user_email`     VARCHAR(255) NOT NULL                   COMMENT 'Email of invited participant',
`joined_at`      TIMESTAMP    DEFAULT CURRENT_TIMESTAMP COMMENT 'When participant was added to event',
PRIMARY KEY (`participant_id`),
KEY `idx_event` (`event_id`),
KEY `idx_user` (`user_email`),
UNIQUE KEY `unique_participant` (`event_id`, `user_email`),
FOREIGN KEY (`event_id`) REFERENCES events(`event_id`) ON DELETE CASCADE,
FOREIGN KEY (`user_email`) REFERENCES users(`email`) ON DELETE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=1 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='Event participants and invitees';