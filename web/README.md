# TAR L1MB · versión web

Versión alojada del visor y dashboard TAR. Consulta pública de cartografía, elementos CAD, metadatos, línea base e informes. Los PDF y el Excel del inventario se sirven desde R2; los dibujos CAD disponen de una vista 2D en coordenadas nativas, independiente de la capa territorial. Los originales CAD permanecen en la instalación local.

El servidor Cloudflare Worker usa D1 para conservar avances, revisiones y metadatos de anexos, y R2 para los archivos. La fecha de corte inicial es 2026-08-31. Se conservan los controles de cantidades, fechas, versión por actividad, idempotencia y hash de la fuente Excel.

El botón «Pantalla completa» de la cabecera amplía todo el aplicativo; se puede salir con el mismo botón o Esc. Cada avance admite campos separados de Compromisos y Bloqueantes (hasta 4.000 caracteres cada uno), conservados en la cola offline, sincronización, historial e informes al corte. Los registros anteriores siguen siendo compatibles.

Los tipos admitidos son Acumulativo (total ejecutado), Parcial (incremento) y Restante versus diseñado (ejecutado = diseño − restante). Totalizado no es válido. El historial conserva tipo, cantidad reportada, diseño, ejecutado, restante y variación. Los informes permiten agrupar y filtrar por tipo de red, sección, UE y WorkFront.

Los anexos se guardan en IndexedDB junto con la captura offline. Al sincronizar se valida SHA-256, titular y registro antes de vincularlos: hasta 10 archivos, 20 MB por archivo y 50 MB por captura. Los anexos de registros sincronizados son consultables públicamente. Respaldar D1 y R2 conjuntamente. No se incluyen los registros ni anexos operativos en Git.

PDF, Excel, texto e imágenes se visualizan dentro del aplicativo. Excel tiene selección de hoja y paginación; no recalcula fórmulas. CAD utiliza escenas derivadas del inventario; un DWG nuevo adjunto requiere conversión antes de tener vista gráfica. No se infiere georreferenciación a partir del nombre de un archivo.

La escritura requiere identidad proporcionada por Sites y un correo incluido en el secreto `TAR_EDITOR_EMAILS` (lista separada por comas). La consulta no requiere iniciar sesión. No se acepta un responsable declarado como sustituto de la identidad autenticada. Las capturas offline permanecen en IndexedDB hasta poder sincronizar con la cuenta autorizada. El navegador local y el dominio público tienen almacenes distintos; las colas locales no se migran automáticamente.

`node build.mjs` produce `dist/server/index.js` y `dist/client`. Las migraciones de esquema se encuentran en `drizzle/`; Sites las aplica durante el despliegue. `node --test worker.test.mjs` verifica autorización, validación, idempotencia y conflictos concurrentes con una base temporal en memoria.

`node preview.mjs` sirve una vista local en el puerto 8798. Esa vista usa una base temporal, elimina cabeceras de identidad del navegador y no simula una sesión real autorizada.

El registro alojado es independiente de `progress.sqlite3` de la versión local. La migración inicial conserva la misma línea base y no contiene avances operativos adicionales. No se publican configuraciones locales ni credenciales.
