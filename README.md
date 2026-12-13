# StepanD Games

StepanD Games is an independent game studio. This repository is for the studio's official website and public information about its games, starting with Emilia's Little Kitchen.

The site is planned for GitHub Pages. The English and Russian homepages and the Emilia's Little Kitchen pages are implemented locally in HTML and CSS and visually approved. English is the primary language.

## Local preview

Run these commands from the repository root with Python 3.9 or newer. The first recreates `_site/` from the explicit file list and validates it. The second serves the artifact on a free loopback port and registers the WebP media type.

```powershell
python scripts/prepare_pages.py
python -c "import mimetypes, runpy; mimetypes.add_type('image/webp', '.webp'); runpy.run_module('http.server', run_name='__main__')" 0 --bind 127.0.0.1 --directory _site
```

Open the URL printed by the server and use the following routes.

- Homepages in English (`/`) and Russian (`/ru/`).
- Emilia's Little Kitchen in English (`/games/emilias-little-kitchen/`) and Russian (`/ru/games/emilias-little-kitchen/`).
- Custom error page preview at `/404.html`. GitHub Pages serves this page for missing routes.

Press Ctrl+C in the terminal to stop the server.

Local source images are stored in `docs/local/images/studio/` and `docs/local/images/emilias-little-kitchen/`. Git ignores these directories. Keep a separate backup of the originals because the remote repository does not contain them.

## Publishing

The [Pages workflow](.github/workflows/deploy-pages.yml) prepares and uploads the verified `_site/` artifact and deploys it from `main`. The public repository also contains project documentation, legal Markdown sources and maintenance scripts. The Pages artifact contains only files listed in [the preparation script](scripts/prepare_pages.py), including the Manrope license.

When adding pages or resources, update the explicit list, keep EN and RU in sync, add new canonical routes to `sitemap.xml`, and rerun the local preview. See the [publication procedure](docs/ARCHITECTURE.md#публикация) for the initial GitHub Pages setup and post-deployment checks. The workflow has been prepared locally. Remote activation requires the owner's authorization.

- [Architecture and routes](docs/ARCHITECTURE.md)
- [Visual style guide](docs/STYLE_GUIDE.md)
- [Development roadmap](docs/ROADMAP.md)
- [Agent instructions](AGENTS.md)

Contact [stepand.games@gmail.com](mailto:stepand.games@gmail.com).
