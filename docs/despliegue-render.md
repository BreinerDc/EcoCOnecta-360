# Publicar EcoConecta 360 en Render Free

El Blueprint de la raíz publica dos servicios en un workspace Hobby. FastAPI usa la base existente de Neon en la rama `production` del proyecto `divine-band-84780059`. El sitio estático compila `frontend/`, donde el panel, el inicio de sesión y los resultados diarios llaman a FastAPI. La compilación npm de la raíz corresponde a la demostración.

| Servicio | Qué ejecuta Render |
|---|---|
| `ecoconecta-api` | Python 3.12.16, instancia Free en Ohio, cerca de Neon en `us-east-2`. Instala `requirements.txt`, inicia `uvicorn backend.main:app --host 0.0.0.0 --port "$PORT"` y comprueba `/health`. |
| `ecoconecta-web` | Static Site. Desde `frontend/` ejecuta `npm ci --include=dev && npm run build`, publica `dist/` y reescribe las rutas de React a `/index.html`. |

## 1. Subir a GitHub privado

El remoto `origin` de este checkout, `emmapadiila/ecoreciclar`, es público. En GitHub abre **New repository**, crea `ecoconecta360-render` en tu cuenta, marca **Private** y déjalo vacío. Copia su URL SSH de **Code → SSH**. Estos comandos conservan el remoto actual y funcionan con Git y una clave SSH autorizada en la cuenta.

```sh
cd /home/yuno/Hackaton
git status --short --branch
git check-ignore .env .env.local .neon frontend/.env.production.local .aws/credentials .pgpass
git add -- .gitignore README.md docs/despliegue-render.md render.yaml \
  backend/db.py database/migrations/env.py neon.ts package.json package-lock.json \
  scripts/create_test_db.py scripts/provision_runtime.py scripts/seed.py scripts/set_password.py \
  tests/conftest.py tests/test_database_url.py
git diff --cached --check
git diff --cached --name-only
git commit -m "Prepara EcoConecta 360 para Render Free con Neon"
printf 'Pega la URL SSH del nuevo repositorio privado: '
read -r repo_privado
git remote add render-private "$repo_privado"
git remote get-url render-private
git push -u render-private main
```

En GitHub comprueba la etiqueta **Private**, el archivo `render.yaml` en `main` y la ausencia de `.env.local`. La opción `-u` vincula la rama local `main` con `render-private/main`. Para futuras actualizaciones puedes indicar el destino explícitamente con `git push render-private main`.

## 2. Preparar las variables

Introduce los secretos exclusivamente en **Environment** del Web Service. La copia local protegida de esta instalación es `.env.local`.

| Variable | Dónde y cuándo | Valor que debes proporcionar |
|---|---|---|
| `DATABASE_URL` | API, primer despliegue | URL **pooled** de Neon con el usuario y la contraseña de `ecoconecta_app` y los parámetros TLS originales. La URL que descarga la CLI local usa el propietario. Usa la URL efectiva del runtime descrita abajo. |
| `DB_PANEL_PASSWORD` | API, primer despliegue | Contraseña actual del rol `ecoconecta_panel`. El Blueprint ya define `DB_PANEL_USER`. |
| `AUTH_SECRET` | API, primer despliegue | Secreto JWT existente, de al menos 32 caracteres. Consérvalo entre despliegues. |
| `CORS_ORIGINS` | API, cuando exista la URL del sitio | Origen HTTPS exacto de **ecoconecta-web**, sin ruta ni barra final. Para varios dominios propios autorizados, sepáralos con comas. |

En esta máquina Linux puedes copiar la URL efectiva de la API directamente al portapapeles. El comando comprueba el rol y el endpoint y conserva el escape de la contraseña y los parámetros TLS. Pégala en Render y limpia el portapapeles con `wl-copy --clear`.

