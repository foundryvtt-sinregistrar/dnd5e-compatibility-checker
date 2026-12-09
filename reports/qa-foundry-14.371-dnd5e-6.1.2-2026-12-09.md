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

Al arrancar, Patrol emitió un aviso de registro de hoja para el subtipo de región `patrolArea`. El caso del ciclo comprobó el modo del token. Queda pendiente comprobar la configuración y ejecución de regiones de patrulla. Los casos con Player’s Handbook usaron la copia autorizada del entorno. El resultado de Babele cubre una importación de SRD.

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
