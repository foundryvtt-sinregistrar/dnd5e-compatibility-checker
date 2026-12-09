const WORLD = "qa-compat-14371-612";
const EXPECTED = {foundry: "14.371", dnd5e: "6.1.2", babele: "2.9.1"};
const MODULES = [
  "babele", "lib-wrapper", "dnd-players-handbook", "dnd5e-2024-cleric-domains",
  "dnd5e-2024-wizard-schools", "dnd5e-spell-advancement", "dnd5e-death-token-effects",
  "dnd5e-durability-crafting", "patrol", "patrol-intelligence", "translate-dnd5e-sdr2-es",
];

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

async function until(test, message) {
  for (let attempt = 0; attempt < 40; attempt++) {
    if (test()) return;
    await new Promise(resolve => setTimeout(resolve, 150));
  }
  throw new Error(message);
}

function source(doc) {
  assert(doc, "Falta el documento fuente");
  const data = doc.toObject();
  data._stats = {...data._stats, compendiumSource: doc.uuid};
  return data;
}

/** Execute this module from a Foundry Script macro in the dedicated QA world. */
export async function run({expected = EXPECTED, showReport = true, translations = []} = {}) {
  assert(game.user?.isGM && game.world.id === WORLD, `Ejecutar como GM en ${WORLD}`);

  const results = [];
  const moduleIds = new Set([...MODULES, ...translations.flatMap(({module, pack}) => [module, pack.split(".")[0]])]);
  const report = {
    date: new Date().toISOString(), world: game.world.id, foundry: `${game.release.generation}.${game.release.build}`,
    dnd5e: game.system.version, language: game.i18n.lang,
    modules: Object.fromEntries(Array.from(moduleIds, id => {
      const module = game.modules.get(id);
      return [id, {version: module?.version ?? null, active: Boolean(module?.active)}];
    })), results,
  };
  const fixtures = {actors: [], items: [], imports: [], messages: [], scene: null};
  const runId = foundry.utils.randomID();

  async function check(id, requirements, task) {
    const missing = requirements.filter(module => !report.modules[module]?.active);
    if (missing.length) {
      results.push({id, status: "blocked", detail: `Dependencias inactivas: ${missing.join(", ")}`});
      return;
    }
    try {
      results.push({id, status: "pass", detail: await task()});
    } catch (error) {
      results.push({id, status: "fail", detail: error.message});
    }
  }

  async function actor(items = []) {
    const fixture = await Actor.implementation.create({name: `QA ${runId}`, type: "character", items,
      system: {attributes: {hp: {max: 12, value: 12}}}});
    fixtures.actors.push(fixture.id);
    return fixture;
  }

  async function token(baseActor, actorLink) {
    if (!fixtures.scene) {
      fixtures.scene = await Scene.implementation.create({name: `QA ${runId}`, width: 1200, height: 900, padding: 0});
      await fixtures.scene.view();
      await until(() => canvas.ready && canvas.scene?.id === fixtures.scene.id, "La escena de prueba no quedó lista");
    }
    const scene = fixtures.scene;
    const document = await baseActor.getTokenDocument({actorLink, hidden: true,
      x: scene.dimensions.sceneX, y: scene.dimensions.sceneY});
    const [placed] = await scene.createEmbeddedDocuments("Token", [document.toObject()]);
    return placed;
  }

  const compatible = report.foundry === expected.foundry && report.dnd5e === expected.dnd5e;
  results.push({id: "environment", status: compatible ? "pass" : "blocked",
    detail: `Foundry ${report.foundry} / D&D5e ${report.dnd5e}`});

  if (compatible) {
    try {
      await check("cleric-pack-and-hook", ["dnd5e-2024-cleric-domains", "dnd-players-handbook"], async () => {
        assert(game.user.targets.size === 0, "Hay objetivos preseleccionados en la sesión");
        const pack = game.packs.get("dnd5e-2024-cleric-domains.classes24");
        const documents = await pack.getDocuments();
        assert(documents.length === 19, `Se esperaban 19 documentos, hay ${documents.length}`);
        const item = documents.find(doc => doc.system.identifier === "wrath-of-the-storm");
        const imported = await actor([source(item)]);
        assert(imported.items.get(item.id), "El rasgo no se importó a la ficha");
        const activity = item.system.activities.contents[0];
        assert(activity && Hooks.call("dnd5e.preUseActivity", activity, {}, {}, {}) === false,
          "La actividad se permitió sin objetivo");
        return "19 documentos, importación de Ira de la Tormenta y bloqueo sin objetivo";
      });

      await check("wizard-pack-and-hook", ["dnd5e-2024-wizard-schools", "dnd-players-handbook"], async () => {
        const pack = game.packs.get("dnd5e-2024-wizard-schools.classes24");
        const documents = await pack.getDocuments();
        assert(documents.length === 24, `Se esperaban 24 documentos, hay ${documents.length}`);
        const item = documents.find(doc => doc.id === "wz24BenignTrn001");
        const spell = await game.packs.get("dnd5e.spells24").getDocument("phbsplFogCloud00");
        const feature = source(item);
        feature.system.uses.spent = 0;
        const imported = await actor([feature, source(spell)]);
        const feat = imported.items.get(item.id);
        const activity = feat?.system.activities.get("wz24CnjBeniAct01");
        const conjuration = imported.items.get(spell.id)?.system.activities.contents[0];
        assert(feat?.system.uses.spent === 0 && activity && conjuration, "Preparación incompleta");
        const sheet = feat.sheet;
        let label;
        try {
          await sheet.render({force: true});
          await until(() => sheet.rendered && sheet.element?.isConnected, "No se abrió la ficha del rasgo");
          sheet.changeTab("activities", "primary");
          const activityTitle = () => sheet.element.querySelector(`[data-activity-id="${activity.id}"] .activity-name .title`);
          await until(() => activityTitle()?.getClientRects().length, "La etiqueta de la actividad no se mostró");
          label = activityTitle().textContent.trim();
          assert(label === activity.name, `Etiqueta inesperada en la ficha: ${label}`);
        } finally {
          await sheet.close();
        }
        const dialog = {configure: false};
        const message = {create: false};
        const used = await activity.use({subsequentActions: false}, dialog, message);
        assert(used && feat.system.uses.spent === 1, "La actividad no consumió exactamente un uso");
        const spent = feat.system.uses.spent;
        const onMessage = Hooks.on("createChatMessage", doc => {
          if (doc.speaker.actor === imported.id) fixtures.messages.push(doc.id);
        });
        try {
          const cast = await conjuration.use({
            create: false, consume: {spellSlot: false}, concentration: {begin: false}, subsequentActions: false,
          }, dialog, message);
          assert(cast, "No se pudo lanzar el conjuro de Conjuración de prueba");
          await until(() => feat.system.uses.spent === 0 && fixtures.messages.length,
            "El conjuro no recuperó el uso o faltó el mensaje de recuperación");
        } finally {
          Hooks.off("createChatMessage", onMessage);
        }
        const translator = game.modules.get("translate-dnd5e-wizard-schools-2024-es");
        const translationVersion = translator?.active ? translator.version : null;
        const expectedLabel = translationVersion && !foundry.utils.isNewerVersion("1.14.2", translationVersion)
          ? "Usar" : null;
        if (expectedLabel) {
          assert(label === expectedLabel,
            `Trasposición Benigna (${translationVersion}): se esperaba «${expectedLabel}» en la ficha y se mostró «${label}».`);
        }
        return {documents: documents.length, label, translationVersion, expectedLabel, spent, recovered: feat.system.uses.spent === 0};
      });

      await check("spell-advancement", ["dnd5e-spell-advancement", "dnd-players-handbook"], async () => {
        const book = game.packs.get("dnd-players-handbook.classes");
        const subclass = source(await book.getDocument("phbrgeArcaneTric"));
        const spellcasting = source(await book.getDocument("phbrgeSpellcasti"));
        const index = await book.getIndex({fields: ["type", "system.identifier"]});
        const rogue = index.find(item => item.type === "class" && item.system.identifier === "rogue");
        assert(rogue, "Clase Pícaro no encontrada");
        const cls = source(await book.getDocument(rogue._id));
        cls.system.levels = 3;
        const fixture = new Actor.implementation({name: `QA ${runId}`, type: "character", items: [cls, subclass, spellcasting]});
        const api = game.modules.get("dnd5e-spell-advancement").api;
        const review = api.reviewExistingActorSpellAdvancements([fixture]);
        const entry = [...review.pending, ...review.reconciled].find(row => row.item.id === subclass._id);
        assert(entry?.missing.length === 1 && entry.missing[0] === "dsaATSpells00001",
          `Avances preparados inesperados: ${entry?.missing.join(", ") ?? "sin avance"}`);
        return "Tramposo Arcano de nivel 3 con solo el avance de conjuros preparados pendiente";
      });

      for (const linked of [true, false]) {
        await check(linked ? "death-effects-linked" : "death-effects-unlinked", ["dnd5e-death-token-effects"], async () => {
          const placed = await token(await actor(), linked);
          const overlay = () => Boolean(placed.object?.children.find(child => child.name?.startsWith("dnd5e-death-token-effects-overlay-")));
          await placed.actor.update({"system.attributes.hp.value": 0, "system.attributes.death.failure": 1});
          await until(overlay, "No se dibujó el indicador con un fallo");
          await placed.actor.update({"system.attributes.death.failure": 3});
          const applyDead = game.settings.get("dnd5e-death-token-effects", "applyDeadAtThreeFailures");
          if (applyDead) await until(() => placed.actor.statuses.has("dead"), "No apareció el estado Muerto");
          await placed.actor.update({"system.attributes.hp.value": 12});
          await until(() => !overlay(), "El indicador permaneció después de curar");
          if (game.settings.get("dnd5e-death-token-effects", "removeDeadWhenHealed")) {
            await until(() => !placed.actor.statuses.has("dead"), "El estado Muerto permaneció después de curar");
          }
          return "Indicador con un fallo, tres fallos y retirada del indicador al curar";
        });
      }

      await check("durability-write", ["dnd5e-durability-crafting"], async () => {
        const module = game.modules.get("dnd5e-durability-crafting");
        const api = module.api;
        assert(api, "API de durabilidad ausente");
        const original = game.settings.get(module.id, "enabled");
        if (!original) await game.settings.set(module.id, "enabled", true);
        try {
          const recipe = api.getMundaneRecipes().find(row => row.id === "dagger");
          assert(recipe, "No se encontró la receta de daga");
          const data = source(await fromUuid(recipe.resultUuid));
          delete data._id;
          data.name = `QA ${runId}`;
          data.system.price = {value: 5, denomination: "sp"};
          const item = await Item.implementation.create(data);
          fixtures.items.push(item.id);
          await api.initialize(item, 100);
          const revision = api.read(item).revision;
          await api.adjust(item, -25, {operationId: runId, expectedRevision: revision});
          await api.adjust(item, -25, {operationId: runId, expectedRevision: revision});
          const state = api.read(item);
          assert(state.physical.value === 75 && state.revision === revision + 1, "El desgaste se duplicó o no persistió");
          assert(Number.isFinite(api.quoteRepair(item, 100).costCopper), "Coste de reparación inválido");
          return "Desgaste idempotente y coste de reparación calculado";
        } finally {
          if (!original) await game.settings.set(module.id, "enabled", original);
        }
      });

      await check("patrol-token-mode", ["patrol", "patrol-intelligence"], async () => {
        const api = game.modules.get("patrol-intelligence").api;
        assert(api, "API de Patrol Intelligence ausente");
        const placed = await token(await actor(), false);
        const initial = api.getTokenConfig(placed);
        assert(initial.mode === "DM" && !initial.enabled, "Estado inicial del token inesperado");
        const auto = await api.control.setMode(placed, "AUTO");
        const dm = await api.control.setMode(placed, "DM");
        assert(auto.generation + 1 === dm.generation && api.getTokenConfig(await fromUuid(placed.uuid)).mode === "DM",
          "La transición DM → AUTO → DM no quedó guardada");
        return "Modo DM → AUTO → DM persistido";
      });

      await check("babele-srd-spell", ["babele", "lib-wrapper", "translate-dnd5e-sdr2-es"], async () => {
        assert(report.modules.babele.version === EXPECTED.babele, `Se esperaba Babele ${EXPECTED.babele}`);
        assert(/^es(?:-|$)/i.test(report.language), "El cliente de QA debe estar en español");
        const pack = game.packs.get("dnd5e.spells24");
        assert(globalThis.Babele.get().isTranslated(pack.collection), "Babele no marcó el pack SRD como traducido");
        const spell = await pack.getDocument("phbsplMagicMissi");
        assert(spell?.name === "Proyectil mágico", `Traducción inesperada: ${spell?.name}`);
        const imported = await actor([source(spell)]);
        assert(imported.items.get(spell.id)?.name === "Proyectil mágico", "La ficha perdió el nombre traducido");
        return "Proyectil mágico traducido en el compendio y en la ficha";
      });

      for (const fixture of translations) {
        await check(fixture.module, ["babele", fixture.module, fixture.pack.split(".")[0]], async () => {
          assert(/^es(?:-|$)/i.test(report.language), "El cliente de QA debe estar en español");
          const pack = game.packs.get(fixture.pack);
          assert(pack && globalThis.Babele.get().isTranslated(pack.collection), `Compendio sin traducir: ${fixture.pack}`);
          const indexed = (await pack.getIndex()).get(fixture.id);
          const doc = await pack.getDocument(fixture.id);
          assert(indexed?.name === fixture.name && doc?.name === fixture.name,
            `Se esperaba «${fixture.name}». Índice: ${indexed?.name}. Documento: ${doc?.name}.`);
          const originalName = doc.flags.babele?.originalName;
          assert(originalName && originalName !== doc.name, "Babele no conserva un nombre original distinto");

          const collection = game.collections.get(pack.documentName);
          const imported = await collection.importFromCompendium(pack, doc.id);
          fixtures.imports.push(imported);
          assert(collection.get(imported.id)?.name === fixture.name && imported._stats.compendiumSource === doc.uuid,
            "La importación perdió la traducción o el origen");

          const detail = {pack: pack.collection, id: doc.id, original: originalName, name: imported.name};
          if (fixture.activity) {
            const activity = imported.system.activities?.get(fixture.activity.id);
            assert(activity && (!fixture.activity.name || activity.name === fixture.activity.name),
              `Actividad ausente o sin traducir: ${activity?.name}`);
            detail.activity = activity.name;
          }
          if (fixture.item) {
            const item = imported.items.get(fixture.item.id);
            assert(item?.name === fixture.item.name && item.system.activities?.size,
              `Ataque ausente o sin traducir: ${item?.name}`);
            detail.attack = item.name;
          }
          if (fixture.tableResult) {
            const row = imported.results.get(fixture.tableResult.id);
            assert(row, "La tabla importada perdió el resultado de prueba");
            const roll = Roll.defaultImplementation.create(String(row.range[0]));
            const draw = await imported.roll({roll, recursive: false});
            const result = draw.results.find(entry => entry.id === row.id);
            assert(result?.description?.includes(fixture.tableResult.text), "La tirada no devolvió el resultado traducido");
            detail.roll = {total: draw.roll.total, resultId: result.id, translated: true};
          }
          const sheet = imported.sheet;
          try {
            await sheet.render({force: true});
            await until(() => sheet.rendered && sheet.element?.isConnected, "No se abrió la ficha importada");
            detail.sheet = true;
          } finally {
            await sheet.close();
          }
          return detail;
        });
      }
    } finally {
      await check("cleanup", [], async () => {
        const failures = [];
        const deletions = [
          () => fixtures.scene?.delete(),
          () => fixtures.actors.length && Actor.implementation.deleteDocuments(fixtures.actors),
          () => fixtures.items.length && Item.implementation.deleteDocuments(fixtures.items),
          () => fixtures.messages.length && ChatMessage.implementation.deleteDocuments(fixtures.messages),
          () => Promise.all(fixtures.imports.map(doc => doc.delete())),
        ];
        for (const remove of deletions) {
          try { await remove(); } catch (error) { failures.push(error.message); }
        }
        assert(!failures.length, failures.join(" | "));
        return "Eliminación de la escena y documentos temporales";
      });
    }
  }

  if (!showReport) return report;
  const {escapeHTML} = foundry.utils;
  const json = JSON.stringify(report, null, 2);
  console.info(`QA_FOUNDRY_REPORT ${JSON.stringify(report)}`);
  await foundry.applications.api.DialogV2.prompt({window: {title: "QA Foundry · resultados"},
    content: `<ul>${results.map(result => `<li>${escapeHTML(`${result.id} · ${result.status} · ${result.detail}`)}</li>`).join("")}</ul>
      <textarea aria-label="Resultados JSON" readonly rows="10">${escapeHTML(json)}</textarea>`,
    ok: {label: "Cerrar"}, rejectClose: false});
  return report;
}
