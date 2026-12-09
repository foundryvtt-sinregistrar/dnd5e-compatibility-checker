# QA automatizada de Foundry 14.371 / D&D5e release-6.1.2

Ejecución UTC · 2026-12-09T21:35:38.854884+00:00
Identificador · `85f8c0ef561ce8c4b801`

[Auditoría estática](foundry-14.371-dnd5e-6.1.2.md)

**20 aprobados · 0 fallidos · 0 bloqueados**

Patrol 5.0.12 usa la copia de QA con la hoja cualificada. SHA-256 de `index.js` · `e22a71c58371d50200c4e71d7750f0e01503f9b744240b3aa480aeea802ad4c2`.

## Escenarios y bloqueos

| Caso | Resultado | Detalle |
|---|---|---|
| cleric-pack-and-hook | pass | 19 documentos, importación de Ira de la Tormenta y bloqueo sin objetivo |
| wizard-pack-and-hook | pass | {"documents": 24, "label": "Usar", "translationVersion": "1.14.2", "expectedLabel": "Usar", "spent": 1, "recovered": true} |
| spell-advancement | pass | Tramposo Arcano de nivel 3 con solo el avance de conjuros preparados pendiente |
| death-effects-linked | pass | Indicador con un fallo, tres fallos y retirada del indicador al curar |
| death-effects-unlinked | pass | Indicador con un fallo, tres fallos y retirada del indicador al curar |
| durability-write | pass | Desgaste idempotente y coste de reparación calculado |
| patrol-token-mode | pass | Modo DM → AUTO → DM persistido |
| babele-srd-spell | pass | Proyectil mágico traducido en el compendio y en la ficha |
| translate-dnd5e-cleric-domains-2024-es | pass | {"pack": "dnd5e-2024-cleric-domains.classes24", "id": "cl24WrathStorm01", "original": "Wrath of the Storm", "name": "Ira de la Tormenta", "activity": "Ira de la Tormenta", "sheet": true} |
| translate-dnd5e-wizard-schools-2024-es | pass | {"pack": "dnd5e-2024-wizard-schools.classes24", "id": "wz24BenignTrn001", "original": "Benign Transposition", "name": "Trasposición Benigna", "activity": "Usar", "sheet": true} |
| translate-dnd5e-dm-2024-es | pass | {"pack": "dnd-dungeon-masters-guide.tables", "id": "dmgAdventureClim", "original": "Adventure Climax", "name": "Clímax para aventuras", "roll": {"total": 1, "resultId": "Lei7pLDJJa4lvIom", "translated": true}, "sheet": true} |
| translate-dnd5e-mm-2024-es | pass | {"pack": "dnd-monster-manual.actors", "id": "mmAdultBlackDrag", "original": "Adult Black Dragon", "name": "Dragón negro adulto", "attack": "Aliento ácido", "sheet": true} |
| translate-dnd5e-phandelver-below-es | pass | {"pack": "dnd-phandelver-below.pbso-bestiary", "id": "7EmUVycEASn7SFL0", "original": "Violet Fungus", "name": "Hongo violeta", "attack": "Toque putrefacto", "sheet": true} |
| translate-dnd5e-phb-2024-es | pass | {"pack": "dnd-players-handbook.spells", "id": "phbsplAlarm00000", "original": "Alarm", "name": "Alarma", "activity": "Lanzar sobre un área", "sheet": true} |
| translate-dnd5e-tashas-cauldron | pass | {"pack": "dnd-tashas-cauldron.tcoe-magic-items", "id": "tcoeArcgrimp1000", "original": "Arcane Grimoire +1", "name": "Grimorio arcano +1", "sheet": true} |
| translate-dnd5e-tomb-annihilation-es | pass | {"pack": "dnd-tomb-annihilation.tables", "id": "dmgRanEncDeadExp", "original": "Dead Explorers", "name": "Exploradores muertos", "roll": {"total": 1, "resultId": "JMde8tQuLzKkkRyE", "translated": true}, "sheet": true} |
| registered-model-and-sheet | pass | {"sheet": "PatrolRegionBehaviorConfig", "weight": 73, "type": "patrol.patrolArea"} |
| region-filters | pass | Listas de permitidos y excluidos, deshabilitación y reactivación aplicadas |
| area-movement | pass | {"from": {"x": 300, "y": 300}, "to": {"x": 500, "y": 300}, "steps": 2} |
| edge-movement | pass | {"from": {"x": 900, "y": 200}, "to": {"x": 900, "y": 200}, "steps": 16, "corners": 4} |

