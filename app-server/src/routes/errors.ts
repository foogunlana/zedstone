import { Router, Request, Response } from "express";
import { eq, and } from "drizzle-orm";
import { db } from "../db/index.js";
import { error_patterns } from "../db/schema.js";

const router = Router();

// POST /learner/:learnerId — log new error pattern
router.post(
  "/learner/:learnerId",
  async (req: Request<{ learnerId: string }>, res: Response) => {
    try {
      const learnerId = req.params.learnerId as string;
      const { error_type, description, correction_strategy } = req.body;

      if (!error_type) {
        return res.status(400).json({ error: "error_type is required" });
      }

      const result = await db
        .insert(error_patterns)
        .values({
          learner_id: learnerId,
          error_type,
          description,
          correction_strategy,
        })
        .returning();

      return res.status(201).json(result[0]);
    } catch (error) {
      console.error("Error logging error pattern:", error);
      return res.status(500).json({ error: "Internal server error" });
    }
  }
);

// PUT /:id — update error pattern
router.put(
  "/:id",
  async (req: Request<{ id: string }>, res: Response) => {
    try {
      const id = req.params.id as string;
      const { occurrences, resolved, correction_strategy, description } =
        req.body;

      const updateData: Record<string, unknown> = {};

      if (occurrences !== undefined) updateData.occurrences = occurrences;
      if (resolved !== undefined) updateData.resolved = resolved;
      if (correction_strategy !== undefined)
        updateData.correction_strategy = correction_strategy;
      if (description !== undefined) updateData.description = description;

      // Always update last_seen_at when modifying
      updateData.last_seen_at = new Date();

      const result = await db
        .update(error_patterns)
        .set(updateData)
        .where(eq(error_patterns.id, id))
        .returning();

      if (result.length === 0) {
        return res.status(404).json({ error: "Error pattern not found" });
      }

      return res.json(result[0]);
    } catch (error) {
      console.error("Error updating error pattern:", error);
      return res.status(500).json({ error: "Internal server error" });
    }
  }
);

// GET /learner/:learnerId — get active (not resolved) error patterns
router.get(
  "/learner/:learnerId",
  async (req: Request<{ learnerId: string }>, res: Response) => {
    try {
      const learnerId = req.params.learnerId as string;

      const result = await db
        .select()
        .from(error_patterns)
        .where(
          and(
            eq(error_patterns.learner_id, learnerId),
            eq(error_patterns.resolved, false)
          )
        );

      return res.json(result);
    } catch (error) {
      console.error("Error fetching error patterns:", error);
      return res.status(500).json({ error: "Internal server error" });
    }
  }
);

export default router;
