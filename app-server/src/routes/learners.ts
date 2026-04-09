import { Router, Request, Response } from "express";
import { eq } from "drizzle-orm";
import { db } from "../db/index.js";
import { learners } from "../db/schema.js";

const router = Router();

// GET /:phoneNumber — find learner by phone number
router.get(
  "/:phoneNumber",
  async (req: Request<{ phoneNumber: string }>, res: Response) => {
    try {
      const phoneNumber = req.params.phoneNumber as string;

      const result = await db
        .select()
        .from(learners)
        .where(eq(learners.phone_number, phoneNumber))
        .limit(1);

      if (result.length === 0) {
        return res.status(404).json({ error: "Learner not found" });
      }

      return res.json(result[0]);
    } catch (error) {
      console.error("Error finding learner:", error);
      return res.status(500).json({ error: "Internal server error" });
    }
  }
);

// POST / — create new learner
router.post("/", async (req: Request, res: Response) => {
  try {
    const {
      phone_number,
      name,
      persona_id,
      proficiency_standard,
      estimated_level,
      personal_context,
      curriculum_plan,
      proficiency_profile,
    } = req.body;

    if (!phone_number) {
      return res.status(400).json({ error: "phone_number is required" });
    }

    // Check for existing learner with this phone number
    const existing = await db
      .select()
      .from(learners)
      .where(eq(learners.phone_number, phone_number))
      .limit(1);

    if (existing.length > 0) {
      return res.status(409).json({
        error: "Learner with this phone number already exists",
        learner: existing[0],
      });
    }

    const result = await db
      .insert(learners)
      .values({
        phone_number,
        name,
        persona_id,
        proficiency_standard,
        estimated_level,
        personal_context,
        curriculum_plan,
        proficiency_profile,
      })
      .returning();

    return res.status(201).json(result[0]);
  } catch (error) {
    console.error("Error creating learner:", error);
    return res.status(500).json({ error: "Internal server error" });
  }
});

// PUT /:id — update learner (partial update via spread)
router.put(
  "/:id",
  async (req: Request<{ id: string }>, res: Response) => {
    try {
      const id = req.params.id as string;

      const result = await db
        .update(learners)
        .set({
          ...req.body,
          updated_at: new Date(),
        })
        .where(eq(learners.id, id))
        .returning();

      if (result.length === 0) {
        return res.status(404).json({ error: "Learner not found" });
      }

      return res.json(result[0]);
    } catch (error) {
      console.error("Error updating learner:", error);
      return res.status(500).json({ error: "Internal server error" });
    }
  }
);

// GET /:id/proficiency — return proficiency_profile
router.get(
  "/:id/proficiency",
  async (req: Request<{ id: string }>, res: Response) => {
    try {
      const id = req.params.id as string;

      const result = await db
        .select({ proficiency_profile: learners.proficiency_profile })
        .from(learners)
        .where(eq(learners.id, id))
        .limit(1);

      if (result.length === 0) {
        return res.status(404).json({ error: "Learner not found" });
      }

      return res.json(result[0]);
    } catch (error) {
      console.error("Error fetching proficiency:", error);
      return res.status(500).json({ error: "Internal server error" });
    }
  }
);

// DELETE /:id — delete a learner (for testing/cleanup)
router.delete(
  "/:id",
  async (req: Request<{ id: string }>, res: Response) => {
    try {
      const id = req.params.id as string;

      const result = await db
        .delete(learners)
        .where(eq(learners.id, id))
        .returning();

      if (result.length === 0) {
        return res.status(404).json({ error: "Learner not found" });
      }

      return res.json({ deleted: true, id });
    } catch (error) {
      console.error("Error deleting learner:", error);
      return res.status(500).json({ error: "Internal server error" });
    }
  }
);

export default router;
