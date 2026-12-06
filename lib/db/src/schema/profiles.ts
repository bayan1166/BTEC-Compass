import { sql } from "drizzle-orm";
import { pgTable, uuid, text, boolean, bigint, timestamp, unique, check } from "drizzle-orm/pg-core";
import { createInsertSchema } from "drizzle-zod";

export const profiles = pgTable("compass_profiles", {
  id: uuid("id").primaryKey().defaultRandom(),
  issuer: text("issuer").notNull(),
  subject: text("subject").notNull(),
  role: text("role").notNull().default("student"),
  disabled: boolean("disabled").notNull().default(false),
  validAfter: bigint("valid_after", { mode: "number" }).notNull().default(0),
  createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
}, t => [
  unique().on(t.issuer, t.subject),
  check("compass_profile_role", sql`${t.role} in ('student','teacher')`),
]);
export const insertProfileSchema = createInsertSchema(profiles);
export type Profile = typeof profiles.$inferSelect;
export type InsertProfile = typeof profiles.$inferInsert;
