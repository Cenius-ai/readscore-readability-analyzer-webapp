# Readscore Readability Analyzer — complete Full-stack app monitoring dashboard example app

This repository contains the complete source for **Readscore Readability Analyzer**, an open-source monitoring dashboard built with Full-stack app. Readscore is a single-process, open-source Python app that scores any pasted English text for readability using textstat, shows Flesch Reading Ease, Flesch-Kincaid Grade, Gunning Fog and SMOG as clean score cards, re-…. Everything Readscore Readability Analyzer needs to run is here — code, seed data, install scripts. Apache-2.0-licensed — use Readscore Readability Analyzer commercially, self-host it, or [remix Readscore Readability Analyzer on cenius.ai](https://cenius.ai/marketplace/p/readscore-readability-analyzer?ref=gh&utm_campaign=readscore-readability-analyzer-webapp) to make it yours.


[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE) ![Stack](https://img.shields.io/badge/Stack-Full--stack%20app-3b82f6) [![Built with cenius.ai](https://img.shields.io/badge/Built%20with-cenius.ai-8b5cf6)](https://cenius.ai)

[![Open in cenius.ai](https://img.shields.io/badge/▶%20Open%20%26%20edit%20in-cenius.ai-8b5cf6?style=for-the-badge)](https://cenius.ai/marketplace/p/readscore-readability-analyzer?ref=gh&utm_campaign=readscore-readability-analyzer-webapp)

> **▶ [Open & edit in cenius.ai](https://cenius.ai/marketplace/p/readscore-readability-analyzer?ref=gh&utm_campaign=readscore-readability-analyzer-webapp)** — one click to an editable workspace: describe changes in plain English, get an instant preview, one-click deploy and host. Modifications made on the platform come with full rebrand & relicense rights.

_Local clone? See [Quick start](#quick-start) below. cenius.ai is the zero-setup path._

## Demo

![Readscore Readability Analyzer demo — monitoring dashboard built with Full-stack app](.github/media/hero.gif)

▶ **[Video walkthrough](https://cenius.ai/marketplace/p/readscore-readability-analyzer?ref=gh&utm_campaign=readscore-readability-analyzer-webapp)** — see the app in action on the cenius.ai project page · [MP4 file](.github/media/demo.mp4)

## Screenshots

<img src=".github/media/shot-1.png" width="32%" alt="Readscore Readability Analyzer monitoring dashboard screenshot 1"/> <img src=".github/media/shot-2.png" width="32%" alt="Readscore Readability Analyzer monitoring dashboard screenshot 2"/> <img src=".github/media/shot-3.png" width="32%" alt="Readscore Readability Analyzer monitoring dashboard screenshot 3"/>

## Features

- Paste-and-analyze workspace
- Readability score cards
- Sentence-level difficulty highlighting
- Grade-level chart
- Long-sentence suggestions
- Saved analysis history
- Demo account sign-in

## Quick start

```bash
./install.sh   # installs dependencies + seeds demo data
```

See [`INSTALL.md`](INSTALL.md) for full setup and usage instructions.

## Usage guide

Sign in at `/login` with the demo account (`cenius@cenius.ai` / `cenius`) and
you land on the workspace: three tabs - **Analyze**, **Results**, **History**.

### Analyze

1. Paste English prose into the box, or press one of the three sample chips
   (*Privacy policy*, *Release notes*, *Lesson plan*).
2. The counter under the box tracks words and characters and tells you when the
   text is ready. The minimum is 40 words; the maximum is 20,000 characters.
3. Press **Analyze text**. The button reads *Analyzing...* while the run is in
   flight, the analysis is saved, and the Results tab opens.

Invalid input never saves anything: too little text reports how many more words
are needed, and an over-long paste reports how many characters over the limit
it is.

### Results

_Full guide: [`USAGE.md`](USAGE.md)_

## Architecture

Folder layout: `app/`, `assets/`, `templates/`, `tests/`. Starting up is just `./install.sh`: it installs what is needed and pre-fills the database so you have data to work with straight away. Built in Full-stack app (45 files). See [`INSTALL.md`](INSTALL.md) for complete setup instructions.

## FAQ

### How do I run Readscore Readability Analyzer on my own server?

Pull the repo, run `./install.sh`, and you are up — the script installs packages and pre-seeds the database. [`INSTALL.md`](INSTALL.md) covers any platform-specific tweaks.

### What powers Readscore Readability Analyzer under the hood?

Full-stack app end-to-end. Every file you need to run the app is here in this repository — code, configuration, seed data. Highlights include paste-and-analyze workspace.

### Is it OK to ship Readscore Readability Analyzer as part of a product?

Yes. The code is Apache-2.0-licensed — use it, modify it, and ship it commercially. See [LICENSE](LICENSE).

### How do I make Readscore Readability Analyzer my own brand?

Yes. The MIT license lets you remove the original branding and ship under your own name. For a guided approach, [remix it on cenius.ai](https://cenius.ai/marketplace/p/readscore-readability-analyzer?ref=gh&utm_campaign=readscore-readability-analyzer-webapp): you get a fresh build with full rebrand and relicense rights.

### Is Readscore Readability Analyzer editable without a developer?

Open it on [cenius.ai](https://cenius.ai/marketplace/p/readscore-readability-analyzer?ref=gh&utm_campaign=readscore-readability-analyzer-webapp) and describe the changes you want in plain English — the platform modifies the app and gives you a new, downloadable build.

## License & rebranding

Released under the [Apache License 2.0](LICENSE) (© 2026 Cenius AI) — free for personal and commercial use. The Cenius name/logo are trademarks (see NOTICE).

**Need a customized version?** [Remix this app on cenius.ai](https://cenius.ai/marketplace/p/readscore-readability-analyzer?ref=gh&utm_campaign=readscore-readability-analyzer-webapp) — modifications made on the platform come with **full rebrand & relicense rights** over your derivative.

## Built with cenius.ai

This entire application — code, design, seeded demo data — was generated on **[cenius.ai](https://cenius.ai)** from a plain-English description.

- 🚀 [Build your own app on cenius.ai](https://cenius.ai)
- 🎛️ [Remix Readscore Readability Analyzer on the marketplace](https://cenius.ai/marketplace/p/readscore-readability-analyzer?ref=gh&utm_campaign=readscore-readability-analyzer-webapp) — open it in a workspace, prompt for changes, and ship your own version.

More open-source apps: [the Cenius-ai catalog](https://github.com/Cenius-ai) · [showcase index](https://github.com/Cenius-ai/showcase)
