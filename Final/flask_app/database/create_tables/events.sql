CREATE TABLE IF NOT EXISTS `events` (
`event_id`       INT          NOT NULL AUTO_INCREMENT    COMMENT 'Unique event identifier',
`event_name`     VARCHAR(255) NOT NULL                   COMMENT 'Name of the event',
`creator_email`  VARCHAR(255) NOT NULL                   COMMENT 'Email of event creator',
`start_date`     DATE         NOT NULL                   COMMENT 'First date of availability collection',
`end_date`       DATE         NOT NULL                   COMMENT 'Last date of availability collection',
`start_time`     TIME         NOT NULL                   COMMENT 'Daily start time for availability',
`end_time`       TIME         NOT NULL                   COMMENT 'Daily end time for availability',
`created_at`     TIMESTAMP    DEFAULT CURRENT_TIMESTAMP COMMENT 'Event creation timestamp',
PRIMARY KEY (`event_id`),
KEY `idx_creator` (`creator_email`),
FOREIGN KEY (`creator_email`) REFERENCES users(`email`) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=1 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='Scheduling events';