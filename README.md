<p align="center">
  <img src="DoCaT/assets/docat-banner.svg" alt="DoCaT by Bongustec — Una chapita. Un perfil. Un camino de regreso." width="100%" />
</p>

<p align="center">
  <strong>Identificación digital para mascotas, pensada para el momento en que más importa.</strong>
  <br />
  Una chapita NFC conecta a quien encuentra una mascota con su información de rescate y sus contactos.
</p>

<p align="center">
  <a href="#la-idea">La idea</a> ·
  <a href="#el-recorrido">Cómo funcionará</a> ·
  <a href="#el-mvp">El MVP</a> ·
  <a href="#el-capstone">El capstone</a> ·
  <a href="DoCaT/ERS_DoCaT_Capstone.txt">Leer la ERS</a>
</p>

---

> **Estado: diseño del proyecto.** Este repositorio contiene la especificación y el plan de DoCaT. La aplicación todavía no está implementada: las funcionalidades, tecnologías y recorridos que se describen a continuación son el alcance propuesto.

## La idea

Una mascota perdida no puede explicar quién es, qué necesita ni cómo encontrar a su familia.

Las chapitas tradicionales tienen espacio limitado y, si cambia el teléfono, hay que actualizar la identificación física. **DoCaT propone separar la chapita de la información:** el NFC guarda un enlace estable y el dueño mantiene los datos desde su cuenta.

Al abrir ese enlace, la persona que encuentra la mascota podrá consultar un perfil sencillo, pensado para el teléfono, y acceder a los medios de contacto elegidos por el dueño.

**El objetivo:** reducir el tiempo y los pasos necesarios para identificar a una mascota y contactar a su familia. La mejora «10x» es una hipótesis del proyecto; todavía no se ha medido.

## El recorrido

```mermaid
flowchart LR
    A["Chapita NFC"] --> B["Enlace público"]
    B --> C["Perfil de la mascota"]
    C --> D["WhatsApp o llamada"]
    E["Dueño autenticado"] --> F["Actualiza los datos"]
    F --> C
```

### Para quien encuentra una mascota

**Abrir → identificar → contactar.** Sin crear una cuenta ni iniciar sesión.

El perfil público previsto reunirá:

- **Identidad:** nombre y foto de la mascota.
- **Cuidados:** notas médicas, dieta y comportamiento que el dueño decida publicar.
- **Ubicación aproximada:** zona o barrio, sin dirección exacta.
- **Contacto:** nombre público, teléfono principal y contacto alternativo opcional.
- **Estado:** una indicación visible cuando la mascota esté reportada como perdida.

### Para el dueño

**Iniciar sesión → gestionar sus mascotas → mantener el perfil actualizado.**

Cada dueño administrará únicamente sus mascotas. Actualizar un teléfono o una nota no requerirá cambiar el enlace grabado en la chapita.

La activación propuesta utilizará un **código privado de un solo uso**, separado de la URL pública. Escanear la chapita permitirá consultar el perfil; no otorgará permisos para editarlo ni apropiarse de ella.

## El MVP

Cinco funcionalidades para construir una primera versión completa y acotada:

| | Funcionalidad | Resultado previsto |
| :---: | --- | --- |
| **01** | **Cuenta del dueño** | Registro e inicio de sesión para acceder a las funciones privadas. |
| **02** | **Gestión de mascotas** | Crear, consultar, editar y eliminar perfiles propios. |
| **03** | **Activación de chapitas** | Asociar una chapita a una mascota propia mediante un código de activación. |
| **04** | **Perfil de rescate** | Consultar información pública, estado y enlaces de contacto desde el teléfono. |
| **05** | **Ficha PDF** | Generar y descargar un reporte de la mascota desde la cuenta del dueño. |

El MVP propone **una mascota por chapita y una chapita activa por mascota**, sin transferencias de titularidad. Para la primera demo se usarán imágenes locales de ejemplo; la carga de fotos se deja para una etapa posterior. Estas decisiones de alcance están documentadas como propuestas en la ERS.

## El capstone

DoCaT se plantea para **Your 10x Solution**, el proyecto integrador del Backend Track de FlyRank. La propuesta combina cuatro conceptos principales y un reemplazo permitido.

| Concepto | Aplicación prevista en DoCaT | Evidencia a construir |
| --- | --- | --- |
| **API HTTP** | Operaciones con validación y códigos de respuesta coherentes. | Endpoints documentados y comprobables desde Swagger. |
| **Base de datos** | Persistencia de cuentas, mascotas y asociaciones con chapitas. | Datos que permanezcan después de reiniciar el servidor. |
| **Autenticación** | Login y autorización sobre los recursos de cada dueño. | Un usuario no puede administrar mascotas ajenas. |
| **Reportes PDF** | Ficha descargable generada por la aplicación. | Un PDF válido con los datos actuales de la mascota. |
| **Pruebas automatizadas** · reemplazo | Casos de permisos, activación, validación y persistencia. | Una suite determinista ejecutable con un comando. |

