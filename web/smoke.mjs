import { chromium } from "playwright-core";
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM });
try {
  const page = await browser.newPage();
  page.setDefaultTimeout(8000);
  await page.goto("http://127.0.0.1:8090");
  await page.getByText("Research evaluation", { exact: true }).click();
  for (const id of [
    "apple",
    "E4",
    "speechless",
    "E5",
    "E1E2",
    "appleE2",
    "E1E8",
    "appleE8",
  ]) {
    await page.getByLabel("Study", { exact: true }).selectOption(id);
    await page.getByLabel("Trial", { exact: true }).waitFor();
  }
  await page.getByLabel("Study", { exact: true }).selectOption("E3");
  await page.getByText("MRR", { exact: true }).waitFor();
  await page.getByLabel("Trial", { exact: true }).selectOption({ index: 2 });
  await page.getByText("Inspect evidence, labels and execution").click();
  await page.locator(".study pre").first().waitFor();
  await page.getByText("Research evaluation", { exact: true }).click();
  await page.getByRole("button", { name: "Connect", exact: true }).click();
  const input = page.getByLabel("Message");
  for (const [text, response] of [
    ["flight to Bangalore", "travelling from"],
    ["Pune", "What date"],
    ["tomorrow", "Simulated Pune"],
    ["change destination to Goa", "Simulated Pune to Goa"],
  ]) {
    await input.fill(text);
    await input.press("Enter");
    await page.getByText(response, { exact: false }).last().waitFor();
  }
  await page.getByText("Execution trace").click();
  await page.getByText("execute", { exact: false }).first().waitFor();
  await page.getByRole("button", { name: "Disconnect" }).click();
  await page.getByRole("button", { name: "Connect", exact: true }).waitFor();
  console.log(
    "Connected, filled slots, corrected destination, inspected trace and disconnected",
  );
} finally {
  await browser.close();
}
