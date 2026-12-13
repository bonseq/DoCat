# DoCaT · Backend y demo local

Primera implementación de la [ERS del capstone](ERS_DoCaT_Capstone.txt).
Incluye API, persistencia SQLite, cuentas con permisos por dueño, activación de
chapitas, una interfaz web mínima y generación de fichas PDF. Está pensada para
desarrollo y demostración local; no está desplegada ni se ha probado el hardware NFC.

## Arrancar

Requisitos: Python 3.12 o superior con pip y venv. Desde esta carpeta:

```bash
bash run.sh
```

El script crea `.venv` si hace falta, instala las dependencias y arranca en
http://127.0.0.1:8000. La primera instalación requiere conexión a internet.
Dejá la terminal abierta y usá `Ctrl+C` para apagar el servidor.

- **Interfaz:** http://localhost:8000/
- **Swagger:** http://localhost:8000/docs
- **Estado:** http://localhost:8000/health

Para otro puerto: `DOCAT_PORT=8001 bash run.sh`.
No se usan servicios pagos ni se solicita tarjeta de crédito.

## Preparar la demo

Después de instalar las dependencias, copiá el ejemplo de configuración:

```bash
cp .env.example .env
```

Editá `.env` y completá `DOCAT_DEMO_PASSWORD` (12 a 128 caracteres) y
`DOCAT_DEMO_ACTIVATION_CODE` (16 a 128 caracteres sin espacios en los extremos).
Usá valores aleatorios, diferentes y exclusivos de la demo. Podés generar cada uno
en tu terminal con:

```bash
.venv/bin/python -c 'import secrets; print(secrets.token_urlsafe(24))'
```

No publiques esos valores ni el archivo `.env`. Luego ejecutá:

```bash
.venv/bin/python -m app.seed demo
```

El comando prepara una cuenta con el email de `.env`, una mascota ficticia llamada
Luna y una chapita pendiente de activar. Imprime el UUID y la ruta pública, pero
no la contraseña ni el código. Puede repetirse: no sobrescribe credenciales ni
reactiva chapitas usadas o revocadas. Si los valores cambian y entran en conflicto
con registros existentes, falla sin reemplazarlos.

Si solo querés probar cuentas y mascotas, podés registrarte directamente en la
interfaz sin ejecutar la demo. Las chapitas se aprovisionan únicamente por comando
local; un usuario de la API no puede crear inventario.

## Recorrido de cinco minutos

Con los datos de demostración ya preparados:

1. Abrí `/` e iniciá sesión con el email y la contraseña configurados en `.env`.
2. Verificá que aparece Luna. Pulsá **Edit**, modificá su zona o sus notas y usá **Save pet**.
3. En **Activate a tag**, elegí Luna, pegá el UUID impreso por el comando y
   usá el código privado de `.env`. La chapita queda vinculada una sola vez.
4. Abrí **View public profile** o `/p/{uuid}` en otra pestaña: no requiere sesión.
   Verificá los enlaces de WhatsApp y llamada sin contactar a personas reales.
5. Volvé a tu cuenta, marcá **Missing** y consultá nuevamente el perfil: cambia
   el estado sin cambiar la dirección de la chapita.
6. Descargá **Pet sheet** desde la cuenta y comprobá que contiene los datos actuales.
7. Cerrá sesión, creá otra cuenta y verificá que no aparecen las mascotas anteriores.

Los datos de rescate serán visibles para cualquiera que conozca el enlace de una
chapita activa. El formulario exige aceptar esto antes de crear una mascota.

## Contrato de la API

| Método | Ruta | Acceso | Éxito |
| --- | --- | --- | --- |
| GET | `/health` | Público | 200 |
| POST | `/api/auth/register` | Público | 201 |
| POST | `/api/auth/login` | Público | 200, token |
| GET | `/api/auth/me` | Sesión válida | 200 |
| POST | `/api/auth/logout` | Sesión válida | 204 |
| GET | `/api/pets` | Sesión; solo propias | 200 |
| POST | `/api/pets` | Sesión válida | 201 |
| GET | `/api/pets/{pet_id}` | Dueño | 200 |
| PATCH | `/api/pets/{pet_id}` | Dueño | 200 |
| DELETE | `/api/pets/{pet_id}` | Dueño | 204 |
| POST | `/api/tags/{public_id}/activate` | Dueño de la mascota | 200 |
| GET | `/api/public/tags/{public_id}` | Público | 200 |
| GET | `/api/pets/{pet_id}/report.pdf` | Dueño | 200, application/pdf |

