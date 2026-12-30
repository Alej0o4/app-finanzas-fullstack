# Backups de PostgreSQL

Resuelve el bloqueante que estaba en `docs/archive/TODO_resueltos.md` ("script listo, sin programar"): en vez
de un cron de host a hora fija (no sirve si la máquina no está prendida 24/7 — es un
portátil, no un servidor dedicado), el backup se dispara automáticamente **en cada
`docker compose up`**, vía un servicio dedicado de Docker Compose. Como ya corrés ese
comando cada vez que usás la app, nunca quedás a más de una sesión de trabajo sin backup.
Si Docker vuelve a levantar la app solo, al reiniciar la máquina, este servicio no corre.

## Qué hace (`scripts/backup/entrypoint.sh`, servicio `backup` en `docker-compose.yml`)

1. Al levantar `docker compose up`, el servicio `backup` espera a que `postgres` esté
   healthy y corre.
2. Revisa el backup local válido más reciente en `./backups/`. Si tiene menos de
   `BACKUP_MIN_INTERVAL_HOURS` (default 20h), no genera otro: así reiniciar varias veces el mismo
   día no repite volcados. Un archivo cortado o dañado no cuenta, y lo avisa.
3. Si hace falta, corre `pg_dump` contra `postgres` (por red interna de compose, no
   `docker exec`) y lo comprime en `./backups/oikos_<timestamp>.sql.gz.tmp`. Solo si el volcado
   está entero le pone su nombre final. Si falla, no queda archivo y la próxima corrida lo reintenta.
4. Si existe `./rclone.conf` con el remoto configurado, sube **cifrado** a Google Drive (cuenta de
   Oikos) todo lo local que falte allá, aunque no haya volcado nuevo: así se recupera una subida que
   falló por falta de red. Si no está configurado, imprime una advertencia y sigue.
5. Si hubo volcado nuevo, borra los locales de más de `BACKUP_RETENTION_DAYS_LOCAL` días (default 7)
   y los de la nube de más de `BACKUP_RETENTION_DAYS_REMOTE` días (default 30).

Si el volcado o la subida fallan, el servicio termina con error (`docker compose ps -a backup`).

### Rotación

Si el volcado nuevo pesa menos de la mitad que el mayor que se conserva, local o en la nube, no se
borra ningún backup viejo y queda un aviso en el log: una base vacía o a medio cargar no desplaza a
los buenos. Si la reducción es normal, borra a mano los backups grandes y la rotación vuelve sola.

### Backup a mano

Antes de desplegar una migración, o cuando quieras uno sin esperar las 20 h:

```sh
./scripts/backup.sh
```

Todas las variables (`BACKUP_REMOTE`, `BACKUP_MIN_INTERVAL_HOURS`,
`BACKUP_RETENTION_DAYS_LOCAL`, `BACKUP_RETENTION_DAYS_REMOTE`, `RCLONE_CONFIG_PATH`) están
documentadas en `.env.example` con sus defaults.

## Setup único de rclone + Google Drive (cuenta de Oikos) + cifrado

Esto **hay que hacerlo a mano, una sola vez**, porque necesita loguearte por navegador con
`oikos.notificaciones.non.eply@gmail.com` — no es algo que se pueda automatizar desde el
código. Corré esto en tu portátil (no dentro de un contenedor), con un navegador disponible.

1. **Instalar rclone en el host** (no en Docker):
   ```sh
   curl https://rclone.org/install.sh | sudo bash
   ```

2. **Crear el remoto de Google Drive**:
   ```sh
   rclone config
   ```
   - `n` (new remote) → nombre exacto: `oikos-gdrive`
   - Tipo: `drive` (Google Drive)
   - `client_id` / `client_secret`: dejar en blanco (usa las credenciales genéricas de rclone)
   - `scope`: `1` (acceso completo a Drive)
   - `root_folder_id`: en blanco
   - `service_account_file`: en blanco
   - "Edit advanced config?": `n`
   - "Use auto config?": `y` — abre el navegador. **Iniciá sesión con la cuenta de Oikos**
     (`oikos.notificaciones.non.eply@gmail.com`), no tu cuenta personal, y aceptá el permiso.
   - "Configure this as a Shared Drive?": `n`
   - Confirmar y guardar.

