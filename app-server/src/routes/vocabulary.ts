import { Router, Request, Response } from "express";
import { eq, and, lte } from "drizzle-orm";
import { db } from "../db/index.js";
import { vocabulary_cards } from "../db/schema.js";

const router = Router();

// GET /learner/:learnerId/due — get cards where next_review_at <= now
router.get(
  "/learner/:learnerId/due",
  async (req: Request<{ learnerId: string }>, res: Response) => {
    try {
      const learnerId = req.params.learnerId as string;

      const result = await db
        .select()
        .from(vocabulary_cards)
        .where(
          and(
            eq(vocabulary_cards.learner_id, learnerId),
            lte(vocabulary_cards.next_review_at, new Date())
          )
        );

      return res.json(result);
    } catch (error) {
      console.error("Error fetching due cards:", error);
      return res.status(500).json({ error: "Internal server error" });
    }
  }
);

// POST /learner/:learnerId — create new vocabulary card
router.post(
  "/learner/:learnerId",
  async (req: Request<{ learnerId: string }>, res: Response) => {
    try {
      const learnerId = req.params.learnerId as string;
      const { italian_word, english_translation, context, mastery_level } =
        req.body;

      if (!italian_word || !english_translation) {
        return res
          .status(400)
          .json({ error: "italian_word and english_translation are required" });
      }

      const result = await db
        .insert(vocabulary_cards)
        .values({
          learner_id: learnerId,
          italian_word,
          english_translation,
          context,
          mastery_level: mastery_level || "recognition",
        })
        .returning();

      return res.status(201).json(result[0]);
    } catch (error) {
      console.error("Error creating vocabulary card:", error);
      return res.status(500).json({ error: "Internal server error" });
    }
  }
);

// PUT /:id/review — record a review
router.put(
  "/:id/review",
  async (req: Request<{ id: string }>, res: Response) => {
    try {
      const id = req.params.id as string;
      const { correct } = req.body;

      if (typeof correct !== "boolean") {
        return res
          .status(400)
          .json({ error: "correct (boolean) is required in body" });
      }

      // Fetch the current card
      const existing = await db
        .select()
        .from(vocabulary_cards)
        .where(eq(vocabulary_cards.id, id))
        .limit(1);

      if (existing.length === 0) {
        return res.status(404).json({ error: "Vocabulary card not found" });
      }

      const card = existing[0];
      const now = new Date();

      let newIntervalDays: number;
      let newEaseFactor = card.ease_factor;

      if (correct) {
        // Increase interval: interval * ease_factor
        newIntervalDays = Math.round(card.interval_days * card.ease_factor);
        if (newIntervalDays < 1) newIntervalDays = 1;
      } else {
        // Reset interval to 1
        newIntervalDays = 1;
        // Slightly decrease ease factor on incorrect, minimum 1.3
        newEaseFactor = Math.max(1.3, card.ease_factor - 0.2);
      }

      const nextReviewAt = new Date(
        now.getTime() + newIntervalDays * 24 * 60 * 60 * 1000
      );

      const result = await db
        .update(vocabulary_cards)
        .set({
          interval_days: newIntervalDays,
          ease_factor: newEaseFactor,
          next_review_at: nextReviewAt,
          times_reviewed: card.times_reviewed + 1,
          times_correct: correct ? card.times_correct + 1 : card.times_correct,
          last_reviewed_at: now,
        })
        .where(eq(vocabulary_cards.id, id))
        .returning();

      return res.json(result[0]);
    } catch (error) {
      console.error("Error recording review:", error);
      return res.status(500).json({ error: "Internal server error" });
    }
  }
);

// GET /learner/:learnerId — list all vocabulary for a learner
router.get(
  "/learner/:learnerId",
  async (req: Request<{ learnerId: string }>, res: Response) => {
    try {
      const learnerId = req.params.learnerId as string;

      const result = await db
        .select()
        .from(vocabulary_cards)
        .where(eq(vocabulary_cards.learner_id, learnerId));

      return res.json(result);
    } catch (error) {
      console.error("Error listing vocabulary:", error);
      return res.status(500).json({ error: "Internal server error" });
    }
  }
);

export default router;
