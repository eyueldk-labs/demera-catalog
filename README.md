# Demera catalog

The apps people can install from [Demera](https://github.com/demera-dev)'s catalog: one folder per app.

Each folder holds a plain Docker Compose file, `compose.yaml`, and what Demera needs to offer it in its catalog. The folder's name is the app's name, and Demera addresses it as `demera/<folder>`, for example `demera/gitea`.

Demera reads this repository once an hour and keeps what it read, so a GitHub outage never stops an install or an update. A folder that doesn't pass Demera's checks is left out, and an app that passed before keeps its last good version. Operators can add other repositories laid out the same way as sources of their own, such as `acme/inventree` next to `demera/inventree`.

## Changes and releases

Every change reaches `main` through a pull request that passes `check`, which reads every app's folder and looks up each new image. A release is a tag such as `v1.0.0`, which is never moved or deleted.
