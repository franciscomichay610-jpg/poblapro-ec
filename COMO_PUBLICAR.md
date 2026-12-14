# Publicar PoblaPro EC con un link público (gratis, sin que nadie cree cuenta)

Esta carpeta `web/` es la app completa: Python corre dentro del navegador, así que no hace falta
servidor. Al publicarla en GitHub Pages queda un link como `https://TU-USUARIO.github.io/poblapro-ec/`
que **cualquiera abre sin crear cuenta**, en PC o celular, y que se puede **instalar como app**.

Solo tú necesitas una cuenta de GitHub (gratis), una vez, para subir los archivos.

## 1. Subir la app (una sola vez, unos 10 minutos)

1. Entra a https://github.com y crea una cuenta (o inicia sesión).
2. Arriba a la derecha: **+ → New repository**.
   - Nombre: `poblapro-ec`
   - Marca **Public**
   - Pulsa **Create repository**.
3. En la página del repositorio nuevo pulsa **uploading an existing file**.
4. Abre esta carpeta `web` en el Explorador de Windows, selecciona **todo su contenido**
   (Ctrl+A: `index.html`, `manifest.json`, `app.webmanifest`, `sw.js`, `app.py`, `.nojekyll`
   y las carpetas `core`, `data`, `assets`, `iconos`) y arrástralo a la página de GitHub.
   Espera a que suban y pulsa **Commit changes**.
   - Si `.nojekyll` no aparece (archivo oculto): en el Explorador activa *Vista → Mostrar → Elementos ocultos*.
5. Ve a **Settings → Pages**. En *Source* elige **Deploy from a branch**, rama **main**, carpeta **/ (root)**
   y pulsa **Save**.
6. En 1–2 minutos aparece arriba el link: `https://TU-USUARIO.github.io/poblapro-ec/`
   Ese es el link para compartir. Nadie necesita cuenta para abrirlo.

## 2. Instalarla en el celular como app

Con el link abierto en el celular:

- **Android (Chrome):** menú **⋮ → Instalar aplicación** (o *Agregar a la pantalla principal*).
- **iPhone (Safari):** botón **Compartir → Agregar a inicio**.

Queda un ícono de PoblaPro EC y se abre a pantalla completa, como cualquier app.

## 3. (Opcional) Un archivo APK para descargar en Android

1. Entra a https://www.pwabuilder.com, pega tu link de GitHub Pages y pulsa **Start**.
2. Pulsa **Package for stores → Android → Generate**. Descarga el .zip y saca el archivo `.apk`.
3. Súbelo a tu repositorio (Add file → Upload files). Su link de descarga queda así:
   `https://TU-USUARIO.github.io/poblapro-ec/NOMBRE.apk`
   - Al instalarlo, Android pide permitir "orígenes desconocidos": es normal fuera de la Play Store.
   - Para publicarla en la Play Store hace falta una cuenta de desarrollador de Google (25 USD, un solo pago).

## Para tener en cuenta

- La primera vez que se abre tarda 1–2 minutos (descarga Python, unos 30–40 MB: mejor con Wi-Fi).
  Las siguientes veces es más rápido.
- Necesita internet para abrir. Los cálculos se hacen en el equipo de cada persona; nada se guarda en un servidor.
- En celulares de gama baja puede ir lento. En PC funciona igual que la versión de escritorio.

## Actualizar después de cambiar el código

1. En la carpeta del proyecto ejecuta `empaquetado\armar_web.ps1` (copia el código nuevo a `web/`).
2. En GitHub, vuelve a subir los archivos cambiados (Add file → Upload files) y pulsa **Commit changes**.
3. Si cambias `sw.js`, sube el número de `APP` (por ejemplo `poblapro-app-v3`). No hace falta
   tocar `LIBS`: Python y las librerías que ya guardaron los usuarios siguen sirviendo.

## Qué guarda la app en cada dispositivo

Después de la primera visita, la app guarda en el propio celular o PC sus archivos, Python y
las librerías (pandas, plotly, openpyxl…). Las siguientes veces no se descarga nada de eso;
solo falta que Python arranque (unos 10–20 segundos).

## Probarla en tu PC sin publicar

```
build_env\Scripts\python.exe -m http.server 8765 --directory web
```
y abre http://127.0.0.1:8765 en el navegador.
