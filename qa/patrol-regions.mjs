const WORLD = "qa-compat-14371-612";
const BEHAVIOR = "patrol.patrolArea";
const SPECIFIC_SHEET = "patrol.PatrolRegionBehaviorConfig";
const SIZE = 100;

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

async function until(test, message, timeout = 6000) {
  for (let elapsed = 0; elapsed < timeout; elapsed += 120) {
    if (test()) return;
    await new Promise(resolve => setTimeout(resolve, 120));
  }
  throw new Error(message);
}

export async function run({expectSpecificSheet = false, foundryVersion = "14.371", dnd5eVersion = "6.1.2",
  showReport = true} = {}) {
  assert(game.user?.isGM && game.world.id === WORLD, `Ejecutar como GM en ${WORLD}`);
  const module = game.modules.get("patrol");
  const patrol = module?.API?.patrol;
  const report = {
    date: new Date().toISOString(), world: game.world.id,
    foundry: `${game.release.generation}.${game.release.build}`, dnd5e: game.system.version,
    patrol: module?.version ?? null, patrolIntelligence: game.modules.get("patrol-intelligence")?.version ?? null,
    registration: {}, results: [],
  };
  const previous = {scene: canvas.scene, paused: game.paused};
  const fixtures = {};

  async function check(id, test) {
    try { report.results.push({id, status: "pass", detail: await test()}); }
    catch (error) { report.results.push({id, status: "fail", detail: error.message}); }
  }

  async function makeRegion(type, x, token) {
    const [region] = await fixtures.scene.createEmbeddedDocuments("Region", [{
      name: `QA Patrol ${type}`, color: "#fe6c0b",
      shapes: [{type: "rectangle", x, y: 200, width: 400, height: 400, anchorX: 0, anchorY: 0}],
      behaviors: [{name: "QA Patrol Area", type: BEHAVIOR, system: {type, whitelist: [token.id]}}],
    }]);
    const behavior = region?.behaviors.contents[0];
    assert(behavior?.type === BEHAVIOR && behavior.system.type === type, `No se creó la región ${type}`);
    return {region, behavior, token};
  }

  async function makeToken(name, x, y) {
    const source = await fixtures.actor.getTokenDocument({name, x, y, hidden: true, actorLink: false,
      flags: {patrol: {enablePatrol: true}}});
    const [token] = await fixtures.scene.createEmbeddedDocuments("Token", [source.toObject()]);
    assert(token.object && token.getFlag("patrol", "enablePatrol"), `El token ${name} no quedó listo`);
    return token;
  }

  async function followPath(token, path) {
    for (const point of path.slice(1)) {
      await patrol.stepToken(token.object);
      await until(() => token.x === point.x && token.y === point.y, `El token no alcanzó ${point.x}, ${point.y}`);
    }
  }

  try {
    assert(report.foundry === foundryVersion && report.dnd5e === dnd5eVersion && report.patrol === "5.0.12", "Combinación inesperada");
    assert(module.active && patrol && !patrol.stepping && !game.combat?.started, "Patrol debe estar activo, sin bucle de movimiento ni combate");
    const {dataModels, sheetClasses} = CONFIG.RegionBehavior;
    report.registration = {
      qualifiedModel: Object.hasOwn(dataModels, BEHAVIOR),
      bareModel: Object.hasOwn(dataModels, "patrolArea"),
      qualifiedSheetIds: Object.keys(sheetClasses[BEHAVIOR] ?? {}),
      defaultSheetId: foundry.applications.apps.DocumentSheetConfig.getSheetClassesForSubType("RegionBehavior", BEHAVIOR).defaultClass,
    };
    assert(report.registration.qualifiedModel, "No está registrado el modelo patrol.patrolArea");

    fixtures.scene = await Scene.implementation.create({name: "QA · regiones de Patrol", width: 1600, height: 1000,
      padding: 0, grid: {type: CONST.GRID_TYPES.SQUARE, size: SIZE, distance: 5}});
    await fixtures.scene.view();
    await until(() => canvas.ready && canvas.scene?.id === fixtures.scene.id, "La escena de prueba no quedó lista");
    fixtures.actor = await Actor.implementation.create({name: "QA · patrullero", type: "npc"});
    const area = await makeRegion("area", 200, await makeToken("QA área", 300, 300));
    const edge = await makeRegion("edge", 900, await makeToken("QA borde", 900, 200));

    await check("registered-model-and-sheet", async () => {
      const sheet = area.behavior.sheet;
      assert(sheet, "Foundry no asignó una hoja al comportamiento");
      report.registration.selectedSheet = sheet.constructor.name;
      if (expectSpecificSheet) {
        assert(report.registration.qualifiedSheetIds.includes(SPECIFIC_SHEET), "Falta el registro cualificado de la hoja de Patrol");
        assert(sheet.constructor.name === "PatrolRegionBehaviorConfig", "Foundry no seleccionó la hoja específica de Patrol");
      }
      try {
        await sheet.render({force: true});
        const find = field => sheet.element?.querySelector(`[name="system.${field}"]`);
        await until(() => sheet.rendered && find("type") && find("weight"), "No se mostraron los controles del tipo y del peso");
        report.registration.sheetFields = [...sheet.element.querySelectorAll('[name^="system."]')].map(e => e.getAttribute("name"));
        // The GM or browser test submits 73 using the actual sheet.
        const persisted = () => game.scenes.get(fixtures.scene.id).regions.get(area.region.id).behaviors.get(area.behavior.id);
        await until(() => persisted().system.weight === 73, "La hoja no guardó el peso 73", 60000);
        assert(persisted().system.whitelist.has(area.token.id), "El guardado perdió la lista de permitidos");
        return {sheet: report.registration.selectedSheet, weight: persisted().system.weight, type: persisted().type};
      } finally {
        await sheet.close();
      }
    });

    if (game.paused) await game.togglePause(false, {broadcast: true});
    await until(() => !game.paused, "El mundo de QA siguió en pausa");
    await patrol.stepToken(area.token.object);
    await patrol.stepToken(edge.token.object);
    const areaState = patrol.getToken(area.token.id);
    const edgeState = patrol.getToken(edge.token.id);

    await check("region-filters", async () => {
      const allowed = state => state.getAllowedRegions().map(entry => entry.region.id);
      assert(allowed(areaState).join() === area.region.id && allowed(edgeState).join() === edge.region.id,
        "La lista de permitidos no separó los tokens por región");
      await area.behavior.update({"system.blacklist": [area.token.id]});
      assert(!allowed(areaState).includes(area.region.id), "La lista de excluidos no tuvo prioridad");
      await area.behavior.update({"system.blacklist": [], disabled: true});
      assert(!allowed(areaState).includes(area.region.id), "La región deshabilitada sigue disponible");
      await area.behavior.update({disabled: false});
      assert(allowed(areaState).includes(area.region.id), "La región reactivada sigue excluida");
      return "Listas de permitidos y excluidos, deshabilitación y reactivación aplicadas";
    });

    await check("area-movement", async () => {
      const start = {x: area.token.x, y: area.token.y};
      const path = areaState.path.slice();
      assert(areaState.region?.id === area.region.id && path.length > 1, "Patrol no calculó una ruta en el área");
      assert(path.every(point => area.region.polygonTree.testPoint({x: point.x + SIZE / 2, y: point.y + SIZE / 2})),
        "La ruta sale del área");
      await followPath(area.token, path);
      return {from: start, to: {x: area.token.x, y: area.token.y}, steps: path.length - 1};
    });

    await check("edge-movement", async () => {
      const start = {x: edge.token.x, y: edge.token.y};
      assert(edgeState.region?.id === edge.region.id && edgeState.isEdgeRegion(), "Patrol no seleccionó el modo de borde");
      const path = edgeState.path.slice();
      const key = ({i, j}) => `${i},${j}`;
      const cells = new Set(path.map(point => key(patrol.grid.getOffset({x: point.x + SIZE / 2, y: point.y + SIZE / 2}))));
      const points = edge.region.polygons[0].points;
      const corners = [];
      for (let i = 0; i < points.length; i += 2) corners.push(key(patrol.grid.getOffset({x: points[i], y: points[i + 1]})));
      assert(corners.length === 4 && corners.every(corner => cells.has(corner)), "La ruta de borde no cubrió los cuatro vértices");
      await followPath(edge.token, path);
      assert(edge.token.x === start.x && edge.token.y === start.y, "La ruta de borde no volvió al origen");
      return {from: start, to: {x: edge.token.x, y: edge.token.y}, steps: path.length - 1, corners: corners.length};
    });
  } catch (error) {
    report.results.push({id: "setup", status: "fail", detail: error.message});
  } finally {
    await check("cleanup", async () => {
      const actions = [
        () => game.paused !== previous.paused && game.togglePause(previous.paused, {broadcast: true}),
        () => fixtures.scene && previous.scene?.view(),
        () => fixtures.scene?.delete(),
        () => fixtures.actor?.delete(),
      ];
      const failures = [];
      for (const action of actions) {
        try { await action(); } catch (error) { failures.push(error.message); }
      }
      assert(!failures.length, failures.join(" | "));
      assert(game.paused === previous.paused, "No se restauró la pausa original");
      assert(!fixtures.scene || !game.scenes.has(fixtures.scene.id), "Quedó la escena de prueba");
      assert(!fixtures.actor || !game.actors.has(fixtures.actor.id), "Quedó el actor de prueba");
      return "Pausa restaurada y escena, regiones, tokens y actor eliminados";
    });
  }

  if (!showReport) return report;
  const json = JSON.stringify(report, null, 2);
  console.info(`QA_PATROL_REGIONS ${JSON.stringify(report)}`);
  await foundry.applications.api.DialogV2.prompt({window: {title: "QA Patrol · regiones"},
    content: `<textarea aria-label="Resultados de Patrol" readonly rows="16">${foundry.utils.escapeHTML(json)}</textarea>`,
    ok: {label: "Cerrar"}, rejectClose: false});
  return report;
}
