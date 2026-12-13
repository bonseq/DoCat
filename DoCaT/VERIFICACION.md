# Verificación de la primera implementación

Fecha: 13 de diciembre de 2026. Entorno: Python 3.12.3, Linux.

| Comprobación ejecutada | Resultado |
| --- | --- |
| `python -m pytest -q` | 78 casos aprobados |
| Contraseñas y tokens en base | Argon2id para contraseñas; hash SHA-256 para tokens opacos y códigos aleatorios |
| Acceso de un dueño a mascotas ajenas | GET, PATCH, DELETE y PDF responden 404 |
| Recursos privados sin sesión | 401 |
| Credenciales erróneas y tokens vencidos o revocados | Rechazados |
| Datos inválidos | 400, sin cambios parciales |
| Contactos alternativos | Ambos campos juntos; eliminación conjunta permitida |
| Activación con código erróneo | Sin cambios en la asociación ni consumo del código |
| Activaciones simultáneas | Una gana; la otra recibe 409 |
| Chapita ya asociada o revocada | No puede activarse otra vez |
| Segunda chapita para una mascota | Conflicto 409; el segundo código no se consume |
| Perfil público | Sin email de acceso, id de dueño, contraseñas, tokens ni códigos |
| Texto HTML proporcionado por el usuario | Se muestra escapado en el perfil |
| Límites de intentos | 429 con Retry-After; no se evaden cambiando X-Forwarded-For |
| Reinicio de la aplicación | Conserva sesiones, mascotas, asociaciones y límites |
| `scripts/check_http.py` | Arranque con run.sh, HTTP y reinicio de procesos reales aprobados |
| `scripts/check_browser.py` | Login, activación, edición, descarga PDF, logout, registro y creación aprobados |
| Perfil a 390 px de ancho | Sin desbordamiento horizontal en el recorrido de demostración |
| Enlaces de contacto | WhatsApp y llamada generados; no se enviaron mensajes ni se hicieron llamadas |
| Ficha PDF | Imagen y datos actuales; sin secretos; texto extraíble e inspección visual |
| PDF con notas largas | Renderizado sin recortes ni solapamientos |
| Aprovisionamiento repetido | Idempotente; no sobrescribe credenciales ni reactiva códigos consumidos |
| `pip check` | Sin dependencias rotas |
| `node --check assets/app.js` y `bash -n run.sh` | Sin errores de sintaxis |
| Enlaces de los README | Destinos locales existentes |

Las pruebas HTTP y de navegador arrancan procesos locales y usan bases temporales.
Cierran el servidor al terminar. Sus capturas y PDFs quedan en `output/`, ignorado
por Git. Las pruebas unitarias no necesitan la base de datos del proyecto.

Un aviso de Starlette informa que su adaptador httpx de pruebas está deprecado.
Las versiones fijadas lo soportan y las pruebas pasan; queda registrado para una
futura actualización de dependencias.

## Límites de lo comprobado

No se probó una chapita física, el acceso desde otro dispositivo, un despliegue ni
la carga con usuarios reales. No se midió una mejora de 10x ni se certificó un tiempo
de carga. Falta revisar con el estudiante las decisiones del MVP y preparar el
documento breve de entrega. No se realizaron operaciones de staging, commits ni
publicación en GitHub durante esta implementación.

## Actualización de frontend en inglés

Se incorporó el logo original proporcionado, los colores verde `#1B493C` y coral
`#FD6D48`, y Nunito Sans local con licencia OFL. La portada, cuenta, formularios,
activación, perfiles públicos, mensajes, ficha PDF y texto de contacto están en inglés.
Los datos introducidos por usuarios se conservan en su idioma original.

La suite mantiene 78 pruebas aprobadas después de actualizar las expectativas de
idioma. El recorrido del navegador también comprueba errores de credenciales y de
código, confirmación de eliminación, cancelación, Escape, registro y vistas de
390 px de ancho. Se guardaron e inspeccionaron capturas de portada, panel, editor y
perfil público en `output/browser-check/`. Se renderizó y revisó la ficha PDF en inglés.
No se ejecutaron git add, commits ni operaciones de publicación.
