import { sqliteTable, text, integer } from 'drizzle-orm/sqlite-core';
export const reviews=sqliteTable('reviews',{
 id:text('id').primaryKey(),tokenHash:text('token_hash').notNull(),pinHash:text('pin_hash').notNull(),salt:text('salt').notNull(),snapshot:text('snapshot').notNull(),expires:integer('expires').notNull(),revoked:integer('revoked').notNull().default(0),attempts:integer('attempts').notNull().default(0),response:text('response'),created:integer('created').notNull()
});
