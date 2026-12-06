import { chromium } from "@playwright/test";
const browser = await chromium.launch({ channel: "msedge", headless: true });
const page = await browser.newPage();
await page.goto("http://127.0.0.1:3000/catalogue");
await page.waitForTimeout(1000);
const btns = await page.locator("tbody button").all();
console.log("total buttons:", btns.length);
for (const b of btns.slice(0, 8)) {
  console.log("text:", await b.innerText(), "disabled:", await b.isDisabled());
}
await browser.close();
