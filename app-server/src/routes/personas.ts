import { Router, Request, Response } from "express";
import { eq } from "drizzle-orm";
import { db } from "../db/index.js";
import { personas } from "../db/schema.js";

const router = Router();

// GET / — list all personas
router.get("/", async (_req: Request, res: Response) => {
  try {
    const result = await db.select().from(personas);
    return res.json(result);
  } catch (error) {
    console.error("Error listing personas:", error);
    return res.status(500).json({ error: "Internal server error" });
  }
});

// GET /:id — get persona by id
router.get(
  "/:id",
  async (req: Request<{ id: string }>, res: Response) => {
    try {
      const id = req.params.id as string;

      const result = await db
        .select()
        .from(personas)
        .where(eq(personas.id, id))
        .limit(1);

      if (result.length === 0) {
        return res.status(404).json({ error: "Persona not found" });
      }

      return res.json(result[0]);
    } catch (error) {
      console.error("Error fetching persona:", error);
      return res.status(500).json({ error: "Internal server error" });
    }
  }
);

export default router;