`/p/{public_id}` es la página pública HTML y `/` contiene los formularios del dueño.

### Autenticación

Login y registro reciben JSON con `email` y `password`. La contraseña admite
12 a 128 caracteres y no se recortan sus espacios. El email se normaliza a minúsculas.
Las contraseñas se guardan con **Argon2id**.

El login devuelve un token opaco aleatorio. En Swagger copiá `access_token`,
pulsá **Authorize** y pegá solo el token. En otros clientes enviá:

```http
Authorization: Bearer <token devuelto por login>
```

La base solo conserva su SHA-256 y su vencimiento. La sesión dura una hora por
defecto, sobrevive a un reinicio y puede revocarse con logout.
El frontend está en inglés y utiliza el logo original, sus colores verde y coral, y Nunito Sans local. Los formularios de mascotas y activación se abren en diálogos; la eliminación pide confirmación. El diseño y los recursos están documentados en [DESIGN.md](DESIGN.md).

La interfaz mantiene el token solo en memoria: recargar la página requiere iniciar
sesión otra vez. No lo escribe en cookies ni localStorage. El token anterior expira
en el servidor aunque se pierda al recargar.

### Crear una mascota

```json
{
  "name": "Luna",
  "contact_name": "Contacto de demostración",
  "phone": "+12025550123",
  "photo": "dog",
  "status": "normal",
  "medical_notes": "Datos ficticios de demostración",
  "behavior_notes": "Acercarse con calma",
  "area": "Barrio de ejemplo",
  "public_consent": true
}
```

Nombre y contacto: 1 a 100 caracteres. Notas: hasta 1000. Zona: hasta 100.
Los teléfonos deben tener formato internacional: `+`, primer dígito distinto de
cero y entre 8 y 15 dígitos en total. Se aceptan `dog` o `cat` como imagen de demo,
y `normal` o `perdido` como estado. No se aceptan rutas de imagen arbitrarias.

`alternate_name` y `alternate_phone` son opcionales; deben enviarse juntos. Para
quitarlos mediante PATCH, enviá ambos como `null`. Los demás campos no admiten null.
PATCH permite cambiar únicamente los campos enviados y rechaza un cuerpo vacío.
No se puede elegir el dueño, el id ni una chapita mediante el cuerpo de la mascota.

### Activar una chapita

POST `/api/tags/{public_id}/activate` recibe:

```json
{
  "pet_id": "UUID de una mascota propia",
  "code": "código privado entregado con la chapita"
}
```

El ejemplo muestra la estructura; reemplazá ambos valores por los de tu demo.
La URL NFC debe apuntar a `/p/{public_id}` y nunca incluir el código.
La asociación y el consumo del código se realizan en una transacción SQLite
`BEGIN IMMEDIATE`, con restricciones de unicidad para evitar activaciones dobles.

Para aprovisionar otra chapita, configurá `DOCAT_TAG_ACTIVATION_CODE` en `.env`
y ejecutá `.venv/bin/python -m app.seed tag`. Opcionalmente, `DOCAT_TAG_UUID`
permite reutilizar un UUID v4 existente sin sobrescribirlo.

### Errores y límites

La API devuelve errores como `{"error": "mensaje"}`:

- **400:** datos inválidos, cuerpo vacío/mal formado, código incorrecto o UUID inválido.
- **401:** falta sesión, credenciales incorrectas, token revocado o vencido.
- **404:** recurso inexistente o mascota ajena. No se confirma la existencia de datos privados ajenos.
- **409:** email ya registrado, chapita usada/revocada o mascota con chapita activa.
- **429:** demasiados intentos; la cabecera `Retry-After` indica segundos de espera.

