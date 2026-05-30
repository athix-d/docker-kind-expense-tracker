const request = require("supertest");
const app = require("./server");

describe("Frontend Server", () => {
  test("GET / returns 200 with HTML", async () => {
    const res = await request(app).get("/");
    expect(res.status).toBe(200);
    expect(res.headers["content-type"]).toMatch(/html/);
  });

  test("GET /config.js returns JS with API_URL", async () => {
    const res = await request(app).get("/config.js");
    expect(res.status).toBe(200);
    expect(res.text).toMatch(/window\.API_URL/);
  });

  test("GET /nonexistent falls back to index.html", async () => {
    const res = await request(app).get("/some/unknown/route");
    expect(res.status).toBe(200);
  });
});