## Versiones y ZIP

La cobertura «Escenarios» indica que el ciclo incluye una prueba en juego para el módulo. La columna de SHA-256 identifica cada ZIP instalado.

| Módulo | Versión | Cobertura | SHA-256 |
|---|---|---|---|
| dnd5e-2024-cleric-domains | 1.14.1 | Escenarios | `96cb112f6a5d21de53b882146651ce039283085f7fb8ea61741babdedc7225e2` |
| dnd5e-2024-wizard-schools | 2.14.2 | Escenarios | `8a87c031d8e0c041b561a0aa745b9817f6c798e7b09a44845a956c7afc67a234` |
| dnd5e-death-token-effects | 1.14.7 | Escenarios | `4ff0e50acb856870e97e5563b16c7442470f122d6262efeb6312369364a1510b` |
| dnd5e-durability-crafting | 0.14.0 | Escenarios | `b0e17d229873d8a0df9208504550cf0b7673caf35e65eeb393d240d86f9cefd1` |
| dnd5e-spell-advancement | 1.14.7 | Escenarios | `fb53ca4a0a8648e27533bbe94fefc129274e543217a1da6bb31411d80a596fa0` |
| patrol-intelligence | 0.14.0 | Escenarios | `d29259ec85cce11fe082a442b4d42ada49a957d8f5b85811d0027a738d3aa294` |
| translate-dnd5e-cleric-domains-2024-es | 1.14.2 | Escenarios | `eb8ffb62765cdd481696bb38e8d8fcc2afc60315fcff363b68ee3b8e9d03f1c0` |
| translate-dnd5e-dm-2024-es | 1.14.3 | Escenarios | `fb3bdb52c026b4dbb02061f79cfdc0e8ae0e731ff8d38ddcd9b4663876d0af65` |
| translate-dnd5e-mm-2024-es | 1.14.5 | Escenarios | `f4948d4e510d7211f4afc3c1b8388113ea01fff103b28046d8f47fe7716444ef` |
| translate-dnd5e-phandelver-below-es | 1.14.4 | Escenarios | `ad565a114088afc179b0ce37a40594df320f116c50efd314a1a585c4bc7ca228` |
| translate-dnd5e-phb-2024-es | 1.14.6 | Escenarios | `e52073c31e6a0ededf6862b90545efc2e80a46a51be18be5849a235b1aaed8ab` |
| translate-dnd5e-sdr2-es | 1.14.7 | Escenarios | `2317d9a56cfc21abd80c3875b461ac6e4639c419fe3e851a471d9799eb3af4c7` |
| translate-dnd5e-tashas-cauldron | 1.14.6 | Escenarios | `10192526555b5dd02dbae392993894682ed53299f565306f126d61a842002624` |
| translate-dnd5e-tomb-annihilation-es | 1.14.3 | Escenarios | `997814b75892003cb1bc8bf29fe27a6b998269ed23b4eb35208ca968f7bae371` |
| translate-dnd5e-wizard-schools-2024-es | 1.14.2 | Escenarios | `a695bab49be3fd3b0af92db6ab244898fc4fc164da7f91d9b1cc1a1f27957c30` |

## Regresión de Trasposición Benigna

El caso `wizard-pack-and-hook` lee la etiqueta visible en la pestaña Actividades. Desde la versión 1.14.2 del traductor exige «Usar». También comprueba que la actividad consuma un uso y que recuperarlo al lanzar un conjuro de Conjuración funcione.

| ZIP probado en QA limpia | Etiqueta visible | Resultado del caso |
|---|---|---|
| v1.14.2 publicada | Usar | Aprobado. Gastó un uso y lo recuperó. |
| Copia local de v1.14.2 con el nombre de la actividad vacío | Use | Fallo esperado. La prueba detectó la etiqueta en inglés. |
| v1.14.1 publicada | Use | Aprobado. El criterio de idioma empieza en la v1.14.2. |

El control negativo produjo un único fallo entre los 20 casos. Su evidencia consta en el JSON junto con los SHA-256 de los ZIP probados.
