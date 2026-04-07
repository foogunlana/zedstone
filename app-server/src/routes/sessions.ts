import { Router, Request, Response } from "express";
import { eq, desc } from "drizzle-orm";
import { db } from "../db/index.js";
import { sessions } from "../db/schema.js";

const router = Router();

// POST / — create new session (requires learner_id)
router.post("/", async (req: Request, res: Response) => {
  try {
    const {
      learner_id,
      lesson_objective,
      lesson_states_visited,
      scores,
      notes,
      transcript,
    } = req.body;

    if (!learner_id) {
      return res.status(400).json({ error: "learner_id is required" });
    }

    const result = await db
      .insert(sessions)
      .values({
        learner_id,
        lesson_objective,
        lesson_states_visited,
        scores,
        notes,
        transcript,
      })
      .returning();

    return res.status(201).json(result[0]);
  } catch (error) {
    console.error("Error creating session:", error);
    return res.status(500).json({ error: "Internal server error" });
  }
});

// PUT /:id — update session
router.put(
  "/:id",
  async (req: Request<{ id: string }>, res: Response) => {
    try {
      const id = req.params.id as string;

      const result = await db
        .update(sessions)
        .set(req.body)
        .where(eq(sessions.id, id))
        .returning();

      if (result.length === 0) {
        return res.status(404).json({ error: "Session not found" });
      }

      return res.json(result[0]);
    } catch (error) {
      console.error("Error updating session:", error);
      return res.status(500).json({ error: "Internal server error" });
    }
  }
);

// GET /learner/:learnerId — list sessions for a learner
router.get(
  "/learner/:learnerId",
  async (req: Request<{ learnerId: string }>, res: Response) => {
    try {
      const learnerId = req.params.learnerId as string;

      const result = await db
        .select()
        .from(sessions)
        .where(eq(sessions.learner_id, learnerId))
        .orderBy(desc(sessions.started_at));

      return res.json(result);
    } catch (error) {
      console.error("Error listing sessions:", error);
      return res.status(500).json({ error: "Internal server error" });
    }
  }
);

// GET /:id — get session by id
router.get(
  "/:id",
  async (req: Request<{ id: string }>, res: Response) => {
    try {
      const id = req.params.id as string;

      const result = await db
        .select()
        .from(sessions)
        .where(eq(sessions.id, id))
        .limit(1);

      if (result.length === 0) {
        return res.status(404).json({ error: "Session not found" });
      }

      return res.json(result[0]);
    } catch (error) {
      console.error("Error fetching session:", error);
      return res.status(500).json({ error: "Internal server error" });
    }
  }
);

export default router;
