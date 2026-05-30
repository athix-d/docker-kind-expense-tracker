const express = require("express");
const path = require("path");

const app = express();
const PORT = process.env.PORT || 3000;

app.use(express.static(path.join(__dirname, "public")));

app.get("/config.js", (req, res) => {
  const apiUrl = process.env.API_URL || "http://localhost:8000";
  res.setHeader("Content-Type", "application/javascript");
  res.send(`window.API_URL = "${apiUrl}";`);
});

app.get("*", (req, res) => {
  res.sendFile(path.join(__dirname, "public", "index.html"));
});

if (require.main === module) {
  app.listen(PORT, () => {
    console.log(`Expense Tracker running at http://localhost:${PORT}`);
  });
}

module.exports = app;
