import { Router, Request, Response } from "express";
import { eq } from "drizzle-orm";
import { db } from "../db/index.js";
import { learners } from "../db/schema.js";

const router = Router();

// GET /learner/:learnerId/next — get the next lesson objective from curriculum_plan
router.get(
  "/learner/:learnerId/next",
  async (req: Request<{ learnerId: string }>, res: Response) => {
    try {
      const learnerId = req.params.learnerId as string;

      const result = await db
        .select({
          curriculum_plan: learners.curriculum_plan,
        })
        .from(learners)
        .where(eq(learners.id, learnerId))
        .limit(1);

      if (result.length === 0) {
        return res.status(404).json({ error: "Learner not found" });
      }

      const plan = result[0].curriculum_plan as {
        lessons?: Array<{ objective: string; completed?: boolean }>;
        current_position?: number;
      } | null;

      if (!plan || !plan.lessons || plan.lessons.length === 0) {
        return res.json({
          next_lesson: null,
          message: "No curriculum plan set",
        });
      }

      const currentPosition = plan.current_position ?? 0;

      // Find the next uncompleted lesson starting from current_position
      const nextLesson = plan.lessons
        .slice(currentPosition)
        .find((lesson) => !lesson.completed);

      if (!nextLesson) {
        return res.json({
          next_lesson: null,
          message: "All lessons completed",
        });
      }

      return res.json({ next_lesson: nextLesson });
    } catch (error) {
      console.error("Error fetching next lesson:", error);
      return res.status(500).json({ error: "Internal server error" });
    }
  }
);

// POST /learner/:learnerId/generate — generate an initial curriculum based on level
router.post(
  "/learner/:learnerId/generate",
  async (req: Request<{ learnerId: string }>, res: Response) => {
    try {
      const learnerId = req.params.learnerId as string;
      const { level, goals } = req.body;

      // Fluent Forever ordering: pronunciation → vocabulary → grammar → listening → cultural
      const curriculumByLevel: Record<string, Array<{ objective: string; type: string }>> = {
        A1: [
          { objective: "Italian sound system: vowels (a, e, i, o, u) and basic consonants", type: "pronunciation" },
          { objective: "Greetings and basic introductions (Ciao, Come ti chiami?, Mi chiamo...)", type: "vocabulary" },
          { objective: "Numbers 1-20 and basic polite expressions (per favore, grazie, scusi)", type: "vocabulary" },
          { objective: "Double consonants and the 'gli/gn' sounds", type: "pronunciation" },
          { objective: "Present tense of essere and avere", type: "grammar" },
          { objective: "Food and drink vocabulary (ordering at a bar/restaurant)", type: "vocabulary" },
          { objective: "Articles (il, la, lo, i, le, gli) and gender of nouns", type: "grammar" },
          { objective: "Days of the week, months, telling time", type: "vocabulary" },
          { objective: "Present tense regular verbs (-are, -ere, -ire)", type: "grammar" },
          { objective: "Directions and basic travel phrases (Dov'è...? A destra, a sinistra)", type: "vocabulary" },
          { objective: "Listening comprehension: simple dialogues at a cafe", type: "listening" },
          { objective: "Cultural context: formal vs informal (tu vs Lei)", type: "cultural" },
        ],
        A2: [
          { objective: "Open vs closed vowels (è vs é, ò vs ó) and stress patterns", type: "pronunciation" },
          { objective: "Family, relationships, and describing people", type: "vocabulary" },
          { objective: "Passato prossimo with avere (Ho mangiato, Ho visto)", type: "grammar" },
          { objective: "Passato prossimo with essere (Sono andato, Sono uscito)", type: "grammar" },
          { objective: "Shopping and clothing vocabulary", type: "vocabulary" },
          { objective: "Reflexive verbs (svegliarsi, vestirsi, divertirsi)", type: "grammar" },
          { objective: "Weather, seasons, and describing your day", type: "vocabulary" },
          { objective: "Imperfetto tense (Quando ero piccolo...)", type: "grammar" },
          { objective: "Listening comprehension: short Italian stories", type: "listening" },
          { objective: "Prepositions of place (di, a, da, in, con, su, per, tra, fra)", type: "grammar" },
          { objective: "Making plans and future tense basics", type: "grammar" },
          { objective: "Cultural context: regional Italian customs and dialects", type: "cultural" },
        ],
        B1: [
          { objective: "Connected speech and natural rhythm in Italian sentences", type: "pronunciation" },
          { objective: "Work, career, and professional vocabulary", type: "vocabulary" },
          { objective: "Conditional tense (Vorrei..., Potrei..., Sarebbe...)", type: "grammar" },
          { objective: "Subjunctive mood introduction (Penso che sia...)", type: "grammar" },
          { objective: "Health, body, and medical vocabulary", type: "vocabulary" },
          { objective: "Comparatives and superlatives (più...di, meno...di, il più...)", type: "grammar" },
          { objective: "Relative pronouns (che, cui, il quale)", type: "grammar" },
          { objective: "Listening comprehension: Italian news clips", type: "listening" },
          { objective: "Expressing opinions and debating (Secondo me..., Non sono d'accordo...)", type: "vocabulary" },
          { objective: "Passato remoto (basic recognition for literature/stories)", type: "grammar" },
          { objective: "Cultural context: Italian cinema and literature references", type: "cultural" },
          { objective: "Roleplay: job interview, doctor visit, negotiating at a market", type: "cultural" },
        ],
      };

      // Default to A1 if level not recognized
      const lessons = (curriculumByLevel[level || "A1"] || curriculumByLevel["A1"])
        .map((lesson, idx) => ({
          ...lesson,
          completed: false,
          position: idx,
        }));

      const curriculumPlan = {
        level: level || "A1",
        goals: goals || [],
        lessons,
        current_position: 0,
        generated_at: new Date().toISOString(),
      };

      const result = await db
        .update(learners)
        .set({
          curriculum_plan: curriculumPlan,
          updated_at: new Date(),
        })
        .where(eq(learners.id, learnerId))
        .returning();

      if (result.length === 0) {
        return res.status(404).json({ error: "Learner not found" });
      }

      return res.status(201).json({
        curriculum_plan: curriculumPlan,
        total_lessons: lessons.length,
      });
    } catch (error) {
      console.error("Error generating curriculum:", error);
      return res.status(500).json({ error: "Internal server error" });
    }
  }
);

