# dnd5e-compatibility-checker

Auditor centralizado de los módulos de `foundryvtt-sinregistrar` para DND5e y Foundry VTT. Contacto: foundryvtt@sinregistrar.es.

## Activación

1. Subir estos archivos a la rama `main` del repositorio existente `foundryvtt-sinregistrar/dnd5e-compatibility-checker`.
2. Habilitar Actions y permitir que el workflow guarde el histórico en la rama por defecto con `contents: write`. Para publicar Issues a petición, habilitar Issues y permitir `issues: write`.
3. La primera consulta genera la línea base automáticamente. Para adelantarla, abrir **Actions → Compatibilidad Foundry y D&D5e → Run workflow**. `force` repite toda la auditoría y `publish_issue` publica o actualiza el Issue de la combinación detectada. Ambas opciones están desactivadas por defecto.

## Cuándo se ejecuta la auditoría

El workflow consulta cada seis horas UTC la última versión estable de [Foundry VTT](https://foundryvtt.com/releases/) y de [D&D5e](https://github.com/foundryvtt/dnd5e/releases/latest), y la publicación más reciente de cada módulo propio en GitHub. Las consultas programadas pueden retrasarse según la disponibilidad de GitHub Actions.

| Cambio detectado | Auditoría |
|---|---|
| Nueva versión estable de Foundry VTT o D&D5e | Todos los módulos publicados contra la combinación detectada. |
| Nuevo tag publicado de un módulo | Solo ese módulo. Se incluyen las versiones preliminares publicadas y se identifican en el informe. |
| Mismos tags y versiones | Consulta de metadatos. La auditoría y la creación de artefactos se omiten, salvo si quedan módulos pendientes de reintento. |

Los pushes a las ramas de los módulos y los borradores de GitHub Releases quedan fuera del disparador. Las ejecuciones programadas registran los informes en Actions y Git. Los Issues de auditoría estática se publican desde la ejecución manual con `publish_issue`. Un fallo funcional en un ciclo de QA completado abre un único Issue enlazado desde su informe.

Cada combinación nueva deja una solicitud de QA funcional. La tarea de Windows la ejecuta con los ZIP publicados en un contenedor local desechable y añade los resultados al informe de compatibilidad. [Instalación y operación del ciclo automático](qa/README.md#ejecución-automática).

## Alcance y estados

| Estado | Significado |
|---|---|
| PASS ESTÁTICO | Pasan las comprobaciones implementadas; no certifica funcionamiento |
| REVISAR | Versiones sin verificar, referencias dudosas o pruebas funcionales pendientes |
| ERROR | JSON, sintaxis, rutas declaradas o rango de versión con errores |
| ERROR DE AUDITORÍA | No se pudo completar el análisis; la release se vuelve a intentar |
| NO APLICA | Sin module.json en la raíz |

Se descubren repositorios públicos no archivados del usuario mediante API paginada. Se excluyen el fork `dnd5e` y este checker. Se audita el commit exacto del tag publicado. No se ejecuta código descargado. Se comprueban todos los JSON (incluidas claves duplicadas), sintaxis JS/MJS con Node, rutas de scripts/estilos/idiomas/packs, rangos Foundry/DND5e y verificación declarada. También se comprueba el rango de Foundry que declara el sistema D&D5e. Se detectan rutas literales `systems/dnd5e/...` ausentes en el tag oficial y claves DND5E usadas en JavaScript que hayan desaparecido respecto a la anterior release auditada. Las referencias dinámicas no están cubiertas.

**No promete detectar todas las roturas de API, hooks, datos o templates.** Las bases LevelDB no se abren, no se validan migraciones ni comportamiento de efectos. Los módulos Babele siempre requieren revisión: validar JSON no comprueba IDs, nombres, mappings ni documentos sin traducir. Para esa fase hacen falta los compendios originales, especialmente los comerciales, y una instalación autorizada de Foundry. No se descargan productos comerciales ni se actualiza `verified`.

## Módulos encontrados el 04/10/2026

- dnd5e-2024-cleric-domains
- dnd5e-2024-wizard-schools
- dnd5e-death-token-effects
- translate-dnd5e-cleric-domains-2024-es
- translate-dnd5e-dm-2024-es
- translate-dnd5e-mm-2024-es
- translate-dnd5e-phandelver-below-es
- translate-dnd5e-phb-2024-es
- translate-dnd5e-sdr2-es
- translate-dnd5e-tashas-cauldron
- translate-dnd5e-tomb-annihilation-es
- translate-dnd5e-wizard-schools-2024-es

## Ejecución local

Python 3.12+, Git y Node 22. Sin dependencias Python adicionales.

```bash
python -m unittest discover -s tests -v
python -X utf8 scripts/check.py
```

`GH_TOKEN` es opcional para lectura pública; evita límites bajos de API sin autenticación. El token de Actions solo se utiliza contra la API de GitHub; las clonaciones son públicas y no reciben credenciales. Repositorios privados no están cubiertos.

La primera ejecución crea el informe para el par estable detectado. En ejecuciones posteriores, `--force` vuelve a auditar todos los módulos publicados. La auditoría trabaja con las versiones que ofrecen las fuentes oficiales y puede ejecutarse desde una máquina sin Foundry instalado.

## Distribución del checker

Ejecuta [Release](https://github.com/foundryvtt-sinregistrar/dnd5e-compatibility-checker/actions/workflows/release.yml) manualmente para probar el commit seleccionado y descargar el ZIP y `SHA256SUMS.txt` desde los artefactos de Actions. El ZIP incluye el código, la configuración, las pruebas y los workflows. Los informes históricos se consultan en el repositorio.

Al subir una etiqueta `v*`, el mismo workflow prepara un borrador a partir del paquete validado. Si GitHub devuelve un error durante la creación o la subida, el workflow consulta el borrador de nuevo y continúa con los adjuntos pendientes.

## Documentación de módulos

Los módulos nuevos se revisan también frente a la [guía documental](DOCUMENTATION.md). El auditor comprueba que incluyan `README.md` y `README.en.md` enlazados entre sí, el manifiesto de la última release y un `CHANGELOG.md` con `[Unreleased]`, versiones entre corchetes y al menos una categoría editorial por versión publicada. Los incumplimientos se informan como **REVISAR** para no confundir una deficiencia documental con un fallo funcional.

## Informes y recuperación

`reports/foundry-CORE-dnd5e-VERSION.md` contiene el resumen acumulado de cada combinación. Su JSON conserva el tag, commit y hallazgos de cada módulo. `reports/state.json` identifica la combinación activa. Los informes históricos `reports/dnd5e-VERSION.*` se conservan. Los artefactos nuevos duran 90 días.

Un `ERROR` de compatibilidad se registra como resultado. Un `ERROR DE AUDITORÍA` deja pendiente ese módulo y el checker local devuelve código 2. Actions guarda el informe parcial y marca como fallo la primera detección del problema. Los reintentos del mismo módulo y tag se registran en el resumen de Actions y solo modifican el informe cuando se obtiene un resultado nuevo. Los fallos de acceso a las fuentes o de guardado del histórico se muestran como fallos del workflow.

`publish_issue` usa un único Issue por combinación. Si la publicación falla, se puede repetir la ejecución manual con esa opción para publicar el informe guardado. Las notificaciones de Actions e Issues se rigen por la configuración personal de GitHub.

Para una comprobación funcional: preparar mundo de prueba y copia de seguridad, instalar versiones exactas de dependencias, activar módulo/Babele, importar compendios y probar fichas, avances, efectos y traducciones. Registrar esa evidencia antes de modificar versiones verified.