Los límites persisten en SQLite: registro y login, 10 solicitudes cada 15 minutos
por IP para cada operación; activación, 5 cada 5 minutos por cuenta y 20 por IP.
Cuentan solicitudes válidas que llegan a la operación, incluidas las exitosas.
El servidor de desarrollo no confía en `X-Forwarded-For`; un proxy futuro requiere
configuración explícita de proxies de confianza.

Eliminar una mascota revoca su chapita permanentemente. El enlace deja de mostrar
el perfil y el código anterior no vuelve a habilitarse. La recuperación o transferencia
de chapitas no forma parte de esta versión.

## Pruebas

```bash
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
```

Las pruebas usan bases temporales y un reloj controlado para comprobar vencimientos
sin dormir. Cubren aislamiento entre cuentas, secretos, validación sin escrituras
parciales, PDF, límites persistentes y activación concurrente con un solo ganador.

Última verificación local: **78 pruebas aprobadas**. También se ejecutaron el
recorrido del navegador y la prueba HTTP con reinicio de procesos. Las fichas PDF
normal y con notas largas se renderizaron e inspeccionaron visualmente.
La versión instalada de Starlette emite un aviso de deprecación de su adaptador
httpx para pruebas; no impide ejecutar la batería con las versiones fijadas.

Prueba adicional con HTTP y reinicio de procesos reales:

```bash
.venv/bin/python scripts/check_http.py
```

El script usa puertos y datos temporales, prueba `bash run.sh` y apaga sus procesos.

Para repetir la comprobación opcional de interfaz:

```bash
.venv/bin/python -m pip install playwright
.venv/bin/python -m playwright install chromium
.venv/bin/python scripts/check_browser.py
```

Comprueba formularios, activación, PDF, estado perdido y perfil móvil. Puede usar
`PLAYWRIGHT_EXECUTABLE` para indicar un Chromium ya instalado. Las capturas y PDFs
de estas comprobaciones se guardan en `output/`, excluido de Git.

## Organización

```text
DoCaT/
├── app/
│   ├── main.py          # API, dependencias, errores y páginas
│   ├── schemas.py       # Modelos y validaciones
│   ├── database.py      # Tablas, conexiones y transacciones
│   ├── security.py      # Hashes y límites de solicitudes
│   ├── services.py      # Propiedad de mascotas y activación
│   ├── reporting.py     # Ficha PDF en memoria
│   ├── seed.py          # Demo y aprovisionamiento local
│   └── config.py        # Variables de entorno
├── templates/           # Páginas Jinja2 con escape automático
├── assets/              # CSS, JS, ilustraciones y fuente del PDF
├── tests/               # Suite de aceptación
├── scripts/             # Comprobaciones HTTP y navegador
├── .env.example         # Configuración sin secretos
└── run.sh               # Preparación y arranque
```

SQLite se crea por defecto en `data/docat.db`. La configuración y la demo cargan
`.env`; las variables de entorno ya definidas tienen prioridad. Reiniciar conserva
datos, sesiones y límites. No hay un comando que borre la base automáticamente.

La fuente DejaVu Sans se distribuye con su licencia en `assets/fonts/LICENSE.txt`.
Nunito Sans incluye su licencia OFL en `assets/fonts/NunitoSans-LICENSE.txt`.
El logo proporcionado se conserva sin modificaciones en `assets/docat-logo-original.png`.
Las ilustraciones de perro y gato son recursos de demostración del proyecto.

## Alcance pendiente

Esta base implementa el recorrido local del MVP. Quedan la revisión del diseño
con el dueño del proyecto, la prueba de chapitas físicas y conectividad desde otro
dispositivo, la medición de rendimiento, el resumen de entrega y cualquier despliegue.
No se implementaron pagos, GPS, carga de fotos, transferencias ni recuperación de
contraseñas. El PDF es una ficha de rescate, no un certificado veterinario.

La ayuda de IA se utilizó para construir esta implementación. Antes de entregar
el capstone, el estudiante debe revisar y comprender el código.