3. **Crear el remoto de cifrado, encadenado sobre el anterior**:
   - `n` (new remote) de nuevo → nombre exacto: `oikos-crypt`
   - Tipo: `crypt`
   - `remote`: `oikos-gdrive:oikos-backups` (esto crea/usa la carpeta `oikos-backups` dentro
     del Drive de Oikos — todo lo que se escriba a través de `oikos-crypt` queda cifrado ahí)
   - `filename_encryption`: `standard` (cifra también los nombres de archivo, no solo el
     contenido)
   - `password`: elegí una contraseña fuerte (rclone puede generarte una con `g`).
     **Guardala en un gestor de contraseñas, separada del repo.** Sin ella, los backups en
     la nube quedan permanentemente ilegibles — ni siquiera rclone puede recuperarlos.
   - `password2` (salt opcional): podés dejarlo en blanco o agregar una segunda capa.
   - Confirmar y guardar.

4. **Copiar el config al repo** (queda gitignorado, nunca se commitea):
   ```sh
   cp "$(rclone config file | tail -n1)" ./rclone.conf
   ```

5. Listo. El próximo `docker compose up -d --build` ya sube los backups a la nube
   automáticamente — no hace falta reiniciar nada más ni tocar cron.

**Si todavía no hiciste este setup**: el sistema sigue funcionando, solo que los backups
quedan únicamente locales (en `./backups/`, dentro del portátil) hasta que lo hagas — vas a
ver la advertencia en `docker compose logs backup`.

## Verificar que está funcionando

```sh
docker compose logs backup                          # ver el resultado de la última corrida
ls -la backups/                                       # backups locales
rclone ls oikos-crypt:oikos-backups --config ./rclone.conf   # backups en la nube (nombres ya descifrados)
```

## Restaurar

Desde un backup local:
```sh
./scripts/restore.sh backups/oikos_20260913_030000.sql.gz
```

Desde la nube (lo baja primero, cifrado → descifrado automáticamente por rclone):
```sh
./scripts/restore.sh --remote oikos_20260913_030000.sql.gz
```

**Reemplaza toda la base** del `postgres` de docker-compose. En orden:

1. Comprueba que el archivo esté entero. Si no, no toca nada.
2. Muestra qué hay ahora en la base y pide escribir `restaurar`.
3. Detiene el backend y guarda el estado actual en `backups/antes_de_restaurar_<timestamp>.sql.gz`.
   Ese archivo no se sube ni se rota: bórralo cuando no lo necesites. Para volver atrás, se restaura
   igual que cualquier otro. Si la base actual está dañada y no se puede guardar, lo dice y solo sigue
   si escribes `sin copia`.
4. Vacía la base y carga el backup en una sola transacción. Si algo falla o cancelas
   con Ctrl-C, queda como estaba.
5. Arranca el backend, que aplica las migraciones que le falten a un backup viejo.

Solo dice "Restauración completada" si todo salió bien. Si se perdió el disco, levanta primero la app
con `docker compose up -d` y restaura encima. No hace falta tener rclone ni Postgres en el host: el
script usa los de la imagen `backup`.

## Probar que funciona

```sh
scripts/backup/test_backups.sh
```

Hace backups y restauraciones de verdad (base en uso, revisión anterior, volumen nuevo, archivos
dañados, base dañada, cancelar o fallar a mitad, subida sin red y rotación) en un proyecto de compose desechable, con la base
en memoria. No toca producción, dev ni `./backups`. Córrelo si cambias estos scripts.

Eso prueba los scripts, no tus archivos. De vez en cuando conviene restaurar un backup real en una
base descartable, sobre todo uno bajado de la nube: es lo único que confirma que la contraseña de
rclone que guardaste sirve.
