import express from "express";
import cors from "cors";
import "dotenv/config";

import learnersRouter from "./routes/learners.js";
import sessionsRouter from "./routes/sessions.js";
import vocabularyRouter from "./routes/vocabulary.js";
import errorsRouter from "./routes/errors.js";
import curriculumRouter from "./routes/curriculum.js";
import personasRouter from "./routes/personas.js";

const app = express();
const PORT = process.env.PORT || 3000;

app.use(cors());
app.use(express.json());

app.get("/api/health", (_req, res) => {
  res.json({ status: "ok", timestamp: new Date().toISOString() });
});

app.use("/api/learners", learnersRouter);
app.use("/api/sessions", sessionsRouter);
app.use("/api/vocabulary", vocabularyRouter);
app.use("/api/errors", errorsRouter);
app.use("/api/curriculum", curriculumRouter);
app.use("/api/personas", personasRouter);

app.listen(PORT, () => {
  console.log(`Zedstone App Server running on port ${PORT}`);
});

export default app;
