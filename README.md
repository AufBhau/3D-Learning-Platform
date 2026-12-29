# 3D Learning Platform

Learn by turning things around. Students open a lesson, rotate a real 3D model in the browser, and click numbered hotspots that explain each part. Educators build those lessons by clicking on the model, with no code or coordinates to type.

**[Open the live site](https://3dlearning.duckdns.org/)** (no login needed to explore) · Python · Django 5.2 · Django REST Framework · Three.js · PostgreSQL · Docker

![Animal cell lesson with numbered hotspots and explanations](docs/viewer.png)

**Try it:** open the [Animal Cell lesson](https://3dlearning.duckdns.org/viewer/13/), drag to rotate, and click a hotspot. The site has 25 lessons across cell biology, electronics and electrical machines.

---

## Features

**For students**
- Rotate, zoom, auto-rotate and wireframe any model, on desktop or phone
- Numbered hotspots with explanations, in a suggested learning order
- Progress saved per lesson and per course after signing in

**For educators**
- Create courses and lessons, and upload `.glb` or `.gltf` models
- Place hotspots by clicking the model; coordinates fill in automatically
- Set each lesson's starting angle and zoom limits in a live preview

**For developers**
- REST API for courses, lessons, progress and educator editing

![Placing a hotspot by clicking the model](docs/hotspot-editor.png)

---

## How it works

```mermaid
flowchart LR
    B[Browser<br>Three.js viewer] -->|pages| D[Django views]
    B -->|lesson data, progress| A[REST API]
    D --> DB[(PostgreSQL or SQLite)]
    A --> DB
    B -->|.glb models| M[Media storage]
```

| Layer | Tools |
|-------|-------|
| Backend | Django 5.2 LTS, Django REST Framework |
| 3D viewer | Three.js r128 with plain JavaScript, served by the app |
| Database | PostgreSQL (Docker and production), SQLite (local default) |
| Serving | Gunicorn and WhiteNoise |
| Testing | Django test suite on every push with GitHub Actions |

### Engineering notes

- **Hotspots are stored in the model's own coordinates**, so they stay attached to the right part however the model is rotated or scaled.
- **The viewer has no CDN dependency.** Three.js is bundled, so an ad blocker or restricted network cannot leave a lesson stuck loading. A failed load offers a retry.
- **Ownership is part of the database query.** Educator pages look up `course__owner=request.user`, so another educator's content returns 404 rather than relying on a separate check.
- **Uploads are checked by content, not just by name.** An HTML file renamed to `.glb` is rejected, as are oversized files.
- **Login limits work per username and per IP.** `X-Forwarded-For` is ignored unless the number of trusted proxies is configured, so it cannot be spoofed to get around the limit.
- **Marking a lesson complete is safe to repeat.** A unique constraint and an atomic get-or-create prevent duplicate progress rows.

---

## Run it locally

Needs Python 3.12 or newer.

```bash
git clone https://github.com/AufBhau/3D-Learning-Platform.git
cd 3D-Learning-Platform
python -m venv venv
venv\Scripts\activate            # Windows
# source venv/bin/activate       # macOS / Linux

pip install -r requirements.txt
copy .env.example .env           # Windows
# cp .env.example .env           # macOS / Linux

python manage.py migrate
python manage.py seed_demo       # adds a sample box lesson
python manage.py runserver
```

Open <http://127.0.0.1:8000/>.

### With Docker and PostgreSQL

Create `.env` as above, set `POSTGRES_PASSWORD` in it, then:

```bash
docker compose up --build
```

### Become an educator

Public signup always creates a student account. Run `python manage.py createsuperuser`, open `/admin/`, and set a user's profile role to **Educator**. That user can then open `/educator/`.

### Tests

```bash
python manage.py test
```

50 tests cover permissions, educator pages, uploads, progress, login limits and the API.

---

## Configuration

Settings are read from the environment or `.env`. Debug mode is off unless you turn it on, and the app refuses to start in production without a secret key.

| Variable | Purpose |
|----------|---------|
| `DJANGO_SECRET_KEY` | Required in production |
| `DJANGO_DEBUG` | `True` for local work only |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated hostnames |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | Full origins, e.g. `https://example.com` |
| `DATABASE_URL` | PostgreSQL connection; SQLite is used if unset |
| `DJANGO_TRUSTED_PROXY_COUNT` | Set to `1` behind one proxy such as nginx or Caddy, so login limits apply per visitor |

Upload sizes, API rates and login limits can also be changed; see [`.env.example`](.env.example).

**Updating a server:** install the requirements, run `migrate` and `collectstatic`, then restart. The Docker image does the last three by itself when it starts.

---

## API

| Endpoint | Purpose |
|----------|---------|
| `GET /api/courses/` | List courses |
| `GET /api/courses/<id>/` | One course |
| `GET /api/lessons/<id>/` | A lesson with its model and hotspots |
| `POST /api/lessons/<id>/complete/` | Mark complete (signed in) |
| `GET /api/me/progress/` | Your progress (signed in) |
| `/api/educator/courses/`, `/lessons/`, `/annotations/` | Educator editing, limited to your own content |

---

## Project layout

```
accounts/            Sign-up, login, roles and login limits
courses/             Courses, lessons, hotspots, progress, API and tests
learning_platform/   Settings and URLs
static/js/           3D viewer, hotspot editor and orientation preview
static/vendor/       Bundled Three.js
templates/           Shared base template
media/               Sample models and thumbnails
docs/                README images
```

---

## Model credits

The sample models come from Sketchfab. Thank you to their creators.

| Model | Creator | Licence |
|-------|---------|---------|
| [Animal cell](https://sketchfab.com/3d-models/animal-cell-downloadable-ddc40bb0900544959f02d3ff83c32615) | Lauri Purhonen | CC BY 4.0 |
| [Cell membrane](https://sketchfab.com/3d-models/cell-membrane-b3564ec834f84397a3188edab5e5acd9), [Actin filaments](https://sketchfab.com/3d-models/actine-filaments-083e5818ac8c41be835767591c65d02a) | Lukas Ded | CC BY 4.0 |
| [Nucleus](https://sketchfab.com/3d-models/nucleus-0130c1dcee47436bac0dca3bfa4307f5), [Ribosome](https://sketchfab.com/3d-models/ribosome-fec21ff4a60a4b1bb933c98df942337e), [Endoplasmic reticulum](https://sketchfab.com/3d-models/endoplasmic-reticulum-cd27ea87988348faa351ae2b7237e1d9), [Golgi apparatus](https://sketchfab.com/3d-models/golgi-apparatuscomplex-f9a893dac37e43a487bc92e7f828db50) | MajoraMaster | CC BY 4.0 |
| [Mitochondrion cross-section](https://sketchfab.com/3d-models/mitochondrion-cross-section-wip-3e1a48d279894cb0af63b28e99e8b62c) | naratech | CC BY-NC 4.0 (non-commercial) |
| [Power transformer](https://sketchfab.com/3d-models/high-voltage-power-transformer-727bc7bb6777467dbea2ab6e0590bf4a) | Showdoze | CC BY-NC 4.0 (non-commercial) |
| [DC motor](https://sketchfab.com/3d-models/machinery-single-pashe-dc-motor-bbeb81be53fe459aa666e975dbc9448f) | Mechanical 3D | CC BY 4.0 |
| [Quadrocopter](https://sketchfab.com/3d-models/quadrocopter-2-6885c5f1a68148e1b2b3a4f69b8b3d70) | yanix | CC BY 4.0 |
| [Arduino Uno](https://sketchfab.com/3d-models/arduino-uno-775a2bf901a74fd190f175f5f0dcf2d0) | kakaeka | CC BY 4.0 |
| [ESP32](https://sketchfab.com/3d-models/esp32-78c2b5a932a1463bbc6e8ada630a0545) | davydtovstyj | CC BY 4.0 |
| [ATmega328P](https://sketchfab.com/3d-models/atmega328pu-153addc26c014792b8a08ebcf10604d8) | rave-games | CC BY 4.0 |

Lessons on the live site credit their own models in the lesson description. Three.js is used under the MIT licence.

## Licence

Personal portfolio project by [Anuj Srivastava](https://github.com/AufBhau). No open-source licence has been granted for the code.