// POST /learner/:learnerId/complete — mark the current lesson as completed and advance
router.post(
  "/learner/:learnerId/complete",
  async (req: Request<{ learnerId: string }>, res: Response) => {
    try {
      const learnerId = req.params.learnerId as string;

      const result = await db
        .select({ curriculum_plan: learners.curriculum_plan })
        .from(learners)
        .where(eq(learners.id, learnerId))
        .limit(1);

      if (result.length === 0) {
        return res.status(404).json({ error: "Learner not found" });
      }

      const plan = result[0].curriculum_plan as {
        lessons?: Array<{ objective: string; completed?: boolean; position?: number }>;
        current_position?: number;
        level?: string;
        goals?: string[];
      } | null;

      if (!plan || !plan.lessons || plan.lessons.length === 0) {
        return res.json({ message: "No curriculum plan set" });
      }

      const currentPosition = plan.current_position ?? 0;

      // Mark current lesson as completed
      if (currentPosition < plan.lessons.length) {
        plan.lessons[currentPosition].completed = true;
      }

      // Advance to next lesson
      plan.current_position = currentPosition + 1;

      await db
        .update(learners)
        .set({
          curriculum_plan: plan,
          updated_at: new Date(),
        })
        .where(eq(learners.id, learnerId));

      const nextLesson = plan.lessons[plan.current_position] || null;
      return res.json({
        completed_position: currentPosition,
        next_position: plan.current_position,
        next_lesson: nextLesson,
        total_lessons: plan.lessons.length,
        completed_count: plan.lessons.filter(l => l.completed).length,
      });
    } catch (error) {
      console.error("Error completing curriculum lesson:", error);
      return res.status(500).json({ error: "Internal server error" });
    }
  }
);

// PUT /learner/:learnerId — update curriculum plan and position
router.put(
  "/learner/:learnerId",
  async (req: Request<{ learnerId: string }>, res: Response) => {
    try {
      const learnerId = req.params.learnerId as string;
      const { curriculum_plan } = req.body;

      if (!curriculum_plan) {
        return res.status(400).json({ error: "curriculum_plan is required" });
      }

      const result = await db
        .update(learners)
        .set({
          curriculum_plan,
          updated_at: new Date(),
        })
        .where(eq(learners.id, learnerId))
        .returning();

      if (result.length === 0) {
        return res.status(404).json({ error: "Learner not found" });
      }

      return res.json(result[0]);
    } catch (error) {
      console.error("Error updating curriculum:", error);
      return res.status(500).json({ error: "Internal server error" });
    }
  }
);

export default router;
