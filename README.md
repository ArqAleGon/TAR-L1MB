# TAR · L1MB

Aplicativo independiente del mockup del Gemelo Digital de Metro. Visor documental sobre la base catastral del corredor de Bogotá y dashboard de seguimiento de redes de la Primera Línea del Metro.

## Aplicativo publicado

**[Abrir TAR L1MB en la web](https://tar-l1mb.alegon.chatgpt.site/#seguimiento)** · [Visor territorial](https://tar-l1mb.alegon.chatgpt.site/#fase-i).

La consulta pública no requiere iniciar sesión ni mantener encendido el servidor local. La versión alojada conserva avances y revisiones en una base compartida D1; sincronizar capturas requiere iniciar sesión con una cuenta autorizada. El código de esta versión está en `web/`. La línea base mantiene el corte del **31 de agosto de 2026**. Los PDF, CAD y Excel originales siguen en la carpeta local; la web incluye la geometría extraída, los metadatos y los datos del dashboard.

Las instrucciones siguientes corresponden a la instalación local. Sus registros y las colas de cada navegador son independientes de la versión web.

## Funciones

- **FASE I:** visor de elementos CAD sobre catastro, metadatos al pasar el mouse y ficha al seleccionar; inventario documental, PDF con páginas y zoom, descarga de originales y relaciones documentadas con UE.
- **FASE II y Seguimiento:** dashboard ejecutivo con indicadores ponderados, evolución por cortes disponibles, mapa por UE, comparativos, distribución de estados, ranking de pendientes y alertas. Los gráficos filtran la selección; se puede combinar fecha, categoría de red, sección, UE y estado.
- **Gestión de avances:** formulario desplegable online/offline, cola persistente, historial y generación de informes HTML imprimibles a PDF para la selección y fecha consultadas. El detalle de actividades conserva la fila de origen del Excel.

La línea base tiene corte **31 de agosto de 2026**, indicado por el usuario. El archivo Excel no contenía una fecha de corte explícita.

## Iniciar

Requiere Python 3.10 o superior y un navegador Chromium moderno. La aplicación y el servidor no requieren dependencias externas para ejecutarse; `openpyxl` solo es necesario para regenerar el inventario.

```powershell
python -m pip install -r requirements.txt
Copy-Item config.example.json config.local.json
# Editar sourceRoot con la carpeta original OTI-SGR del equipo.
python server.py
```

Abrir **http://127.0.0.1:8794/#fase-ii**. También se puede ejecutar `Iniciar TAR.cmd`. Sin configurar originales, el dashboard y el mapa funcionan con los datos de consulta incluidos; abrir originales requiere la carpeta local. El servidor escucha exclusivamente en loopback.

## Online y offline

El modo online conecta con el servidor TAR local. La vista se actualiza cada cinco segundos. La captura offline se guarda en IndexedDB, sobrevive a una recarga después de la primera instalación del Service Worker y se sincroniza al recuperar la conexión. El aplicativo debe haberse abierto con conexión al menos una vez.

Se registra **longitud ejecutada acumulada**, con fecha, responsable, evidencia y observación. La cola evita duplicados por identificador de evento; el servidor exige la versión vigente de la actividad y el hash de la línea base. Los conflictos se conservan para revisión explícita. No se aceptan metros negativos, fechas futuras o anteriores al corte inicial, ni cantidades en actividades sin diseño positivo. Las reducciones y sobrecantidades requieren justificación.

En la instalación local, el responsable es declarado, sin autenticación multiusuario. La versión web publicada arriba incorpora HTTPS, autenticación y una base compartida; el repositorio de GitHub conserva ambas versiones. GitHub Pages por sí solo no ejecuta Python ni SQLite.

Los PDF, CAD y Excel originales permanecen en la carpeta fuente. El Service Worker almacena el aplicativo, cartografía y datos tabulares de consulta; no descarga todos los documentos originales para uso offline.

## Indicadores e informes

El avance ejecutivo se calcula como suma de longitud ejecutada / suma de longitud de diseño de las filas con cantidad positiva. No se promedian porcentajes. Se muestran diferencias entre porcentajes fuente y cantidades. No se deduce una curva programada inexistente.

La fecha de corte incluye la última actualización efectiva de cada actividad hasta esa fecha; los registros posteriores no alteran cortes anteriores. Los informes excluyen capturas pendientes de sincronizar y las identifican como tales. Antes del 31/08/2026 no se reconstruye avance sin evidencia. Los estados calculados no equivalen a aceptación contractual.

**Descargar informe** genera HTML autónomo. **Informe PDF / imprimir** abre la versión ejecutiva y permite guardar como PDF mediante el navegador. Los filtros y la revisión sincronizada quedan documentados en el informe.

## Fuentes, cobertura y límites

- 257 documentos principales: 129 PDF, 120 DWG, 4 DXF, 2 RAR, 1 Excel y 1 SHP. Otros 62 archivos auxiliares permanecen en el inventario exportable.
- 80 polígonos del shapefile y 78 códigos UE distintos; se conservan ambos registros de UE-196 y UE-238, atributos y número de registro.
- 541 actividades: 489 vinculadas por código exacto a una UE; 52 con referencias compuestas pendientes de validación (`248_A`, `248_B`, `260_A`, `260_B`, `281-280`, `290-289`).
- Base catastral y trazado L1MB reutilizados del módulo Predial, sin dependencia del aplicativo original. Imagen catastral limitada al corredor, sin fecha de actualización declarada; fuera del recuadro no hay cobertura de esta copia.
- Polígonos UE en WGS84 según PRJ. La zona de consulta corresponde a esas UE; no se infiere un perímetro contractual adicional.
- PDF y CAD no se georreferencian a partir de sus nombres. Una relación manual con una UE exige evidencia y no transforma el plano.
- Las capas derivadas de CAD conservan archivo, handle, capa, tipo de entidad, recorrido de bloques, extremos originales, cotas Z y referencia espacial. La ficha distingue CRS declarado en notas de CRS inferido por dominio de coordenadas. Las referencias inferidas requieren confirmación y se pueden ocultar. Las cotas Z no se presentan como profundidad de red.
- La entrega incluye 122 de 124 archivos CAD procesados y 1.694.881 curvas de consulta. Dos archivos permanecen pendientes de lectura individual; la lista exacta se consulta en «Cobertura de elementos CAD». Estos conteos son geometrías documentales, no activos únicos: diferentes planos y versiones pueden representar una misma red.
- La conversión representa curvas en planta; arcos y otras curvas se discretizan. Se documentan tipos omitidos, referencias externas, entidades fuera del dominio y archivos pendientes en `dist/data/element-catalog.json`. No representa el 100 % de la semántica de AutoCAD/Civil 3D.
- Un CAD del mismo grupo puede mostrarse como contexto de un PDF, con su archivo identificado; no constituye una equivalencia de versión ni georreferencia del PDF. DWG y DXF originales siguen disponibles para abrir en software CAD. RAR se descarga sin indexar contenido interno.

## Persistencia y mantenimiento

`progress.sqlite3` conserva eventos de avance y configuración; `local-state.json` conserva revisiones documentales. Ambos, las configuraciones locales y los originales quedan excluidos del repositorio. Respaldar estos archivos antes de migrar la aplicación. Las capturas offline se respaldan desde la bandeja del navegador.

`build.py` lee originales sin modificarlos. Para reconstruir, configurar `mapBaseFolder` con `predial-map-base.json.gz`, `predial-cadastre.webp`, `assets/logo-metro.jpg` y `assets/fonts/gotham-htf-regular.otf`. No es necesario para ejecutar la versión incluida. Una línea base que ya tenga registros operativos exige migración explícita si cambia el Excel.

```powershell
python test_progress.py
node --test test-metrics.mjs
```

PDF.js se distribuye con su licencia Apache-2.0 en `dist/vendor/LICENSE.pdfjs`. Los logotipos, fuentes y cartografía conservan sus derechos y procedencia; la visibilidad pública del repositorio no constituye una licencia general sobre esos recursos.
