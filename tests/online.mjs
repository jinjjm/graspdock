// Run against a static build or the published Pages site. No Python server or WebSocket allowed.
import { chromium } from "playwright-core";
import assert from "node:assert/strict";

const base = process.argv[2] || "http://127.0.0.1:8877/";
const browser = await chromium.launch({
  channel: process.env.CHROME_CHANNEL || "chrome",
  args: ["--enable-unsafe-swiftshader"],
});
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  page.setDefaultTimeout(30000);
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("websocket", (socket) => errors.push(socket.url()));
  page.on("console", (msg) => {
    if (msg.type() === "error") console.error(msg.text());
  });
  await page.route("**/*", (route) => {
    const url = route.request().url();
    if (url.startsWith(base)) return route.continue();
    errors.push(url);
    return route.abort();
  });
  await page.goto(base);
  for (const route of ["console", "gripper"]) {
    const jaw = route === "gripper";
    await page.click('a[href="./' + route + '/"]');
    await page.waitForFunction(
      () => document.querySelector("#conn")?.textContent.includes("已就绪"),
      null,
      { timeout: 120000 },
    );
    console.log(await page.title(), "ready");
    assert.equal(await page.locator("canvas").count(), 4);
    await page.click("#right");
    const x = parseFloat(await page.locator(".num").first().innerText());
    await page.click("#pad button:nth-child(2)");
    await page.waitForFunction(
      (x) => parseFloat(document.querySelector(".num").textContent) - x > 9,
      x,
    );
    if (jaw) {
      await page.click("#narrow");
      await page.waitForFunction(
        () => document.querySelector("#measured").textContent === "90.0 mm",
      );
    } else {
      await page.click("#mixers button:nth-of-type(2)");
      await page.waitForFunction(() => document.querySelector("#curlOut").textContent === "5%");
    }
    await page.click("#stop");
    await page.waitForFunction(() => document.querySelector("#s1").textContent === "已急停");
    await page.click("#enable");
    await page.waitForFunction(() => !document.querySelector("#controls").disabled);
    await page.click("#reset");
    await page.selectOption("#experiment", "debug");
    await page.click(jaw ? '[data-object="all"]' : "#pick");
    await page.waitForFunction(
      () => document.querySelector("#note").textContent.includes("提起"),
      null,
      { timeout: 60000 },
    );
    await page.waitForFunction(
      () => document.querySelector("#note").textContent.includes("落稳"),
      null,
      { timeout: 150000 },
    );
    const result = await page.locator("#note").innerText();
    assert.match(result, jaw ? /三件物体均已落稳/ : /红球已落稳/);
    console.log(result);
    await page.click("header .back");
    await page.waitForURL(base);
  }
  assert.deepEqual(errors, []);
} finally {
  await browser.close();
}