**Justificación del reemplazo de caché:** el MVP consulta perfiles pequeños y no tiene un cálculo costoso demostrado que necesite cachearse. Las pruebas de aislamiento entre dueños aportan valor directo a este sistema.

Cuando exista la implementación, esta tabla incorporará la ubicación real de cada concepto en el código. Por ahora es un plan, no una declaración de requisitos cumplidos.

## Diseño técnico propuesto

| Capa | Tecnología prevista | Responsabilidad |
| --- | --- | --- |
| Backend | **Python + FastAPI** | Rutas, validación, autenticación y documentación de la API. |
| Persistencia | **SQLite** | Conservar los datos y las relaciones entre entidades. |
| Interfaz | **HTML + CSS con plantillas** | Perfil público móvil y formularios sencillos para el dueño. |
| Reportes | **ReportLab** | Generar la ficha PDF bajo demanda. |
| Pruebas | **pytest + cliente HTTP** | Verificar reglas y errores con una base de datos temporal. |
| Identificación física | **NFC con una URL** | Abrir el perfil web asociado a la chapita. |

El NFC será el acceso al perfil. **Los datos editables vivirán en la base de datos**, no dentro del chip. La demo del backend también podrá recorrerse abriendo el enlace manualmente, sin disponer de una chapita física.

La elección concreta del mecanismo de sesión o token y de las bibliotecas de autenticación se resolverá al implementar esa etapa.

## Privacidad desde el diseño

Estas son reglas de aceptación que deberán verificarse durante el desarrollo:

- **Consultar es distinto de editar.** El perfil de rescate será público; la gestión y la descarga del PDF requerirán autenticación y titularidad.
- **Un UUID no es un permiso.** Cada operación privada comprobará qué dueño está actuando y a quién pertenece la mascota.
- **Activación separada.** La URL del NFC no contendrá el código privado de activación.
- **Datos públicos explícitos.** El dueño deberá saber qué información verá cualquiera que conozca el enlace. El email de acceso y las credenciales no aparecerán en el perfil.
- **Sin secretos en Git.** Credenciales y claves se configurarán mediante variables de entorno; se excluirán las bases locales y los archivos generados.
- **Demo con datos ficticios.** Las pruebas no necesitarán información personal de terceros.

## Un alcance que podamos terminar

El primer objetivo es resolver el recorrido de identificación y contacto de principio a fin. La fabricación 3D y las características físicas de la chapita pertenecen al emprendimiento, pero quedan fuera de la evaluación del software.

También quedan fuera del MVP: pagos, envíos, aplicación móvil nativa, GPS, seguimiento de escaneos, notificaciones automáticas, integración con IA, recuperación de contraseñas por email y transferencias de chapitas.

Los enlaces de WhatsApp facilitarán el contacto; **DoCaT no enviará mensajes automáticamente**. El perfil también ofrecerá un enlace de llamada.

## Hoja de ruta

- [x] Identificar el problema y recuperar la idea original del emprendimiento.
- [x] Confirmar que cada dueño gestionará sus propias mascotas.
- [x] Preparar una primera ERS adaptada al capstone.
- [ ] Revisar las decisiones propuestas y cerrar el alcance del MVP.
- [ ] Construir un recorrido mínimo: API → lógica → base de datos → respuesta.
- [ ] Añadir cuentas, permisos, activación y perfil público en pasos comprobables.
- [ ] Implementar la ficha PDF y completar las pruebas de aceptación.
- [ ] Documentar la instalación y preparar datos de demostración.
- [ ] Verificar un recorrido de demo de cinco minutos.
- [ ] Preparar el documento de entrega y revisar los requisitos del capstone.

## Ejecución y demostración

**Todavía no hay una aplicación ejecutable ni comandos de instalación.** Se añadirán después de crear y verificar el primer recorrido funcional.

La demo prevista permitirá registrar un dueño, crear una mascota, activar una chapita de prueba, consultar el perfil sin sesión, actualizar el estado y descargar su ficha PDF. También deberá demostrar que una segunda cuenta no puede modificar la mascota de la primera.

El entorno de evaluación usará herramientas gratuitas y no requerirá tarjeta de crédito. Si se prueba el NFC desde un teléfono, el servidor deberá ser accesible desde ese dispositivo; `localhost` en el teléfono no apunta a la computadora de desarrollo.

## Documentación del proyecto

| Documento | Contenido |
| --- | --- |
| [ERS de DoCaT para el capstone](DoCaT/ERS_DoCaT_Capstone.txt) | Requisitos, alcance, decisiones pendientes y pruebas de aceptación propuestas. |
| [Consigna Your 10x Solution](10x%20Solution%20Live%20Capstone.pdf) | Reglas, conceptos, hitos y formato de entrega del programa. |

El documento final **My 10x Solution - Nombre Apellido** se preparará en formato `.md` o `.docx`, con una o dos páginas que expliquen el problema, la solución y cómo ejecutarla. La ERS es el documento de trabajo detallado; no sustituye ese resumen.

---

<p align="center">
  <strong>DoCaT · by Bongustec</strong><br />
  Tecnología para que la información correcta esté a un toque de distancia.
</p>
