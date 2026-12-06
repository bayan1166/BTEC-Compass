import { sql } from "drizzle-orm";
import { pgTable, uuid, text, integer, timestamp, check } from "drizzle-orm/pg-core";
import { createInsertSchema } from "drizzle-zod";
import { submissions } from "./submissions";

export const feedback = pgTable("compass_feedback", {
  submissionId: uuid("submission_id").primaryKey().references(() => submissions.id, { onDelete: "cascade" }),
  draftText: text("draft_text").notNull().default(""),
  returnedText: text("returned_text"),
  returnedAt: timestamp("returned_at", { withTimezone: true }),
  updatedAt: timestamp("updated_at", { withTimezone: true }).notNull().defaultNow(),
  version: integer("version").notNull().default(0),
  operationKey: uuid("operation_key"),
  operationKind: text("operation_kind"),
}, t => [
  check("compass_feedback_returned", sql`(${t.returnedAt} is null) = (${t.returnedText} is null)`),
  check("compass_feedback_version", sql`${t.version} >= 0`),
]);
export const insertFeedbackSchema = createInsertSchema(feedback);
export type Feedback = typeof feedback.$inferSelect;
export type InsertFeedback = typeof feedback.$inferInsert;
