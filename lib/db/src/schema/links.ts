import { sql } from "drizzle-orm";
import { pgTable, uuid, boolean, integer, timestamp, primaryKey, check } from "drizzle-orm/pg-core";
import { createInsertSchema } from "drizzle-zod";
import { profiles } from "./profiles";

export const links = pgTable("compass_links", {
  studentId: uuid("student_id").notNull().references(() => profiles.id, { onDelete: "cascade" }),
  teacherId: uuid("teacher_id").notNull().references(() => profiles.id, { onDelete: "cascade" }),
  active: boolean("active").notNull().default(true),
  generation: integer("generation").notNull().default(1),
  updatedAt: timestamp("updated_at", { withTimezone: true }).notNull().defaultNow(),
}, t => [
  primaryKey({ columns: [t.studentId, t.teacherId] }),
  check("compass_distinct_link", sql`${t.studentId} <> ${t.teacherId}`),
  check("compass_link_generation", sql`${t.generation} > 0`),
]);
export const insertLinkSchema = createInsertSchema(links);
export type Link = typeof links.$inferSelect;
export type InsertLink = typeof links.$inferInsert;
