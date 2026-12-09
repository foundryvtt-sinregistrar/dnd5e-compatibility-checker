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
## Ejecución automática

GitHub Actions guarda una solicitud con la build de Foundry, el tag y el commit de D&D5e y los tags y commits de los módulos auditados. Cada combinación queda en `reports/qa-requests/` con una huella estable. El equipo Windows conserva y consume las solicitudes pendientes al volver a estar disponible.

La tarea local arranca un contenedor desechable en `127.0.0.1:33711`. Copia el mundo limpio y las dependencias de QA. Instala D&D5e y los módulos desde sus assets públicos, coteja el SHA-256 cuando GitHub lo proporciona y comprueba los manifiestos contra la auditoría. Edge ejecuta 20 casos para los 15 módulos actuales. Incluyen el guardado de la hoja `patrol.patrolArea` y la importación de documentos de ocho compendios traducidos. Estos últimos comprueban el nombre en el índice y en la ficha importada, y ejercitan actividades, ataques o tiradas cuando corresponde. Los documentos de prueba se eliminan al terminar.

Las pruebas de traducción requieren las copias autorizadas de Player’s Handbook, Dungeon Master’s Guide, Monster Manual, Phandelver and Below, Tasha’s Cauldron of Everything y Tomb of Annihilation en `Data/modules` de la plantilla QA. Los compendios fuente y sus recursos se conservan en el equipo local. Si falta uno de los compendios licenciados nuevos, el caso correspondiente queda bloqueado y la tarea lo reintenta. Los [casos de traducción](translation-cases.json) identifican el pack, el documento y el resultado esperado.

El caso de Trasposición Benigna exige que la etiqueta visible en la pestaña Actividades sea «Usar» desde la versión 1.14.2 del traductor de Escuelas de Mago. El caso comprueba el consumo y la recuperación del uso también con las versiones anteriores.

Cada informe enlaza a su auditoría estática y conserva la solicitud exacta, el detalle de los casos y la procedencia de los ZIP. Un prerrequisito pendiente se reintenta cada quince minutos y solo se publica de nuevo cuando cambia el bloqueo o termina el ciclo.

Al publicarse en `main` una ejecución completada con algún fallo en juego, GitHub abre un Issue por huella de QA y lo enlaza al informe en ambos sentidos. La repetición conserva el mismo Issue aunque esté cerrado. Los bloqueos y fallos de instalación o limpieza quedan registrados en el informe. El workflow **Avisos de regresión funcional de QA** permite repetir manualmente la publicación.

El mismo workflow cierra el Issue como completado cuando una ejecución posterior aprueba todos los casos que motivaron el aviso y verifica los ZIP de la nueva combinación. Debe avanzar alguna versión de Foundry, D&D5e o de los módulos del ciclo y se deben conservar o actualizar las demás. El Issue conserva el enlace a la regresión y recibe el enlace al informe de recuperación, que también referencia al Issue.

Si un caso recuperado vuelve a fallar en una combinación posterior con los ZIP verificados, el workflow reabre el mismo Issue y lo enlaza al nuevo informe. Las repeticiones conservan el historial de fallos y recuperaciones. Los casos que reaparecen deben pasar de nuevo para que el Issue vuelva a cerrarse.

### Instalación local en Windows

Usa Docker Desktop, Edge, Node.js, Python 3.12 o posterior y una cuenta de Windows con acceso de escritura SSH al repositorio. La tarea corre con esa cuenta mientras su sesión esté iniciada, incluso si está bloqueada. Antes de registrar la tarea, ejecuta `npm ci --prefix qa --ignore-scripts`.

Guarda un JSON local fuera del repositorio y pásalo a `qa/schedule.ps1 -Config`. Sus campos son:

| Campo | Valor |
|---|---|
| `templateData` | Carpeta `data` de la instancia dedicada y detenida con la licencia aceptada, el mundo de QA y sus dependencias. |
| `hostname` | Hostname del contenedor de esa instancia. Se obtiene con `docker inspect --format '{{.Config.Hostname}}' <contenedor>`. |
| `foundryCache` | Caché local con los ZIP autorizados `foundryvtt-<build>.zip`. |
| `port` | Puerto libre para QA. La configuración actual utiliza 33711. |
| `node` | Ruta absoluta a `node.exe`. |
| `workRoot` | Carpeta privada para archivos transitorios, caché de releases y `worker.log`. |
| `downloadEnvFile` | Ruta opcional al archivo privado de Docker Compose con `FOUNDRY_USERNAME` y `FOUNDRY_PASSWORD`. Cuando falta el ZIP autorizado se entregan esos dos valores al contenedor descargador mediante un fichero temporal. |

Si una build requiere renovar la aceptación de la licencia, acéptala en la instancia QA dedicada y actualiza la plantilla local antes del siguiente intento. Puedes iniciar un paso del worker con `Start-ScheduledTask -TaskName FoundryQA-Compatibility`.

Para verificar la automatización sin publicar, ejecuta `python qa/run-cycle.py --config <config> --local-reports <copia-de-reports>`. La copia debe incluir las solicitudes y los informes estáticos. Si quieres repetir una combinación ya completada, retira de la copia los dos archivos de su informe automático (`*-auto-*.json` y `*-auto-*.md`).