```sh
.venv/bin/python -c 'from backend.db import engine; import sys; u=engine().url; assert u.username=="ecoconecta_app" and "-pooler." in u.host; sys.stdout.write(u.render_as_string(hide_password=False))' | wl-copy
```

Render suministra `PORT`. El Blueprint entrega al compilador del sitio únicamente la dirección pública de la API como `VITE_API_URL`, mediante `RENDER_EXTERNAL_URL` del Web Service. Las rutas de FastAPI parten de la raíz de esa URL. El prefijo `/api` corresponde al proxy local de Vite/Nginx. Las variables `VITE_*` quedan visibles en el navegador.

## 3. Publicar los servicios

1. En Render usa un workspace **Hobby**. Para mantener coste cero incluso al superar cuotas, usa un workspace sin método de pago. Verifica también el plan **Free** de la organización de Neon. [Condiciones y cuotas de Render Free](https://render.com/docs/free)
2. En **New → Blueprint**, conecta GitHub y concede a la aplicación de Render acceso al nuevo repositorio privado. Selecciona `main` y el archivo `render.yaml` en la raíz. [Configurar un Blueprint](https://render.com/docs/infrastructure-as-code)
3. En la vista previa comprueba **un Web Service Free** y **un Static Site**. Introduce las tres variables del primer despliegue y pulsa **Deploy Blueprint**. El esquema ya existe. La compilación y el arranque consultan únicamente la configuración necesaria y no ejecutan Alembic, provisión de roles ni seeds. [FastAPI en Render](https://render.com/docs/deploy-fastapi) · [Sitios estáticos](https://render.com/docs/static-sites)
4. Cuando estén creados, copia las dos URL reales que muestra Render. En **ecoconecta-api → Environment** añade `CORS_ORIGINS` con el origen del **sitio** y selecciona la opción de guardar y desplegar. Espera a que la API vuelva al estado **Live**. Hasta este paso el navegador bloqueará las lecturas entre orígenes. Si cambia la URL pública de la API, sincroniza el Blueprint y reconstruye el sitio. [Variables y referencias entre servicios](https://render.com/docs/blueprint-spec)
5. Abre `/resultados-diarios` en el sitio y recarga directamente la página. Debes ver un reporte fechado. En **Red** del navegador, la consulta a `/public/resultados-diarios` debe llegar a la API pública y devolver 200. Estas comprobaciones adicionales solo leen datos:

```sh
printf 'URL HTTPS de la API, sin barra final: '; read -r api
printf 'Origen HTTPS del sitio, sin barra final: '; read -r web
curl -fsS "$api/health"
curl -fsS "$api/public/resultados-diarios"
curl -si -X OPTIONS "$api/auth/token" -H "Origin: $web" \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization,content-type'
```

Se espera `{"status":"ok"}`, un reporte JSON y un preflight 200 con `access-control-allow-origin` igual al origen de tu sitio. Un 200 que devuelva HTML en la consulta de resultados indica que está llegando al sitio estático en lugar de FastAPI.

### Reintentar el despliegue tras un fallo de conexión a Neon

En la rama `main` del checkout que ya tiene el remoto privado configurado, sube la corrección:

```sh
cd /home/yuno/Hackaton
git remote get-url render-private
git add -- backend/db.py backend/main.py tests/test_render_connectivity.py docs/despliegue-render.md
git diff --cached --check
git commit -m "Conecta a Neon por IPv4 en Render y limita la espera de salud"
git push render-private main
```

Comprueba en **ecoconecta-api → Events** que el deploy automático utiliza ese commit. Si necesitas iniciarlo manualmente, selecciona **Manual Deploy → Deploy latest commit**. Con la CLI de Render autenticada puedes iniciar y esperar el mismo despliegue desde la terminal:

```sh
render services
printf 'ID srv- de ecoconecta-api: '
read -r api_id
render deploys create "$api_id" --wait --confirm
```

Cuando la API esté **Live**, usa **Manual sync** en el Blueprint para completar la creación de `ecoconecta-web` si quedó cancelada. Si la primera aplicación del Blueprint falló antes de crear la API, reintenta primero esa sincronización. Verifica las URLs y CORS con los pasos anteriores. [CLI de Render](https://render.com/docs/cli-reference) · [Sincronización del Blueprint](https://render.com/docs/infrastructure-as-code)

Para el endpoint pooled de Neon, FastAPI usa la marca de plataforma `RENDER=true`. En cada conexión física nueva obtiene los registros A y pasa sus direcciones a psycopg junto al hostname original para TLS/SNI. El límite predeterminado de conexión es de 3 segundos **por dirección**. La sonda comparte una consulta en curso y espera hasta 4 segundos: devuelve 200 si obtiene `1` de PostgreSQL y 503 si falla o vence el plazo. Render exige una respuesta satisfactoria dentro de 5 segundos. [Psycopg](https://www.psycopg.org/psycopg3/docs/basic/usage.html) · [Parámetros de libpq](https://www.postgresql.org/docs/current/libpq-connect.html) · [SNI en Neon](https://neon.com/docs/connect/connection-errors) · [Health checks de Render](https://render.com/docs/health-checks)

Si persiste un 503, revisa las líneas `Health PostgreSQL` en los logs del commit desplegado. Un error DNS indica que el proceso no pudo obtener una dirección A. Un timeout puede ocurrir en la conexión, al esperar una conexión libre o durante la consulta. Si hay restricciones IP en Neon, compara sus reglas con **ecoconecta-api → Connect → Outbound**. Un error de autenticación requiere comprobar la contraseña del rol que usa la sonda (`ecoconecta_panel` en este despliegue). Conserva el hostname pooled y los parámetros TLS en la URL. [Salida de red de Render](https://render.com/docs/outbound-ip-addresses)

## Migraciones, datos e integraciones

La aplicación usa SQLAlchemy y psycopg 3 sobre la conexión pooled. La URL directa del propietario, `DATABASE_URL_UNPOOLED`, se conserva **solo en el entorno administrativo local** para Alembic, junto con la URL pooled del mismo propietario y base. Para comparar esquema y código, ejecuta `.venv/bin/alembic current` y `.venv/bin/alembic heads`. La revisión verificada es `0009`. Para una futura revisión, ensaya primero sobre una base aislada y ejecuta `.venv/bin/alembic upgrade head` desde el entorno administrativo solo cuando el cambio esté aprobado. [Disponibilidad de comandos previos al despliegue](https://render.com/docs/blueprint-spec)

La consulta de producción del 30 de noviembre de 2026 encontró cero usuarios, solicitudes, colectivos y materiales. El repositorio contiene datos ficticios en `database/seed_demo.sql`, además de datos de muestra en el estado local de algunas pantallas React. El flujo de Render no carga ninguno en PostgreSQL. Un reporte vacío es válido. El acceso de un coordinador o administrador y las operaciones que requieren catálogo dependen del alta autorizada de cuentas y datos reales.

WhatsApp, OpenWA y el reconocimiento de imágenes son opcionales. Con la configuración inicial, la API arranca sin sus credenciales, el despachador de notificaciones está apagado (`OUTBOX_INTERVALO=0`) y el reconocimiento ofrece continuar por texto. El número público de contacto `VITE_WHATSAPP_NUMBER` es opcional para el sitio.

## Límites del plan gratuito

Render suspende por inactividad el Web Service tras 15 minutos. La primera consulta puede tardar alrededor de un minuto. Las 750 horas mensuales se comparten entre los servicios gratuitos del workspace. También hay cuotas de ancho de banda y compilación, almacenamiento local efímero y posibles suspensiones por tráfico saliente alto, incluida la conexión a una base externa. El sitio estático puede seguir cargando mientras la API despierta. Render recomienda Free para pilotos y demostraciones. [Límites del plan Free](https://render.com/docs/free)
