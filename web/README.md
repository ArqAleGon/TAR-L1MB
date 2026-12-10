# TAR L1MB · versión web

Versión alojada del visor y dashboard TAR. Consulta pública de cartografía, elementos CAD, metadatos, línea base e informes. Los originales permanecen en la instalación local.

El servidor Cloudflare Worker usa D1 para conservar avances y revisiones. La fecha de corte inicial es 2026-08-31. Se conservan los controles de cantidades, fechas, versión por actividad, idempotencia y hash de la fuente Excel.

La escritura requiere identidad proporcionada por Sites y un correo incluido en el secreto `TAR_EDITOR_EMAILS` (lista separada por comas). La consulta no requiere iniciar sesión. No se acepta un responsable declarado como sustituto de la identidad autenticada. Las capturas offline permanecen en IndexedDB hasta poder sincronizar con la cuenta autorizada. El navegador local y el dominio público tienen almacenes distintos; las colas locales no se migran automáticamente.

`node build.mjs` produce `dist/server/index.js` y `dist/client`. Las migraciones de esquema se encuentran en `drizzle/`; Sites las aplica durante el despliegue. `node --test worker.test.mjs` verifica autorización, validación, idempotencia y conflictos concurrentes con una base temporal en memoria.

`node preview.mjs` sirve una vista local en el puerto 8798. Esa vista usa una base temporal, elimina cabeceras de identidad del navegador y no simula una sesión real autorizada.

El registro alojado es independiente de `progress.sqlite3` de la versión local. La migración inicial conserva la misma línea base y no contiene avances operativos adicionales. No se publican configuraciones locales ni credenciales.
