# Pruebas funcionales en Foundry

El [guion de QA](foundry-runtime.mjs) ejecuta una comprobación en Foundry 14.371 con D&D5e 6.1.2. Para la prueba de traducción usa Babele 2.9.1 con la interfaz en español. Los casos con Player’s Handbook usan la copia autorizada instalada en el entorno local.

1. Crea un mundo D&D5e vacío con el ID `qa-compat-14371-612`. Activa los módulos y las dependencias de los casos que quieras ejecutar.
2. Copia `foundry-runtime.mjs` a `Data/qa-reports/compatibility-cycle/foundry-runtime.mjs` en el directorio de datos de Foundry.
3. Como GM, ejecuta una macro de tipo **Script** con este contenido.

   ```js
   await (await import("/qa-reports/compatibility-cycle/foundry-runtime.mjs")).run();
   ```

El guion crea documentos y una escena exclusivos de la ejecución y registra su limpieza como un caso separado. Al terminar muestra un JSON con las versiones declaradas en el cliente y el resultado de cada caso. Un módulo inactivo aparece como `blocked` en los casos que lo necesitan.

Junto al JSON, identifica si Foundry cargó los archivos extraídos de los ZIP o carpetas de desarrollo y anota cualquier diferencia con los adjuntos publicados. Conserva el SHA-256 de los ZIP usados para poder repetir la comprobación.

Guarda ambos archivos en `reports/` con el nombre base `qa-foundry-CORE-dnd5e-SISTEMA-AAAA-MM-DD`. La sección **QA funcional** del informe de compatibilidad enlaza las ejecuciones de la misma combinación de Foundry y D&D5e. Los recuentos incluyen los casos funcionales del ciclo y los seguimientos de esa misma combinación en `followUps[].runtime`. La comprobación de entorno y la limpieza se conservan en el JSON.

Guarda una repetición desde adjuntos publicados en `cleanReleaseCycle`, con su `runtime`, sus `followUps` y la evidencia de instalación. El informe de compatibilidad muestra esa ejecución en su propia fila. Para confirmar un arreglo de una dependencia durante la misma ejecución, registra la repetición en `recheckAfterPatch`. Los casos repetidos conservan el resultado sin duplicar el recuento de la fila.

## Regiones de Patrol

Copia [patrol-regions.mjs](patrol-regions.mjs) al mismo directorio de datos que el guion inicial y ejecútalo como GM en `qa-compat-14371-612` con Patrol 5.0.12 activo y su bucle de movimiento detenido.

```js
await (await import("/qa-reports/compatibility-cycle/patrol-regions.mjs")).run();
```

Cuando se abra la hoja de la región, sube el control **Weight** a **73** y pulsa **Actualizar comportamiento de región**. El guion comprueba el guardado, los filtros de región y el recorrido completo en los modos de área y borde. Al terminar restaura el estado de pausa y elimina la escena, las regiones, los tokens y el actor de prueba.

### Corrección local para Patrol 5.0.12

Ejecuta el [parche](patch_patrol_sheet.py) sobre el directorio de Patrol instalado en QA.

```powershell
python qa/patch_patrol_sheet.py "C:/docker/foundryvtt/foundryvtt-14.371-dev/data/Data/modules/patrol"
```

El parche comprueba la versión y el SHA-256 del archivo distribuido antes de escribir. Registra la hoja bajo `patrol.patrolArea` y la marca como predeterminada. Se puede deshacer con `--revert` aplicado al mismo directorio.

Recarga Foundry y ejecuta la macro con `run({expectSpecificSheet: true})`. El caso de guardado exigirá que Foundry seleccione `PatrolRegionBehaviorConfig`. Si reinstalas Patrol 5.0.12, vuelve a aplicar el parche para repetir la prueba.
