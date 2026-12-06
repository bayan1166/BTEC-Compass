import { sql } from "drizzle-orm";
import { pgTable, uuid, text, jsonb, timestamp, unique, check } from "drizzle-orm/pg-core";
import { createInsertSchema } from "drizzle-zod";
import { profiles } from "./profiles";

export const reviews = pgTable("compass_reviews", {
  id: uuid("id").primaryKey().defaultRandom(),
  studentId: uuid("student_id").notNull().references(() => profiles.id, { onDelete: "cascade" }),
  saveKey: uuid("save_key").notNull(),
  title: text("title").notNull(),
  mode: text("mode").notNull(),
  guidanceLanguage: text("guidance_language").notNull(),
  payload: jsonb("payload").notNull(),
  createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
}, t => [
  unique().on(t.studentId, t.saveKey),
  check("compass_review_mode", sql`${t.mode} in ('mock','real')`),
  check("compass_review_language", sql`${t.guidanceLanguage} in ('en','ar')`),
  check("compass_review_title", sql`length(${t.title}) between 1 and 200`),
  check("compass_review_payload_array", sql`jsonb_typeof(${t.payload}) = 'array'`),
]);
export const insertReviewSchema = createInsertSchema(reviews);
export type Review = typeof reviews.$inferSelect;
export type InsertReview = typeof reviews.$inferInsert;
