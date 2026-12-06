import { pgTable, uuid, integer, timestamp, unique } from "drizzle-orm/pg-core";
import { createInsertSchema } from "drizzle-zod";
import { profiles } from "./profiles";
import { reviews } from "./reviews";

export const submissions = pgTable("compass_submissions", {
  id: uuid("id").primaryKey().defaultRandom(),
  reviewId: uuid("review_id").notNull().references(() => reviews.id, { onDelete: "cascade" }),
  teacherId: uuid("teacher_id").notNull().references(() => profiles.id, { onDelete: "cascade" }),
  linkGeneration: integer("link_generation").notNull(),
  sharedAt: timestamp("shared_at", { withTimezone: true }).notNull().defaultNow(),
}, t => [unique().on(t.reviewId, t.teacherId, t.linkGeneration)]);
export const insertSubmissionSchema = createInsertSchema(submissions);
export type Submission = typeof submissions.$inferSelect;
export type InsertSubmission = typeof submissions.$inferInsert;
