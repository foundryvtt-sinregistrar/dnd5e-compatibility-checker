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

Guarda ambos archivos en `reports/` con el nombre base `qa-foundry-CORE-dnd5e-SISTEMA-AAAA-MM-DD`. La sección **QA funcional** del informe de compatibilidad enlaza las ejecuciones de la misma combinación de Foundry y D&D5e. Los recuentos cubren los casos funcionales y el JSON conserva también la comprobación de entorno y la limpieza.
