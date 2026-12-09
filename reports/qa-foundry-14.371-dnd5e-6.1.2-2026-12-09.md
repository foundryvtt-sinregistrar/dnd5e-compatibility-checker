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

Además, se extrajeron los packs de Dominios y Escuelas desde los ZIP a copias temporales. El lector `classic-level` del contenedor abrió ambas bases, leyó el JSON y encontró **19 y 24 Items** respectivamente. En ambos ZIP, `CURRENT` terminaba en LF y apuntaba al manifiesto legible de la base. Después se completó el [ciclo con los siete ZIP publicados](#ciclo-con-los-siete-zip-publicados).

## Ciclo con los siete ZIP publicados

El 9 de diciembre, entre las 15:44 y las 15:46 CET, se repitió el ciclo con **Foundry 14.371, D&D5e 6.1.2 y Babele 2.9.1** en `foundryvtt-14.371-qa-releases`. La instancia usó un directorio de datos independiente, un mundo creado desde cero y un puerto limitado a la propia máquina. Se instalaron los siete ZIP con los SHA-256 publicados por GitHub y el ZIP oficial de D&D5e. Foundry cargó los archivos extraídos. Player’s Handbook 3.0.0 y las demás dependencias se copiaron de la instalación autorizada. [Versiones y procedencia en JSON](qa-foundry-14.371-dnd5e-6.1.2-2026-12-09.json)

| ZIP instalado | Resultado observado |
| --- | --- |
| Dominios 1.14.1 | Abrió los 19 documentos, importó Ira de la Tormenta y bloqueó el uso sin objetivo. |
| Escuelas 2.14.2 | Abrió los 24 documentos, importó Trasposición Benigna y recuperó un uso con el hook de Conjuración. |
| Spell Advancement 1.14.7 | En el Tramposo Arcano de nivel 3 solo quedó pendiente el avance de conjuros preparados. |
| Death Token Effects 1.14.7 | El indicador apareció y se retiró al curar, tanto en el token vinculado como en el no vinculado. |
| Durability Crafting 0.14.0, preliminar | Una operación repetida conservó el desgaste inicial y el cálculo de reparación dio un coste finito. |
| Patrol Intelligence 0.14.0 | El token persistió el cambio de modo `DM → AUTO → DM`. |
| Traducción SRD 1.14.7 | Babele mostró «Proyectil mágico» en el compendio y conservó la traducción al importarlo a la ficha. |

Con **Patrol 5.0.12 original**, también pasaron los cuatro casos de regiones. El aviso `patrolArea` se reprodujo al arrancar. La hoja genérica guardó el peso 73, los filtros se respetaron, el token completó su ruta interior y el de borde recorrió los cuatro vértices en 16 pasos y volvió al origen. Sumados a los ocho casos base, fueron **12 aprobados, 0 fallos y 0 bloqueados**.

Se aplicó el [parche documentado](../qa/patch_patrol_sheet.py) solo a la dependencia Patrol en esa instancia y se repitieron los cuatro casos. Tras recargar, desapareció el aviso, se abrió la hoja específica y se guardó el peso 73. Los filtros y ambos recorridos volvieron a pasar. La comprobación de entorno y la limpieza de los datos temporales también pasaron.

Antes del arranque, cada archivo instalado coincidía byte por byte con su entrada en el ZIP. Tras el ciclo, las diferencias se limitaron a los archivos internos de LevelDB de Dominios y Escuelas. El contenedor limpio quedó detenido con sus datos conservados. El contenedor de desarrollo siguió activo.

Este informe complementa la [auditoría estática de GitHub](foundry-14.371-dnd5e-6.1.2.md). La [macro de QA](../qa/foundry-runtime.mjs) documenta las aserciones exactas de cada caso.

## ZIP candidato de Escuelas de Mago

La instancia limpia de QA ejecutó el ciclo en Foundry 14.371, D&D5e 6.1.2, Babele 2.9.1 y con el cliente en español. Se usaron los ZIP publicados para los otros 14 módulos. El traductor de Escuelas de Mago se construyó con el [commit del módulo](https://github.com/foundryvtt-sinregistrar/translate-dnd5e-wizard-schools-2024-es/commit/437317517db19b7b789842dd3347806b82be97bb), manifiesto 1.14.1 y SHA-256 `fcaae8ca5c8a17ba609ae9340882d26ce98869f4977298c0f7ec69ebd4b6ac4b`.

| Comprobación | Resultado |
|---|---|
| Referencia publicada `v1.14.1` | `Use` en la actividad `wz24CnjBeniAct01`. [Evidencia del ciclo automático](qa-foundry-14.371-dnd5e-6.1.2-auto-0d287898c5ad237ef7b8.md) |
| Etiqueta del ZIP candidato | **Usar** en la pestaña Actividades de la ficha y en el rasgo importado. |
| Uso del rasgo | La actividad consumió exactamente un uso. |
| Recuperación | Lanzar un conjuro de Conjuración de nivel 1 devolvió el gasto a cero y generó el mensaje de recuperación. |

El ciclo completo obtuvo **20 aprobados, 0 fallos y 0 bloqueos**. Se retiraron los documentos y el mensaje de prueba. [Auditoría estática](foundry-14.371-dnd5e-6.1.2.md)
