# Primer ciclo funcional de QA en Foundry 14.371 y D&D5e 6.1.2

El 9 de diciembre de 2026 a las 14:48 CET, el mundo `qa-compat-14371-612` pasó los **ocho casos funcionales** del ciclo. También pasaron la comprobación de versiones y la limpieza de la escena y los documentos temporales. El cliente era GM, estaba en español y utilizaba Babele 2.9.1, Player’s Handbook 3.0.0, libWrapper 1.13.5.1, Patrol 5.0.12 y la localización de Foundry 14.370.1. [Resultados, versiones y hashes en JSON](qa-foundry-14.371-dnd5e-6.1.2-2026-12-09.json)

## Resultados en Foundry

| Caso | Resultado observado |
| --- | --- |
| Dominios 1.14.1 | Abrió 19 documentos, importó Ira de la Tormenta a una ficha y bloqueó el uso sin objetivo. |
| Escuelas 2.14.2 | Abrió 24 documentos, importó Trasposición Benigna y recuperó un uso al invocar el hook de un conjuro de Conjuración. |
| Spell Advancement 1.14.7 | En un Tramposo Arcano de nivel 3 solo quedó pendiente el avance de conjuros preparados. |
| Death Token Effects 1.14.7, token vinculado | El indicador apareció con un fallo, se procesaron tres fallos y el indicador se retiró al curar. |
| Death Token Effects 1.14.7, token no vinculado | Se observó el mismo ciclo de indicador, fallos y curación. |
| Durability Crafting 0.14.0 | La segunda llamada con el mismo identificador de operación conservó el desgaste de la primera. El coste de reparación fue válido. |
| Patrol Intelligence 0.14.0 | El token persistió el cambio de modo `DM → AUTO → DM`. |
| Traducción SRD 1.14.7 con Babele 2.9.1 | Mostró «Proyectil mágico» en el compendio y conservó el nombre traducido en la ficha importada. |

Los casos con Player’s Handbook usaron la copia autorizada del entorno. El resultado de Babele cubre una importación de SRD. La comprobación del aviso de Patrol se recoge a continuación.

## Seguimiento de las regiones de Patrol

El 9 de diciembre a las 15:13 CET, los **cuatro casos de regiones** pasaron en el mismo mundo con Patrol 5.0.12 y Patrol Intelligence 0.14.0. La limpieza y la restauración de la pausa también pasaron. [Resultados y procedencia en JSON](qa-foundry-14.371-dnd5e-6.1.2-2026-12-09.json)

Antes de aplicar la corrección, el aviso se reprodujo al recargar Foundry. Patrol registraba el modelo como `patrol.patrolArea` y solicitaba su hoja específica con `types: ["patrolArea"]`. Foundry solo tenía el modelo cualificado y rechazaba ese registro de hoja. La hoja disponible era `core.RegionBehaviorConfig`. Esta hoja genérica mostró los controles de Patrol a partir del modelo y guardó los cambios desde la interfaz. [Documentación de registro de hojas de Foundry 14](https://foundryvtt.com/api/v14/modules/foundry.applications.sheets.html#registration)

| Caso | Resultado observado |
| --- | --- |
| Hoja y persistencia | La hoja mostró los campos del comportamiento. Al guardar desde el control de peso se conservó el valor 73 y la lista de permitidos. |
| Filtros | Cada token solo podía elegir su región permitida. La exclusión tuvo prioridad y la región volvió a estar disponible al reactivarla. |
| Modo de área | El token completó los 2 pasos calculados y su ruta quedó dentro de la región. |
| Modo de borde | El token recorrió los cuatro vértices en 16 pasos y volvió a su posición inicial. |

La comprobación cubrió regiones rectangulares en cuadrícula, sin combate, muros ni puertas. El primer intento de automatizar la entrada del peso mediante el campo numérico no guardó el cambio. La repetición con el control deslizante confirmó el valor antes de enviar el formulario y verificó su persistencia. [Guion reproducible de regiones](../qa/patrol-regions.mjs)

### Verificación de la corrección

En la repetición de las 15:21 CET se probó un [parche reversible para la copia de Patrol 5.0.12 instalada en QA](../qa/patch_patrol_sheet.py). El registro usa la misma clave `patrol.patrolArea` que el modelo y declara la hoja específica como predeterminada. Tras recargar, el aviso de subtipo desconocido dejó de aparecer y el cliente seleccionó `patrol.PatrolRegionBehaviorConfig`.

| Caso repetido | Resultado con el parche |
| --- | --- |
| Hoja y persistencia | Se abrió `PatrolRegionBehaviorConfig`. Guardó el peso 73 y conservó la lista de permitidos. |
| Filtros | Se respetaron las listas de permitidos y excluidos, la deshabilitación y la reactivación. |
| Modo de área | El token completó los 3 pasos calculados dentro de la región. |
| Modo de borde | El token completó los 16 pasos, pasó por los cuatro vértices y volvió al origen. |

También se restauró la pausa y se eliminaron la escena, las regiones, los tokens y el actor temporales. El JSON conserva el antes y el después, incluido el SHA-256 del archivo corregido. El resumen combinado cuenta cada caso funcional una vez. [Evidencia en JSON](qa-foundry-14.371-dnd5e-6.1.2-2026-12-09.json)

## Procedencia de los paquetes

Foundry cargó los módulos propios desde los montajes de desarrollo del contenedor. Se compararon los archivos incluidos en cada ZIP con esos montajes. Los siete archivos ZIP pasaron CRC y sus SHA-256 coincidieron con los de la verificación pública del 27 de noviembre.

| Módulo | Comparación de los archivos del ZIP con el montaje |
| --- | --- |
| Death Token Effects, Durability Crafting y traducción SRD | Todos los archivos del ZIP coincidieron byte por byte. |
| Spell Advancement | Solo difirieron los finales de línea de `README.md`. |
| Patrol Intelligence | Los 17 archivos distintos coincidieron al normalizar los finales de línea. |
| Dominios y Escuelas | Las diferencias se concentraron en los archivos internos de LevelDB de `packs/classes24`. |

Además, se extrajeron los packs de Dominios y Escuelas desde los ZIP a copias temporales. El lector `classic-level` del contenedor abrió ambas bases, leyó el JSON y encontró **19 y 24 Items** respectivamente. En ambos ZIP, `CURRENT` terminaba en LF y apuntaba al manifiesto legible de la base. Esta comprobación cubre la apertura del pack distribuido. La instalación completa de los siete ZIP en un directorio de datos limpio queda pendiente.

Este informe complementa la [auditoría estática de GitHub](foundry-14.371-dnd5e-6.1.2.md). La [macro de QA](../qa/foundry-runtime.mjs) documenta las aserciones exactas de cada caso.
