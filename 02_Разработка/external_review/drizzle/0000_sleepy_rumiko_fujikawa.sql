CREATE TABLE `reviews` (
	`id` text PRIMARY KEY NOT NULL,
	`token_hash` text NOT NULL,
	`pin_hash` text NOT NULL,
	`salt` text NOT NULL,
	`snapshot` text NOT NULL,
	`expires` integer NOT NULL,
	`revoked` integer DEFAULT 0 NOT NULL,
	`attempts` integer DEFAULT 0 NOT NULL,
	`response` text,
	`created` integer NOT NULL
);
