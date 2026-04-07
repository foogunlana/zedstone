import {
  pgTable,
  uuid,
  text,
  varchar,
  jsonb,
  timestamp,
  integer,
  real,
  boolean,
} from "drizzle-orm/pg-core";

export const learners = pgTable("learners", {
  id: uuid("id").primaryKey().defaultRandom(),
  phone_number: varchar("phone_number", { length: 32 }).unique().notNull(),
  name: varchar("name", { length: 255 }),
  persona_id: text("persona_id"),
  proficiency_standard: varchar("proficiency_standard", { length: 32 }),
  estimated_level: varchar("estimated_level", { length: 32 }),
  personal_context: jsonb("personal_context"),
  curriculum_plan: jsonb("curriculum_plan"),
  proficiency_profile: jsonb("proficiency_profile"),
  created_at: timestamp("created_at").defaultNow().notNull(),
  updated_at: timestamp("updated_at").defaultNow().notNull(),
});

export const sessions = pgTable("sessions", {
  id: uuid("id").primaryKey().defaultRandom(),
  learner_id: uuid("learner_id")
    .references(() => learners.id)
    .notNull(),
  started_at: timestamp("started_at").defaultNow().notNull(),
  ended_at: timestamp("ended_at"),
  lesson_objective: text("lesson_objective"),
  lesson_states_visited: jsonb("lesson_states_visited"),
  scores: jsonb("scores"),
  notes: text("notes"),
  transcript: jsonb("transcript"),
});

export const vocabulary_cards = pgTable("vocabulary_cards", {
  id: uuid("id").primaryKey().defaultRandom(),
  learner_id: uuid("learner_id")
    .references(() => learners.id)
    .notNull(),
  italian_word: varchar("italian_word", { length: 255 }).notNull(),
  english_translation: varchar("english_translation", { length: 255 }).notNull(),
  context: text("context"),
  interval_days: integer("interval_days").default(1).notNull(),
  ease_factor: real("ease_factor").default(2.5).notNull(),
  next_review_at: timestamp("next_review_at").defaultNow().notNull(),
  times_reviewed: integer("times_reviewed").default(0).notNull(),
  times_correct: integer("times_correct").default(0).notNull(),
  last_reviewed_at: timestamp("last_reviewed_at"),
  mastery_level: text("mastery_level").default("recognition").notNull(),
  created_at: timestamp("created_at").defaultNow().notNull(),
});

export const error_patterns = pgTable("error_patterns", {
  id: uuid("id").primaryKey().defaultRandom(),
  learner_id: uuid("learner_id")
    .references(() => learners.id)
    .notNull(),
  error_type: varchar("error_type", { length: 255 }).notNull(),
  description: text("description"),
  occurrences: integer("occurrences").default(1).notNull(),
  first_seen_at: timestamp("first_seen_at").defaultNow().notNull(),
  last_seen_at: timestamp("last_seen_at").defaultNow().notNull(),
  resolved: boolean("resolved").default(false).notNull(),
  correction_strategy: text("correction_strategy"),
});

export const personas = pgTable("personas", {
  id: text("id").primaryKey(),
  name: varchar("name", { length: 255 }).notNull(),
  personality: text("personality").notNull(),
  teaching_style: text("teaching_style").notNull(),
  best_for: text("best_for").notNull(),
  voice_id: varchar("voice_id", { length: 255 }).notNull(),
  system_prompt: text("system_prompt").notNull(),
  correction_recast_ratio: real("correction_recast_ratio").notNull(),
  english_scaffolding_level: real("english_scaffolding_level").notNull(),
});
