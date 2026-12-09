import {readFile, writeFile} from "node:fs/promises";
import {chromium} from "playwright-core";

const [origin, foundryVersion, dnd5eVersion, output] = process.argv.slice(2);
const world = "qa-compat-14371-612";
const scripts = "/qa-reports/compatibility-cycle";
const translations = JSON.parse(await readFile(new URL("./translation-cases.json", import.meta.url), "utf8"));
const browser = await chromium.launch({
  channel: "msedge",
  args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"],
});
let phase = "inicio";
const page = await browser.newPage();
try {
  await page.goto(`${origin}/join`);
  if (/\/(license|auth)(\?|$)/.test(page.url())) {
    await writeFile(output, JSON.stringify({retry: "Foundry requiere intervención local para la licencia o el acceso."}));
    process.exitCode = 2;
  } else {
    phase = "entrada del GM";
    const user = page.locator('select[name="userid"], select[name="user"], select[name="userId"]').first();
    await user.locator('option[value]:not([value=""])').first().waitFor({state: "attached"});
    const accounts = await user.locator('option[value]:not([value=""])').count();
    if (accounts !== 1) throw new Error("Se esperaba un único GM en el mundo de QA");
    const userId = await user.locator('option[value]:not([value=""])').first().getAttribute("value");
    await user.selectOption(userId);
    await user.locator("xpath=ancestor::form").locator('button[type="submit"]').first().click();
    await page.waitForFunction(id => window.game?.ready && game.user?.isGM && game.world?.id === id, world,
      {timeout: 120000});

    phase = "activar los módulos de traducción y sus compendios";
    const changed = await page.evaluate(async cases => {
      const current = game.settings.get("core", "moduleConfiguration");
      const next = {...current};
      for (const {module, pack} of cases) {
        const source = pack.split(".")[0];
        if (game.modules.has(source)) next[source] = true;
        if (game.modules.has(module)) next[module] = Boolean(next[source] && game.modules.has(source));
      }
      if (foundry.utils.isEmpty(foundry.utils.diffObject(current, next))) return false;
      await game.settings.set("core", "moduleConfiguration", next);
      return true;
    }, translations);
    if (changed) {
      await page.reload();
      await page.waitForFunction(id => window.game?.ready && game.user?.isGM && game.world?.id === id, world,
        {timeout: 120000});
    }

    phase = "idioma y lienzo";
    if (await page.evaluate(() => game.i18n.lang !== "es")) {
      await page.evaluate(() => game.settings.set("core", "language", "es"));
      await page.reload();
      await page.waitForFunction(() => window.game?.ready && game.user?.isGM && game.i18n.lang === "es", null,
        {timeout: 120000});
    }
    await page.waitForFunction(() => window.canvas?.ready, null, {timeout: 60000});
    const hideMigration = page.locator('button[data-action="hide"][type="submit"]').first();
    if (await hideMigration.isVisible()) await hideMigration.click();

    phase = "escenarios funcionales";
    const installed = await page.evaluate(() => Object.fromEntries(Array.from(game.modules.values(), mod =>
      [mod.id, {version: mod.version, active: mod.active}])));
    const runtime = await page.evaluate(async ({scripts, foundryVersion, dnd5eVersion, translations}) =>
      (await import(`${scripts}/foundry-runtime.mjs`)).run({
        expected: {foundry: foundryVersion, dnd5e: dnd5eVersion}, showReport: false, translations,
      }), {scripts, foundryVersion, dnd5eVersion, translations});

    phase = "regiones de Patrol";
    await page.evaluate(async options => {
      const {run} = await import(`${options.scripts}/patrol-regions.mjs`);
      window.qaPatrolRun = run({...options, expectSpecificSheet: true, showReport: false});
    }, {scripts, foundryVersion, dnd5eVersion});
    const slider = page.locator('range-picker[name="system.weight"] input[type="range"]').first();
    if (await slider.waitFor({timeout: 20000}).then(() => true, () => false)) {
      const steps = 73 - Number(await slider.inputValue());
      for (let step = 0; step < Math.abs(steps); step++) {
        await slider.press(steps > 0 ? "ArrowRight" : "ArrowLeft");
      }
      await slider.locator("xpath=ancestor::form").locator('button[type="submit"]').first().click();
    }
    const patrol = await page.evaluate(() => window.qaPatrolRun);
    await writeFile(output, JSON.stringify({runtime, patrol, installed}));
  }
} catch (error) {
  const formFields = await page.locator("form select, form button").evaluateAll(fields =>
    fields.map(field => [field.tagName, field.name, field.type, field.dataset.action]));
  console.error(`QA · ruta ${new URL(page.url()).pathname} · controles ${JSON.stringify(formFields)}`);
  console.error(`QA · ${phase}: ${error.message}`);
  await writeFile(output, JSON.stringify({retry: `El navegador no completó la fase de ${phase}.`}));
  process.exitCode = 2;
} finally {
  await browser.close();
}
