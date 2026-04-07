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
