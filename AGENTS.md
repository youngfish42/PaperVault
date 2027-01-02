# PaperVault - Agent Development Guide

## Project Overview

PaperVault is a fully-automated web service that collects, curates and searches AI / ML research-paper **metadata** from top-tier academic conferences and journals. It aggregates ACL Anthology, OpenReview, CVF Open Access, NeurIPS Proceedings, DBLP and other sources into a single, continuously-updated corpus and exposes it as a downloadable dataset on Hugging Face, a daily ModelScope mirror, and a ready-to-use search website. The exact, machine-rendered coverage and corpus scale live in `README.md` (the `<!-- recent-update-* -->` / `<!-- stats-* -->` blocks rebuilt by `maintain.py`); do **not** hard-code these numbers in this document.

The backend has been refactored into a dedicated **`papervault/` Python package** built around a Flask application factory (`papervault.create_app`) and a versioned **`/api/v1/*`** REST surface. The legacy unversioned endpoints (`/api/search`, `/api/get_guess_you_like`) have been removed; the design notes for this refactor live in `docs/refactor-plan.md`.

This project was originally forked from [MLNLP-World/AI-Paper-Collector](https://github.com/MLNLP-World/AI-Paper-Collector) and is now developed independently under the name **PaperVault**.

## Tech Stack

| Layer | Technology |
|-------|-----------|
| **Backend** | Python 3.8+ (CI uses 3.10), Flask 3.x, Werkzeug 3.x, **application factory** (`papervault.create_app`), **Pydantic v2** request/response schemas (`papervault/schemas.py`), unified JSON error envelope (`papervault/errors.py`), request-id structured logging (`papervault/logging.py`); `Settings` is a plain `@dataclass(frozen=True)` driven by env vars (`papervault/config.py`) — **not** `pydantic-settings`; the HF JSONL.gz cache is materialised at startup into a derived SQLite/FTS5 online search index |
| **Frontend** | Vue 3.5 (Composition API + `<script setup>`), TypeScript 5.9, Vite 8, Vue Router 4 (hash mode), in-house **i18n** layer (`src/utils/i18n.ts`), WoS-style **query DSL** parser/evaluator (`src/utils/queryDsl.ts` + `src/utils/fields.ts`) powering both Smart Search and the dedicated Advanced Search view |
| **UI Framework** | Element Plus 2.14 (auto-imported via `unplugin-vue-components`), `@vueuse/core` |
| **HTTP Client** | Axios 1.x |
| **Data Collection** | BeautifulSoup4, Requests, PyYAML, tqdm, thefuzz / python-Levenshtein, pdfminer.six (last-resort PDF abstract extraction, lazily imported) |
| **Data Artifacts** | huggingface_hub (authoritative dataset upload with `parent_commit` optimistic locking); modelscope-hub in the isolated daily mirror workflow (README/main cache/config/charts from a pinned HF revision) |
| **AI Features** | Multi-provider LLM catalog (OpenAI, DeepSeek, Anthropic Claude, Qwen/DashScope, GLM, StepFun, Infron, custom) for keyword suggestion (`POST /api/v1/suggest`) and LLM-driven result re-ranking (`POST /api/v1/ai/rerank`). Wire formats: `openai-compatible` (via `openai` SDK) and `anthropic` (via `anthropic` SDK). Presets exposed through `GET /api/v1/ai/providers`; per-request overrides for provider / base_url / model / api_key. `tiktoken` for token counting |
| **Stats / Visualization** | numpy, matplotlib, wordcloud |
| **Build Tool** | Vite 8 with `vite-plugin-compression2` (gzip), `unplugin-auto-import`, `unplugin-vue-components` (auto-generated `auto-imports.d.ts` / `components.d.ts`) |
| **Deployment** | Multi-stage Docker image (Node 22 frontend builder + Python 3.10 runtime), Gunicorn 23 with configurable gthread workers and preloaded application state |
| **Tests** | Backend: `pytest` under `tests/` (`pytest.ini` → `testpaths=tests`); Frontend: zero-dependency `node:test` regression suite for the DSL parser (`web-vue/src/utils/__tests__/queryDsl.test.mjs`) |
| **Automation** | Playwright (used by `scripts/capture_screenshot.py` to regenerate the README hero screenshot) |

## Project Structure

```
PaperVault/
├── Dockerfile                    # Multi-stage production image: Vue build + non-root Gunicorn runtime
├── .dockerignore                 # Excludes local caches, credentials and development artifacts from image context
├── gunicorn.conf.py              # Env-configurable production server settings; verifies/builds SQLite once before workers fork
├── app.py                        # Thin Flask entrypoint: builds `app = create_app(settings)`; no business logic here
├── collector/                    # Multi-source data collector package for paper metadata
│   ├── __init__.py               # Re-exports full legacy public API (HEADERS, SESSION, collect, do_collect, load_cache, save_cache, all search_from_* etc.) for backwards-compat
│   ├── __main__.py               # `python -m collector` entrypoint (equivalent to the legacy `python collector.py`)
│   ├── anubis.py                 # Anubis PoW challenge solver (DBLP has been behind Anubis since 2026-09); `get_with_anubis` solves once per session and raises `AnubisUnsolvableError` on failure
│   ├── http.py                   # Shared requests.Session singleton + HEADERS (User-Agent) + urllib3 Retry policy; re-exports the Anubis helpers; also suppresses BS4 XMLParsedAsHTMLWarning
│   ├── merge.py                  # Field-level record merge helpers (_better_str/_list/_code, _merge_paper_record, _merge_with_cache); new records are screened for front-matter before entering the cache (see frontmatter.py)
│   ├── frontmatter.py            # Single source of truth for front-matter and whole-proceedings detection: shared title forms + structural DOI/URL evidence; cleanup-side `is_frontmatter_record` vs collection-side `should_drop_on_collect`; individual workshop papers are not filtered
│   ├── progress.py               # COLLECT_PROGRESS_FILE / COLLECT_FAILURES_FILE constants + load/save_collect_progress
│   ├── io.py                     # cache/cache.jsonl.gz reader/writer (load_cache, save_cache, _to_gz_path)
│   ├── code_links.py             # GitHub link extraction from abstracts (_GITHUB_RE, extract_github_link, add_code_links)
│   ├── pipeline.py               # Top-level orchestration: collect() drives SOURCE_REGISTRY over all sources; do_collect() wraps cache load/save + HF sync
│   └── sources/                  # Per-vendor scrapers (one module per data source)
│       ├── __init__.py           # SourceSpec dataclass + SOURCE_REGISTRY (ACL / ICLR / thecvf / NeurIPS / MICCAI / IJCAI / DBLP)
│       ├── openreview.py         # OpenReview API v1/v2 + ICLR official schedule (search_from_iclr and helpers)
│       ├── nips.py               # NeurIPS proceedings pages (search_from_nips, search_abs_from_nips)
│       ├── acl.py                # ACL Anthology volume pages (_parse_acl_volume, _is_acl_volume_entry, search_from_acl)
│       ├── dblp.py               # DBLP mixed-venue pages (search_from_dblp, search_abs_from_dblp)
│       ├── miccai.py             # MICCAI Open Access detail pages (abstract + dedicated code repository field; conservative DBLP title merge)
│       ├── ijcai.py              # IJCAI main-proceedings listings + official JSON/HTML metadata, local snapshots, canonical URLs and author-checked title merge (no PDF)
│       └── thecvf.py             # CVF Open Access listing/date-page/detail parsing, canonical URLs, bounded concurrent abstracts and conservative unique-title cache merge
├── maintain.py                   # README updater, stats renderer, cache refresh utility
├── data_artifacts.py             # Hugging Face dataset sync helpers (cache.jsonl.gz upload with parent_commit optimistic locking)
├── requirements.txt              # Python dependencies (includes Gunicorn, pydantic>=2.6,<3, python-dotenv, openai>=1, anthropic>=0.40, huggingface_hub, tiktoken, …)
├── pytest.ini                    # `testpaths=tests`, quiet mode, DeprecationWarning filter
├── papervault/                   # Backend application package (Flask app factory + v1 REST surface)
│   ├── __init__.py               # Re-exports `create_app`
│   ├── app.py                    # `create_app(settings, *, eager_load=True)` — builds Flask app, mounts blueprints under `/api/v1`, registers SPA fallback for non-`/api/` GETs
│   ├── config.py                 # `Settings` `@dataclass(frozen=True)` (env-driven, rebuilt per `get_settings()` call)
│   ├── errors.py                 # `ApiError` + JSON error-envelope handlers (HTTPException + generic 500)
│   ├── logging.py                # `configure_logging` + `install_request_id` (X-Request-ID middleware)
│   ├── schemas.py                # Pydantic v2 models: `PaperOut`, `ConfOut`, `PublicationOut`, `PageMeta`, `PaperSearchParams`, `SuggestRequest`/`SuggestResponse`, `RerankRequest`/`RerankResponse`/`RerankEntry`
│   ├── api/
│   │   ├── __init__.py
│   │   └── v1/                   # All v1 blueprints (each mounted with `url_prefix="/api/v1"` via `register_blueprints`)
│   │       ├── __init__.py       # Re-exports `health_bp`, `confs_bp`, `papers_bp`, `publications_bp`, `publication_pages_bp`, `suggest_bp`, `ai_bp`, `auth_bp`, `admin_bp`, `saved_queries_bp`
│   │       ├── health.py         # `GET /api/v1/healthz`
│   │       ├── confs.py          # `GET /api/v1/confs`
│   │       ├── papers.py         # `GET /api/v1/papers` (Pydantic-validated; `q` is a plain substring filter — DSL splitting happens client-side)
│   │       ├── publications.py   # `GET /api/v1/publications` + server-rendered `/publications` GEO catalog and `/sitemap.xml`
│   │       ├── suggest.py        # `POST /api/v1/suggest` + `GET /api/v1/ai/providers` (catalog list)
│   │       ├── ai.py             # `POST /api/v1/ai/rerank` (LLM-driven result re-ranking)
│   │       ├── auth.py           # Session auth: `GET /auth/me`, `POST /auth/login|logout`, OAuth `GET /auth/oauth/<github|zhihu>` + callback (GitHub/Zhihu)
│   │       ├── admin.py          # `GET /api/v1/admin/config` behind `require_admin` (admin session or `PAPERVAULT_ADMIN_USERS` whitelist)
│   │       └── saved_queries.py  # Saved search queries (favorites): `GET|POST /saved_queries`, `PATCH|DELETE /saved_queries/<id>` behind `require_user`
│   ├── templates/
│   │   └── publications.html     # Bilingual, server-rendered, semantic publication table with filters, JSON-LD and unified search/official action links
│   └── services/
│       ├── __init__.py
│       ├── papers.py             # `PaperRepository` (startup JSONL.gz → SQLite/FTS5 materialisation, read-only queries, atomic rebuild) + `search_papers` / `SearchCriteria`; per-series paper/code/year aggregation
│       ├── publication_catalog.py # Shared publication registry loader, category maps, metadata fallback and stats enrichment
│       ├── user_store.py         # `UserStore` (per-user saved queries in a dedicated `users.sqlite3`, WAL, lazily mounted on `app.extensions["user_store"]`)
│       ├── suggest.py            # `suggest_keywords` (multi-provider dispatch, provider resolution)
│       ├── rerank.py             # `rank_papers` (LLM relevance scoring; JSON output parsing, score normalisation)
│       ├── ai_clients.py         # Vendor-neutral SDK dispatch: `call_openai_compatible`, `call_anthropic` (with StepFun `thinking:disabled` compatibility)
│       ├── ai_providers.py       # `ProviderPreset` catalog: openai / deepseek / anthropic / qwen / glm / stepfun / infron / custom
│       └── abstract_fetchers/    # Domain-specific abstract fetchers (routed by host via `FETCHER_REGISTRY`; called *before* the DOI/title chain in `scripts/fetch_abstracts.py`)
│           ├── __init__.py       # `dispatch(url)` + `FETCHER_REGISTRY` (host → Fetcher). Adds `no_abstract_available` degrade for unmatched hosts
│           ├── base.py           # `Fetcher` base class, `AbstractResult` dataclass, `MIN_ABSTRACT_CHARS` length gate
│           ├── _http.py          # Shared HTTP helper (`http_get`), `clean_text`, and `strip_abstract_label` (first-match / all-matches label removal)
│           ├── acl.py            # `aclanthology.org`
│           ├── mlr.py            # `proceedings.mlr.press` (PMLR / ICML / AISTATS / UAI …)
│           ├── jmlr.py           # `jmlr.org` (modern `<p class="abstract">` + legacy v1..v5 heading-sibling walk, with short-modern → legacy fallback)
│           ├── isca.py           # `isca-archive.org` (Interspeech / Odyssey; no meta-description fallback to avoid truncated snippets)
│           ├── aaai.py           # `ojs.aaai.org` + legacy `aaai.org` (path-segment guarded; strips both `<h2>` and `<strong>` Abstract labels)
│           ├── ijcai.py          # `ijcai.org`
│           ├── vldb.py           # `vldb.org`
│           ├── ceur.py           # `ceur-ws.org`
│           ├── pdf_extract.py    # Last-resort PDF Abstract-section extraction (`extract_abstract_from_pdf_bytes`; pdfminer imported lazily inside the function)
│           ├── springer.py       # `link.springer.com` (`/chapter/` `/article/` `/referenceworkentry/` guarded; `<section aria-labelledby="Abs1">` + truncated-meta guard; sends a bot UA because F5 bot defence JS-challenges browser UAs)
│           ├── usenix.py         # `usenix.org` (`/conference/.../presentation/` + non-media `/legacy/events/` + `/events/<slug>/tech/*.html` + `/publications/library/proceedings/**.html` guarded; `field-name-field-paper-description` covers legacy+Drupal layouts, oldest `<H3>Abstract</H3>` pages use a `next_elements` walk that stops at the full-text `<UL>`; media files / bare `/events/<slug>/` landings / `techAbstracts.html` index short-circuit)
│           └── ndss.py           # `ndss-symposium.org` (edition-index pages guarded; byline / `Date:` metadata rows excluded, top-level `<p>` only; Yoast meta-description fallback is NOT truncated)
├── tests/                        # Backend pytest suite (runs offline against fixture cache via `PAPERVAULT_OFFLINE=1`)
│   ├── __init__.py
│   ├── conftest.py               # `client_with_sample` fixture and sample-cache factories
│   ├── test_api_v1.py            # End-to-end coverage for the v1 blueprints + error envelope
│   ├── test_paper_repository.py  # `PaperRepository` load / index / `get_by_id` behaviour
│   ├── test_papers_search.py     # Behavioural tests for `/api/v1/papers` and `/api/v1/confs`
│   ├── test_per_token_search.py  # Per-token DSL evaluation on the backend side
│   ├── test_load_dedup.py        # In-memory dedupe when loading `cache.jsonl.gz`
│   ├── test_collector_dedupe.py  # `_merge_with_cache` per-`(conf, paper_url)` dedupe
│   ├── test_collector_frontmatter.py  # Collection-side front-matter / whole-proceedings filter: structural DOI/URL evidence, chapter and individual-workshop-paper negative cases, `_merge_with_cache` integration
│   ├── test_cleanup_cache_dedupe.py  # One-shot `scripts/cleanup_cache_dedupe.py` regression
│   ├── test_cleanup_frontmatter.py   # `scripts/cleanup_cache_frontmatter.py`: front-matter + whole-proceedings predicates, enriched-field handling, dry-run no-write, atomic write + backup, idempotency
│   ├── test_ai_providers.py      # `ProviderPreset` catalog shape + `get_preset` fallback
│   ├── test_ai_clients.py        # `call_openai_compatible` / `call_anthropic` dispatch (mocked SDKs)
│   ├── test_ai_rerank.py         # `POST /v1/ai/rerank` end-to-end (mocked LLM)
│   ├── test_suggest_api.py       # `POST /v1/suggest` + `GET /v1/ai/providers`
│   ├── test_suggest_dispatch.py  # Provider / protocol resolution in `services.suggest`
│   ├── test_suggest_topic_anchor.py  # Topic-anchor prompt shaping for `suggest_keywords`
│   ├── test_saved_queries.py     # `/v1/saved_queries` CRUD, `require_user` 401, per-user isolation, quota, validation
│   ├── test_doi_redirect_dispatch.py  # DOI redirect dispatch: doi.org → final-URL re-dispatch to the fetcher registry, failure degrade, `--no-doi-redirect`
│   ├── test_s2_backfill.py       # `--s2-batch` / `--s2-title-match` / `--openalex-title` backfill passes: batch mapping (null entries), title/year gates, excluded hosts (incl. NDSS inclusion for OpenAlex), dry-run
│   ├── test_acl_abstracts.py     # All Anthology venue series and ID styles, BibTeX parser/cleanup, ACL-ID S2 batching, title gates and target filtering
│   ├── test_pdf_fallback.py      # PDF abstract fallback: `extract_abstract_from_pdf_bytes` on in-process minimal PDFs (inline prefix / no-section / copyright rejection / 2000-char cap) + `_fetch_pdf_abstract` HTTP stubs + `source="pdf"` integration
│   ├── test_publication_catalog.py  # Publication registry, shared search URLs, `/publications` HTML/JSON-LD and API coverage
│   ├── test_hf_readme_publications.py  # HF dataset-card cache aggregation and bilingual publication-catalog rendering
│   ├── test_repair_wayback.py    # `repair_wayback_urls.py`: wayback unwrap/gates/merge, dry-run, soft-timeout, HF-backed resume checkpoint, upload ordering
│   └── test_audit_wayback_repair.py  # `audit_wayback_repair.py`: audit verdicts (PASS/FAIL/unverifiable/collision groups), rewrite & merge revert semantics, dry-run no-write
├── cache/
│   ├── cache.jsonl.gz            # Gzip-compressed JSON Lines database of all papers (stored on Hugging Face; git-ignored locally)
│   ├── collect_progress.json     # Per-URL incremental collection progress
│   ├── abstract_backfill_progress.jsonl.gz  # Abstract backfill progress (JSONL.gz on Hugging Face; git-ignored locally)
│   ├── pwc_backfill_progress.jsonl.gz  # Online PWC exact-match / repository backfill ledger (JSONL.gz on Hugging Face; git-ignored locally)
│   ├── wayback_repair_checkpoint.json  # HF-backed set of attempted Wayback URLs for cross-run resume; resets after a full pass
│   └── readme_meta.json          # README rendering metadata snapshot
├── conf/                         # Conference source configurations
│   ├── acl_conf.json             # ACL Anthology sources (NLP)
│   ├── dblp_conf.json            # DBLP sources (mixed venues)
│   ├── iclr_conf.json            # OpenReview ICLR/NeurIPS sources
│   ├── nips_conf.json            # NeurIPS & MLSys proceedings
│   ├── miccai_conf.json          # MICCAI main-conference Open Access sources (2024 onward on the current site)
│   ├── ijcai_conf.json           # IJCAI main-proceedings sources from all_proceedings (historical split volumes included; special tracks excluded)
│   ├── publication_series.json   # Shared publication categories, official full names and homepages for README, API and GEO catalog
│   └── thecvf_conf.json          # Confirmed CVF Open Access main conferences (CVPR, ICCV, WACV, CVF-hosted ECCV2018)
├── discovery/                    # Auto-discovery of new conference editions
│   ├── base.py                   # Discovery base class & shared HTTP utilities (DBLP requests are routed through the shared Anubis solver session)
│   ├── acl.py                    # ACL Anthology discovery
│   ├── cvf.py                    # CVF menu discovery restricted to confirmed conference families' Main Conference links (no workshops/findings/demos or new families)
│   ├── dblp.py                   # DBLP discovery
│   ├── miccai.py                 # MICCAI main-conference Open Access discovery (excludes satellite URLs)
│   ├── ijcai.py                  # IJCAI main-proceedings discovery from all_proceedings (excludes proceedings_aai4g and other special paths)
│   ├── nips.py                   # NeurIPS proceedings discovery
│   ├── openreview.py             # OpenReview (ICLR) discovery, with ICLR official Schedule fallback when the API is unavailable or has no accepted venues
│   └── generate_conf.py          # Generate/merge conf JSON from discovery results
├── scripts/                      # Maintenance / data enrichment scripts
│   ├── fetch_abstracts.py            # Multi-source abstract backfill (Crossref/S2/arXiv/OpenAlex)
│   ├── fetch_openreview_abstracts.py # OpenReview-only abstract backfill (v2 batch → v1 fallback) for ICLR/NeurIPS forums
│   ├── fetch_cvf_abstracts.py        # CVF detail-page abstract/code backfill; local `--sync-official` also merges confirmed-conf listings and fetches only new/empty-abstract details
│   ├── fetch_acl_abstracts.py        # ACL-family abstract backfill via Anthology-ID S2 batches + bounded OpenAlex; optional official BibTeX pass (no PDF path)
│   ├── acl_abstracts.py              # Side-effect-free Anthology URL/BibTeX parser and abstract text cleanup
│   ├── fetch_miccai_openaccess.py    # MICCAI Open Access collector/backfill with exact normalized-title cache merge, dry-run and atomic write
│   ├── fetch_ijcai_openaccess.py     # IJCAI official JSON→HTML collector/backfill with local snapshots, replay, author/title-safe cache merge and atomic write (no PDF)
│   ├── cvf_abstract.py               # Side-effect-free CVF scraping helpers, shared by `collector` and `fetch_cvf_abstracts.py`
│   ├── fetch_code_links.py           # Extract GitHub code links from abstracts
│   ├── sync_mlnlp_code_links.py      # Conservative bidirectional code-link sync for MLNLP's 60 supported editions, plus audited repair of the two demonstrated ICLR mass-assignment clusters
│   ├── fetch_pwc_backfill.py         # Offline one-shot backfill of empty abstracts/code links from the archived PwC HF snapshots (exact-key matching only; never overwrites non-empty fields)
│   ├── fetch_pwc_api_backfill.py     # Online Papers with Code Beta API batch abstract + repository backfill; exact arXiv/title matching, resumable HF ledger
│   ├── validate_pdf_extract.py       # Validation harness for the PDF abstract fallback: stratified sampling of .pdf records, OpenAlex/S2 reference abstracts, PASS/REVIEW/FAIL report → docs/pdf_extract_validation.md
│   ├── repair_wayback_urls.py        # Repair web.archive.org-wrapped dead paper URLs via OpenAlex → Crossref → arXiv; `--soft-timeout` graceful stop + HF-backed `wayback_repair_checkpoint.json` resumes all attempted URLs (including unchanged); migration trail goes to `wayback_repair_log.jsonl`
│   ├── audit_wayback_repair.py       # Audit repair-log entries against real remote titles (Crossref direct / arXiv batch id_list), pure-ratio ≥0.90 verdicts (PASS/FAIL/unverifiable), report → docs/wayback_repair_audit.md; `--revert [--write]` rolls back FAIL entries (rewrite: URL back + clear filled abstract; merge: restore record + target fields from the pre-repair HF revision) and marks progress title_mismatch
│   ├── cleanup_cache_dedupe.py       # One-shot cache dedupe by `(conf, paper_url)`; reuses `collector._merge_paper_record`
│   ├── cleanup_cache_frontmatter.py  # One-shot removal of front-matter and whole-proceedings records (title forms + venue-index/DOI evidence; enriched whole volumes included, individual workshop papers retained; `--review` prints the full deletion list)
│   ├── migrate_progress_to_jsonl.py  # Migrate legacy `abstract_backfill_progress.json` → `.jsonl.gz`
│   ├── sync_hf_readme.py             # Render cache stats and the bilingual publication catalog into `docs/HF_README.md`, then push the Hugging Face dataset root README
│   ├── sync_modelscope.py            # Mirror the main cache, `.gitattributes` and charts, predeclare mirror LFS rules to prevent hub-side attribute rewrites, add the non-empty `PaperVault.py` loader, and render a ModelScope-specific card
│   ├── maintenance_lock.py           # Atomic Git-ref HF writer lock with lease-protected release and stale recovery
│   ├── commit_automated_changes.py   # Whitelisted direct-main commits with fetch/rebase/push retry and conflict-safe failure
│   ├── collect_commit_gate.py        # Testable collection commit decision: artifact diff + net growth / genuinely new identities / force mode
│   ├── generate_run_summary.py       # Shared concise per-run Actions summary renderer (bounded details/body length)
│   ├── check_publication_links.py    # Concurrent publication homepage checker with broken / blocked / transient classification
│   └── capture_screenshot.py         # Playwright-driven README hero screenshot regenerator (1280x540 @ 2x; assumes backend :5001 + Vite :8080)
├── docs/                         # Auxiliary docs & generated reports
│   ├── refactor-plan.md          # Design notes for the `papervault/` package + `/api/v1` REST refactor (referenced by `app.py`)
│   ├── automation_plan.md
│   ├── execution_guide.md
│   ├── source_analysis.md
│   ├── abstract_backfill_progress.md
│   ├── HF_README.md              # Shared dataset-card source: HF metadata/Viewer/Parquet content is rendered for HF, while `sync_modelscope.py` replaces platform-specific sections for ModelScope
│   └── stats.html                # Generated stats page
├── web-vue/                      # Vue 3 frontend application
│   ├── package.json              # Scripts: `dev`, `build` (= type-check + build-only), `type-check`, `lint`, `lint:check`, `preview`
│   ├── vite.config.ts            # Builds to ../static, dev server on :8080, `/api` proxied via `VUE_APP_BASE_URL` (defaults to backend :5001)
│   ├── tsconfig.json
│   ├── index.html
│   ├── auto-imports.d.ts         # Auto-generated by `unplugin-auto-import` (do not edit by hand)
│   ├── components.d.ts           # Auto-generated by `unplugin-vue-components` (do not edit by hand)
│   ├── env.d.ts
│   ├── src/
│   │   ├── main.ts               # App entry point
│   │   ├── App.vue               # Root component
│   │   ├── router/index.ts       # Vue Router (hash mode); routes `/`, `/advanced`, `/settings`
│   │   ├── api/
│   │   │   ├── paper.ts          # Axios calls against the v1 surface: `/api/v1/papers`, `/api/v1/confs`, legacy `/api/v1/suggest` shim
│   │   │   ├── ai.ts             # P2/P3 AI endpoints: `listAiProviders` (`GET /v1/ai/providers`), `suggestKeywordsWithSettings` (`POST /v1/suggest` with per-request provider/API key, 120s timeout)
│   │   │   └── savedQueries.ts   # Saved-query favorites CRUD against `/api/v1/saved_queries` (requires login)
│   │   ├── composables/
│   │   │   ├── useAuth.ts        # Shared module-level auth state (`GET /v1/auth/me`, cached once); consumed by MainNavBar and the favorites UI
│   │   │   └── useHomeSearch.ts  # Shared search pipeline (DSL → splitForBackend → paged fetch → group by conf/year → SearchResultList); `useHomeSearch({ suggest })` — the AI keyword guess can be disabled by pages without a guess panel (e.g. Advanced Search)
│   │   ├── views/
│   │   │   ├── HomeView.vue              # Landing + Smart Search (DSL-aware single-box); also owns the AI search + rerank flow
│   │   │   ├── AdvancedSearchView.vue    # Visual query builder ⇄ live editable expression panel (two-way sync via `parseDslToRows`); runs searches in place via shared `useHomeSearch` (builder folds into a summary bar with 收藏此检索式 next to the results); saved-query favorites drawer
│   │   │   └── SettingsView.vue          # AI provider settings page (P2-C shell + P2-D `AiSuggestSection`)
│   │   ├── components/
│   │   │   ├── MainNavBar.vue            # Top navigation bar shared across Home / Advanced / Settings / Docs, with the server-rendered Publications catalog link
│   │   │   ├── SearchResultList.vue      # Results display with pagination / export
│   │   │   ├── ConfsTree.vue             # Conference / year filter tree
│   │   │   ├── AiSearchDialog.vue        # Hero "AI search" dialog: LLM keyword suggestion + OR-merge into search box + optional rerank
│   │   │   ├── AiSuggestPanel.vue        # Right-sidebar post-search AI keyword suggestion panel
│   │   │   └── AiSuggestSection.vue      # AI provider / API-key card inside the Settings page
│   │   ├── constants/
│   │   │   └── aiProviders.ts            # Frontend mirror of `ProviderPreset` (camelCase); consumed after `normalizeProviderPreset`
│   │   ├── icons/element-icons.ts        # Element Plus icon registrations
│   │   ├── types/error-code-type.ts      # Shared HTTP error code typing
│   │   ├── assets/                       # Global styles & images
│   │   └── utils/
│   │       ├── axios.ts                  # HTTP client; respects `VUE_APP_BASE_URL`
│   │       ├── file.ts                   # CSV / TXT export utilities
│   │       ├── i18n.ts                   # Lightweight in-house i18n (CN / EN)
│   │       ├── fields.ts                 # Field metadata (display names, validators) for the query DSL
│   │       ├── queryDsl.ts               # WoS-style query DSL parser / splitter / evaluator / `buildDsl` / `parseDslToRows` (text ⇄ builder rows)
│   │       ├── queryMerge.ts             # `quoteIfNeeded` + OR-merge helper used by `AiSearchDialog` and `AiSuggestPanel`
│   │       ├── clipboard.ts              # `copyText` (async Clipboard API + textarea/execCommand fallback)
│   │       ├── aiSettings.ts             # localStorage (non-secret settings) + sessionStorage (API key) adapter for the AI panel
│   │       └── __tests__/
│   │           └── queryDsl.test.mjs     # `node:test` regression suite for the DSL parser
│   └── public/                   # Static assets
├── .github/
│   ├── owner.yml
│   └── workflows/
│       ├── ci.yml                    # PR/push gate: backend `pytest -q` (offline) + frontend `type-check` + `lint:check`
│       ├── discover_and_update.yml   # Auto-discover new conferences
│       ├── docker-publish.yml        # Publish the image to GHCR for in-cluster reconciliation
│       ├── collect_papers.yml        # Weekly incremental paper collection
│       ├── backfill_abstracts.yml    # Periodic abstract backfill (every 6h)
│       ├── update_readme.yml         # Daily GitHub/HF README refresh (plus manual force rebuild)
│       ├── sync_modelscope.yml       # Daily HF → ModelScope README/cache/chart mirror (plus manual dry-run)
│       └── publication_links.yml     # Weekly publication homepage link health check
├── pics/                         # Icons, screenshots, profile images, generated stats charts
├── README.md / README.en.md      # Auto-maintained README (CN / EN); recent publication updates, coverage and corpus numbers live in `<!-- recent-publications-* -->` / `<!-- recent-update-* -->` / `<!-- stats-* -->` blocks rendered by `maintain.py`
├── TECHNICAL.md                  # Technical design notes
└── LICENSE
```

## Development Setup

### Backend

```bash
# Create and activate virtual environment (conda example)
source F:/Miniforge3/etc/profile.d/conda.sh && conda activate llm

# Install dependencies
pip install -r requirements.txt

# Run Flask server
python app.py
```

The Flask server runs on `http://127.0.0.1:5001` by default. Override the bind address with `HOST` / `PORT` env vars; debug mode is toggled by `FLASK_DEBUG=1`.

**Required / Optional Environment Variables:**

*Cache / Hugging Face (see `.env.example` for the full template)*
- `HF_TOKEN` / `PAPERVAULT_HF_REPO_ID` - **Required** for cache reads/writes. The authoritative `cache/cache.jsonl.gz` lives on this Hugging Face dataset repo; every entry point calls `data_artifacts.ensure_cache_local()` on startup to pull the latest revision before reading
- `PAPERVAULT_HF_REPO_TYPE` - Repo kind, defaults to `dataset`
- `PAPERVAULT_HF_UPLOAD_MAX_ATTEMPTS`, `PAPERVAULT_HF_UPLOAD_RETRY_BACKOFF` - HF upload retry tuning (the upload uses `parent_commit` optimistic locking and will rebase + retry on stale-parent rejections)
- `PAPERVAULT_OFFLINE=1` - Skip HF refresh entirely; only the local copy of the cache will be used (useful for air-gapped dev, when HF is unreachable, or when running `pytest`)

*ModelScope mirror (used by `scripts/sync_modelscope.py` and `sync_modelscope.yml`)*
- `MODELSCOPE_API_TOKEN` - Write-capable SDK token from https://www.modelscope.cn/my/access/token; configure it as a GitHub repository secret for the daily mirror workflow
- `MODELSCOPE_REPO_ID` - Target ModelScope dataset, defaults to `youngfish42/PaperVault`

*Backend server*
- `HOST` / `PORT` - Flask bind address (defaults `127.0.0.1:5001`)
- `FLASK_DEBUG=1` - Enable Werkzeug reloader / debugger
- `PAPERVAULT_LOG_LEVEL` - Backend log level (default `INFO`)
- `PAPERVAULT_CORS_ORIGINS` - Comma-separated CORS allow-list (empty by default)
- `PAPERVAULT_MAX_PAGE_SIZE` / `PAPERVAULT_DEFAULT_PAGE_SIZE` - Pagination guards for `/api/v1/papers` (defaults 200 / 50)
- `PAPERVAULT_SEARCH_DB_PATH` - Optional path for the derived SQLite/FTS5 search index; defaults to `papers.sqlite3` beside `cache/cache.jsonl.gz`
- `PAPERVAULT_USER_DB_PATH` - Optional path for the per-user data store (saved search queries); defaults to `users.sqlite3` beside `cache/cache.jsonl.gz`. Separate from `papers.sqlite3` on purpose: the papers index is read-only and atomically rebuilt, user data must survive rebuilds
- `PAPERVAULT_SAVED_QUERIES_MAX_PER_USER` - Per-user saved-query quota for `POST /api/v1/saved_queries` (default `100`; exceeding it returns 403 `QUOTA_EXCEEDED`)
- `CONTACT_EMAIL` - Contact email injected into `User-Agent` for discovery / scraping and sent as OpenAlex `mailto` (default `im.young@foxmail.com`)
- `OPENALEX_API_KEY` - Optional OpenAlex key for every abstract-backfill lookup (DOI, title-match and manual Wayback repair); sent as an `Authorization: Bearer` header, never in the URL. Leave empty for anonymous access. GitHub Actions reads it from the repository secret of the same name

*AI providers (used by `/api/v1/suggest` and `/api/v1/ai/rerank`)*

Each provider preset in `papervault/services/ai_providers.py` declares its own env-var names; the ones set below are only used when the request does **not** override them. Every field can also be sent per request (`api_key`, `base_url`, `model`, `provider`, `protocol`, `temperature`, `max_tokens`).

- `OPENAI_API_KEY` / `OPENAI_API_BASE` / `PAPERVAULT_OPENAI_MODEL` - OpenAI-compatible defaults (also works for legacy DeepSeek routing)
- `DEEPSEEK_API_KEY` / `PAPERVAULT_DEEPSEEK_BASE_URL` / `PAPERVAULT_DEEPSEEK_MODEL` - DeepSeek preset overrides
- `ANTHROPIC_API_KEY` / `ANTHROPIC_API_BASE` / `PAPERVAULT_ANTHROPIC_MODEL` / `PAPERVAULT_ANTHROPIC_MAX_TOKENS` - Anthropic Messages API (`claude-*` models) — `max_tokens` is mandatory for this protocol (default `2048`)
- `QWEN_API_KEY` / `QWEN_API_BASE` / `PAPERVAULT_QWEN_MODEL` - Alibaba DashScope OpenAI-compat mode
- `GLM_API_KEY` / `GLM_API_BASE` / `PAPERVAULT_GLM_MODEL` - Zhipu BigModel
- `STEPFUN_API_KEY` / `STEPFUN_BASE_URL` / `PAPERVAULT_STEPFUN_MODEL` - StepFun `step_plan` endpoint (Anthropic Messages compatible, **not** OpenAI-compat)
- `INFRON_API_KEY` / `INFRON_API_BASE` / `PAPERVAULT_INFRON_MODEL` - [Infron](https://infron.ai/docs/frameworks-and-integrations/openai-sdk) uses Chat Completions with a qualified model ID such as `qwen/qwen3.6-plus`.
- Server keys stay bound to their configured endpoints for all presets. The browser omits a prefilled catalog URL when using a server key. An override requires a request key.
- `PAPERVAULT_SUGGEST_PROVIDER` - Optional server-side default provider key (`openai` / `deepseek` / `anthropic` / `qwen` / `glm` / `stepfun` / `infron` / `custom`). Empty by default; the request payload / legacy detection takes precedence
- `PAPERVAULT_OPENAI_TEMPERATURE` / `PAPERVAULT_OPENAI_MAX_KEYWORDS` - Prompt-shaping defaults for `suggest_keywords`

### Cache Storage (Hugging Face)

`cache/cache.jsonl.gz` is **no longer tracked by Git or Git LFS**. The authoritative copy lives on the Hugging Face dataset repo named by `PAPERVAULT_HF_REPO_ID`. Locally:

```bash
# Clone the repo (no LFS pull is required for cache.jsonl.gz)
git clone https://github.com/youngfish42/PaperVault.git
cd PaperVault

# Configure Hugging Face credentials so the cache can be downloaded
export HF_TOKEN=hf_xxx
export PAPERVAULT_HF_REPO_ID=<your-namespace>/<dataset-repo>

# Any entry point will now fetch the latest cache on startup
python app.py            # also serves the cache to the web UI
python -m collector      # incremental collection
python maintain.py       # README + stats rebuild
```

How synchronisation works:

1. Every entry point (`app.py`, `collector.do_collect`, `maintain.*`, `scripts/fetch_*`) calls `data_artifacts.ensure_cache_local()` before reading or writing the cache. This downloads the latest revision from HF (if missing or stale) and records the current HF head as the `parent_commit` for the upcoming write. `scripts/fetch_abstracts.py` additionally calls `data_artifacts.ensure_progress_local()` to mirror `cache/abstract_backfill_progress.jsonl.gz` from the same HF dataset, so the backfill ledger is shared across machines and runs.
2. `data_artifacts.upload_to_huggingface()` performs an atomic upload using that `parent_commit`. If another workflow pushed in between, HF rejects with HTTP 412 / "stale parent_commit"; we then re-fetch the new head, rebase locally, and retry up to `PAPERVAULT_HF_UPLOAD_MAX_ATTEMPTS` times (with exponential `PAPERVAULT_HF_UPLOAD_RETRY_BACKOFF`). `sync_cache_artifacts()` bundles both `cache.jsonl.gz` and the progress file in a single batch so they advance together. An exhausted upload failure aborts the batch and propagates an exception, so a failed cache upload can never be followed by a success-marked progress upload.
3. Each maintenance workflow has its own concurrency group (`papervault-discover`, `papervault-collect`, `papervault-backfill`, `papervault-readme`) with `cancel-in-progress: false`, preventing cross-workflow queue replacement. Collect, Backfill and README rebuilds must also acquire the shared Git-ref HF writer lock through `scripts/maintenance_lock.py`: lock waiting runs in a separate job so the processing job (360 minutes for Backfill, 330 for Collect/README) is not shortened, release is lease-protected and runs even on failure, and stale locks expire after 12 hours. Discovery does not write HF and does not take this lock. Direct commits use `scripts/commit_automated_changes.py`; HF `parent_commit` optimistic locking remains a fallback, not a substitute for serialising workflow snapshots.
4. Direct maintenance commits **exclude** `cache/cache.jsonl.gz` and `cache/abstract_backfill_progress.jsonl.gz` (`AUTO_*_FILES` / explicit `--paths`) and only commit small progress / metadata files (`cache/collect_progress.json`, `cache/readme_meta.json`, `docs/...`, `pics/...`, `README.md`, `README.en.md`). `cache/readme_meta.json` in particular must stay committed: it is the source of the README "recent update" brief (`last_update` / `new_papers` / `new_conferences`) and the five-entry recent-publication table (`recent_publications`, with per-edition `new_papers` identity-diff evidence and `paper_count` totals), so a readme-only run of `python maintain.py` re-renders from whatever snapshot git holds — if it goes stale, the brief regresses to an old date and an inflated new-paper count.
5. **Chaining multiple backfill passes locally**: `ensure_cache_local` / `ensure_progress_local` with `refresh=True` (the default for every `scripts/fetch_*` entry point) **overwrite the local file with the HF remote copy at startup**. Therefore, when running several backfill segments back-to-back with `--no-sync`, every segment after the first MUST also pass `--offline` (or each segment must sync before the next starts) — otherwise the next segment's startup refresh silently discards the previous segment's unsynced local results. (Incident 2026-10-20: ~970 springer-filled abstracts were wiped this way and had to be re-fetched.) Long-running manual `sync_cache_artifacts()` calls should also be wrapped in `timeout` — an HF upload has been observed stalling mid-transfer with no error.

### Abstract backfill progress (JSONL.gz, append-friendly)

`cache/abstract_backfill_progress.jsonl.gz` replaces the legacy
`cache/abstract_backfill_progress.json` (which was a ~14 MB pretty-printed JSON
tracked via Git LFS). The new format:

- First line is a metadata header (`{"_meta": true, "schema": "abstract_backfill_progress/v4", ...}`).
  Schema v4 (introduced 2026-Q2) adds a standardised `reason` enum on
  failed records (`REASON_ENUM` in `scripts/fetch_abstracts.py` is the
  single source of truth: `no_doi`, `doi_not_found`, `empty_abstract`,
  `rate_limited`, `timeout`, `network`, `title_mismatch`, `venue_index`,
  `delegated_to_specialised_fetcher`, `no_abstract_available`) so the
  diagnostic dashboards can bucket failures by root cause instead of by raw
  exception text. Legacy v3 records (`reason=null`) are still readable
  and treated as pre-schema-v3 legacy data by the analysers.
- Each subsequent line is one record: `{"url": ..., "status": ..., "source": ..., "chars": ..., "attempts": ..., "ts": ..., "reason": ...}`.
- Same `url` written multiple times — the latest write wins (event-sourcing).
  `load_progress()` collapses to `{url: latest_record}` in memory.
- `save_progress()` appends only diffs since the previous save (cheap on hot
  loops). When the physical line count grows past `live * COMPACTION_RATIO`
  (default 2.0), the file is atomically rewritten via `.tmp` + `os.replace`,
  trimming history back to one line per live URL.
- The file is synchronised to / from Hugging Face exactly like `cache.jsonl.gz`
  (same `parent_commit` optimistic-lock contract).

A one-shot migrator is provided:

```bash
python scripts/migrate_progress_to_jsonl.py            # cache/*.json -> cache/*.jsonl.gz
python scripts/migrate_progress_to_jsonl.py --dry-run  # just report counts
```

### One-time migration from Git LFS

If you are upgrading an existing checkout that still has the LFS-tracked cache:

```bash
# 1) Make sure you have a recent local copy before disconnecting from LFS
ls -lh cache/cache.jsonl.gz

# 2) Pull the new branch / commit that removes LFS tracking, then:
git lfs untrack "cache/cache.jsonl.gz"   # already done in .gitattributes
git rm --cached cache/cache.jsonl.gz     # stop tracking in git index (keeps local file)

# 3) Upload the local copy to Hugging Face once to seed the authoritative repo
python -c "from data_artifacts import sync_cache_artifacts; sync_cache_artifacts(commit_message='Initial migration from Git LFS')"

# 4) From now on, the local copy is git-ignored and synced via HF only.
```

> Note: GitHub LFS bandwidth is **not** consumed any more after the migration. CI runners no longer call `git lfs pull`; they download the cache directly from HF.

### Frontend

```bash
cd web-vue

# Install dependencies (requires Node.js >= 20.19.0)
npm install

# Start development server
npm run dev
```

The Vite dev server runs on `http://localhost:8080` and proxies `/api` to the backend (target controlled by `VUE_APP_BASE_URL`).

**Environment Files:**
- `.env.development` - Development environment variables
- `.env.production` - Production environment variables
- Vite reads variables with `VITE_` or `VUE_` prefix (see `envPrefix` in `vite.config.ts`).

### Build for Production

```bash
cd web-vue
npm run build          # runs `type-check` + `build-only` in parallel
```

This builds the frontend into `static/dist/` at the project root, which Flask serves directly. The build also emits gzipped assets via `vite-plugin-compression2`. For production, run `gunicorn --config gunicorn.conf.py app:app`, or use `docker build -t papervault .` to build the combined frontend/backend image.

Other frontend scripts:
- `npm run type-check` - run `vue-tsc --noEmit`
- `npm run lint` - ESLint + Prettier auto-fix
- `npm run preview` - preview the production build locally

## Key Commands

| Command | Description |
|---------|-------------|
| `python app.py` | Start Flask backend server (binds to `HOST:PORT`, defaults `127.0.0.1:5001`) |
| `gunicorn --config gunicorn.conf.py app:app` | Start the production web server (defaults to 2 gthread workers, 4 threads each, on port 5001) |
| `docker build -t papervault .` | Build the production image, including the Vue frontend and Gunicorn backend |
| `pytest -q` | Run the backend test suite (`tests/`). For CI parity also export `PAPERVAULT_OFFLINE=1` so the cache loader skips HF |
| `python -m collector` | Run collector to update `cache/cache.jsonl.gz` (equivalent to the legacy `python collector.py`; the collector was refactored into the `collector/` package) |
| `python maintain.py` | Update README conference list & stats from config files |
| `python maintain.py collect` | Incrementally collect papers for new conferences and update README. Supports `--soft-timeout N` for graceful timeout handling |
| `python maintain.py force` | Force full cache rebuild and README update |
| `python scripts/fetch_abstracts.py` | Multi-source abstract backfill (domain fetchers → concurrent Crossref / Semantic Scholar / OpenAlex DOI lookups → arXiv title fallback). OpenAlex uses `mailto` plus optional `OPENALEX_API_KEY` Bearer authentication. On DOI-chain failure for `doi.org` URLs it follows the redirect once and re-dispatches the final landing page to the domain-fetcher registry (e.g. Springer LNCS / ISCA DOIs; disable with `--no-doi-redirect`). Last resort: direct `.pdf` URLs are downloaded (≤8MB, first 3 pages) and their Abstract section extracted with pdfminer (disable with `--no-pdf-fallback`). Three mutually-exclusive dedicated passes retry previously-failed records: `--s2-batch` (failed `doi.org` URLs via S2 `/paper/batch`, ≤500 DOIs/request), `--s2-title-match` (failed non-DOI long-tail hosts via S2 `/paper/search/match` with ≥0.85 title + ±1 year gates) and `--openalex-title` (same gates via OpenAlex `/works?search.title=` at 3 rps, evaluating up to 10 candidates and rebuilding the inverted-index abstract; the excluded-host set drops `ndss-symposium.org` whose pages carry no abstract). All three honour `--max-papers` / `--soft-timeout` / `--chunk-size` / `--dry-run` / `--no-sync` / `--offline` and the optional `S2_API_KEY` / `OPENALEX_API_KEY` env vars as appropriate. Title-match dry-runs log HIT/MISS reasons; request-level rate-limit/timeout/network failures do not increment per-paper `attempts`. Supports `--phase`, `--conf`, `--chunk-size`, `--retry-failed` |
| `python scripts/fetch_openreview_abstracts.py` | OpenReview-targeted abstract backfill (v2 batch API with v1 fallback). Supports `--conf`, `--year`, `--limit`, `--chunk-size`, `--dry-run` |
| `python scripts/fetch_cvf_abstracts.py` | CVF Open Access metadata/abstract/code backfill. Default scans every valid cached `*_paper.html` URL, including existing special-track records. Local `--sync-official` syncs only confirmed-conf main-conference listings, expands legacy date pages, canonicalizes URLs, merges by unique normalized title (DOI preferred), and fetches details only for new or still-empty abstracts; per-conference metadata failures are isolated and reported with a nonzero exit; it never expands the workflow conference set. Supports `--conf`, `--year`, `--limit`, `--concurrency`, `--dry-run`, `--retry-failed`, `--soft-timeout`, `--offline`, `--no-sync` |
| `python scripts/fetch_acl_abstracts.py` | ACL/EMNLP/NAACL/EACL/COLING abstract backfill without PDF downloads; substantive failure progress is uploaded even on zero-fill runs, but timestamp-only rewrites are skipped. Batches `ACL:<Anthology ID>` through Semantic Scholar (≤500 papers/request) with title gates, then bounded OpenAlex and optional S2 title-match fallbacks; five consecutive transient errors trigger a circuit breaker. Optional official `anthology+abstracts.bib.gz` pass adds publisher abstracts/DOI metadata with a daily local cache; optional `--parquet` uses ACL-OCL structured metadata with exact ID + title/year gates (requires `pyarrow`, not scheduled). Supports `--conf`, `--year`, `--limit`, `--retry-failed`, `--soft-timeout`, `--dry-run`, `--offline`, `--no-sync`, `--skip-bibtex`, `--skip-s2`, `--skip-openalex`, `--s2-title`, `--parquet`, `--refresh-bibtex` |
| `python scripts/fetch_miccai_openaccess.py` | MICCAI main-conference Open Access collection (title/authors/abstract/dedicated code field) for the current 2024+ site. Merges old DBLP records by URL then unique exact-title keys (NFKC/casefold/punctuation cleanup plus Springer inline-graphic prefix and common LaTeX formatting removal), prefers known DOI URLs, and preserves unmatched satellite records. Dry-run by default; `--write` applies atomically with a local backup. Supports `--year`, `--limit`, `--concurrency`, `--offline`, `--no-sync` |
| `python scripts/fetch_ijcai_openaccess.py` | IJCAI main-proceedings collection/backfill from official per-paper JSON (HTML fallback; never PDF). Saves atomic local snapshots under `.cache/ijcai/`, supports fully offline `--replay`, fetches details only for new/empty-abstract main papers, preserves satellite records, and checks normalized title + author overlap before merging. Dry-run by default; `--write` applies atomically with a local backup. Supports `--year`, `--limit`, `--concurrency`, `--refresh`, `--offline`, `--no-sync` |
| `python scripts/fetch_code_links.py` | Extract GitHub code links from collected abstracts. Supports `--year`, `--retry-failed` |
| `python scripts/sync_mlnlp_code_links.py import\|export\|repair\|repair-resources --repo <clone> --report <json>` | Bidirectional code-link sync restricted to the 60 editions linked by the MLNLP repository's supported-conference table. Stable paper IDs (OpenReview / ACL / arXiv / DOI / publisher URL) precede same-edition unique exact-title matching; imports fill only empty `paper_code` and reject multi-repository ambiguity, exports treat upstream papers with empty code cells as existing and append only missing papers, and ambiguous / non-repository / anomalously clustered links are excluded. Uploading import/repair writes requires an online HF parent commit; offline runs must pass `--no-sync`. `repair` is intentionally scoped to the two demonstrated ICLR mass-assignment clusters: abstract/upstream-consistent assignments are kept, a single valid upstream replacement is used, and unverifiable assignments return to `#`. `repair-resources` separately removes the six reviewed generic paper-list/tool repositories and never keeps them based on an abstract citation; import/export also reject these repositories to prevent reintroduction. Supports `--dry-run`, `--offline`, `--no-sync`, `--check-links`, `--exclusions`; import/export also accept repeatable `--venue` |
| `python scripts/fetch_pwc_backfill.py` | Offline backfill of empty abstracts/code links from `pwc-archive/papers-with-abstracts` + `pwc-archive/links-between-paper-and-code` (2025-07 snapshots). Conservative exact-key matching (arXiv ID → OpenReview ID → normalized URL with identity query parameters `id` / `doid` / `doi` / `arnumber` / `piid` / `cfid` preserved and tracking/download parameters ignored → unique normalized title with year guard). `--code-only` skips the abstract dataset and never modifies abstracts. Supports `--dry-run`, `--report`, `--conf`, `--no-upload`, `--code-only` |
| `python scripts/fetch_pwc_api_backfill.py` | Online Papers with Code Beta API backfill for empty abstracts/code links. `POST /papers/lookup` resolves ≤500 papers/request by arXiv ID or exact alphanumeric title fingerprint (no fuzzy matching); repository details are fetched only when `code_repository_count > 0`. Sequential ~1 rps with `Retry-After` support, official-first then stars repository selection, no overwrite of existing fields. Resumes through HF-backed `cache/pwc_backfill_progress.jsonl.gz`. Supports `--conf`, `--year`, `--chunk-size` (≤500), `--max-papers`, `--soft-timeout`, `--retry-failed`, `--force`, `--dry-run`, `--offline`, `--no-sync` |
| `python scripts/cleanup_cache_dedupe.py` | One-shot cache dedupe by `(conf, paper_url)` — reuses `collector._merge_paper_record` so semantics stay in lockstep with the collector |
| `python scripts/cleanup_cache_frontmatter.py` | One-shot removal of front-matter and whole-proceedings records using shared title forms + venue-index/DOI structural evidence (Springer book DOI without chapter suffix, ACM bare publication/citation ID, IEEE bare conference DOI or conhome, plus ACL author indexes, companion volumes, tutorial-abstract collections, posters/demonstrations and legacy whole-conference titles). Enriched whole volumes are included; chapter DOIs, individual workshop papers and real tutorials/reports are preserved. Dry-run by default (`--write` applies, atomic `.tmp`+`os.replace` with `.bak`); `--review` prints the full deletion list; progress ledger untouched. Supports non-empty `--conf` scoping (empty values are rejected before any write), `--no-sync` / `--offline` |
| `python scripts/migrate_progress_to_jsonl.py` | Migrate legacy `abstract_backfill_progress.json` to the JSONL.gz format (`--dry-run` to preview) |
| `python scripts/sync_hf_readme.py` | Render cache statistics and the bilingual publication catalog (official full names, categories, homepages, search links, paper/code counts and years) into `docs/HF_README.md`, then push the Hugging Face dataset root README; ModelScope derives its platform-specific card from the rendered result |
| `python scripts/sync_modelscope.py` | Mirror `README.md`, `cache/cache.jsonl.gz`, optional `.gitattributes` and the four `pics/stats/*.svg` charts from a pinned HF commit, and generate the non-empty `PaperVault.py` streaming loader locally before uploading to ModelScope `master`; predeclares exact LFS rules for the cache and charts so ModelScope does not rewrite `.gitattributes` after upload; replaces HF-only YAML/Viewer/Parquet/progress content with ModelScope `text` / `license` / `configs` metadata and `ms-hub` / `modelscope_hub` download and update sections. Skips unchanged files by size/SHA-256, validates gzip/JSONL and remote metadata, and never deletes target files. Requires `MODELSCOPE_API_TOKEN`; supports `--dry-run`, `--work-dir`, `--max-workers`, `--source-repo`, `--target-repo` |
| `python scripts/repair_wayback_urls.py` | **Manual-only legacy tool; all GitHub Actions entry points were retired after PR #233 because title-only matching cannot reliably establish work identity.** Repairs `web.archive.org`-wrapped dead paper URLs via OpenAlex → Crossref `query.bibliographic` → arXiv title search (`--source auto` default). Gates: title ratio ≥0.90, year ±1 for fuzzy matches only (≥0.98 skips; arXiv requires ≥0.98 and skips year). Dry-run by default; `--write` applies only after manual review. Supports `--max-papers`, `--soft-timeout`, `--no-sync`, `--offline`; honours optional `OPENALEX_API_KEY`. Write mode saves `cache/wayback_repair_checkpoint.json` every 250 attempted URLs and on graceful stop, syncs it to HF, resumes only unattempted URLs next run, and resets after a full pass. Cache upload is verified before checkpoint upload |
| `python scripts/audit_wayback_repair.py` | Manual audit/remediation companion for wayback-repair migration-log entries. Compares the *actual* titles behind new URLs (Crossref direct lookup for `doi.org`, arXiv `id_list` batches for `arxiv.org`, other hosts → unverifiable) using normalised pure ratio ≥0.90; matching titles alone do not prove identity, so inspect authors/venue/version before any write. Report at `docs/wayback_repair_audit.md`. `--revert` (dry-run unless `--write`) rolls back FAIL entries using the pre-repair HF cache revision; `--offline` / `--no-sync` supported |
| `python scripts/capture_screenshot.py` | Regenerate `pics/screenshot/web.jpg` via Playwright (requires backend on :5001 and Vite dev server on :8080). Supports `--url`, `--output`, `--width`, `--height`, `--scale`, `--quality` |
| `python -m discovery.generate_conf` | Generate / merge discovered conference configs |
| `cd web-vue && npm run dev` | Start frontend dev server (Vite, :8080, proxies `/api` to the backend) |
| `cd web-vue && npm run build` | Build frontend for production (runs `type-check` + `build-only` in parallel) |
| `cd web-vue && npm run type-check` | `vue-tsc --noEmit` |
| `cd web-vue && npm run lint` | ESLint + Prettier auto-fix |
| `cd web-vue && npm run lint:check` | ESLint in CI mode (`--max-warnings 0`, no auto-fix) |
| `cd web-vue && node --test src/utils/__tests__/queryDsl.test.mjs` | Run the zero-dependency `node:test` regression suite for the query DSL parser |

## Code Conventions

- **Python**: Follow PEP 8. Use type hints where practical. Prefer module-level constants and `pathlib.Path` for filesystem operations (see `data_artifacts.py`).
- **Backend layout**: New endpoints **must** be added as Flask blueprints under `papervault/api/v1/*`, mounted in `papervault/api/v1/__init__.py:register_blueprints` (**not** in `create_app` directly). Validate inputs with **Pydantic v2** schemas in `papervault/schemas.py`; raise `papervault.errors.ApiError` (or let `werkzeug.exceptions.HTTPException` propagate) so the unified JSON envelope handler picks it up — never `return jsonify({"error": ...}), 400` ad hoc. Read settings via `current_app.extensions["settings"]` or `get_settings()`; do **not** import `os.environ` inside handlers.
- **Publication metadata**: `conf/publication_series.json` is the single source of truth for category ordering, official full names and homepages, shared by `maintain.py`, `/api/v1/publications`, the server-rendered `/publications` catalog and the HF/ModelScope dataset card rendered by `scripts/sync_hf_readme.py`. Add newly discovered series here; runtime fallback to the acronym and “其他 / Others” keeps collection unblocked. Preserve the registry in the production Docker image and the coverage tests in `tests/test_publication_catalog.py`. `scripts/check_publication_links.py` and the weekly `publication_links.yml` workflow check homepage health: HTTP 404/410 and TLS failures are broken; 401/403/429 are anti-bot blocks; 5xx/timeouts/connection errors are transient and do not fail the run.
- **AI / LLM code**: Vendor SDK calls live in `papervault/services/ai_clients.py` only. Adding a new provider is a *catalog* change (`papervault/services/ai_providers.py`) — do not introduce a third dispatcher. When adding a preset, mirror it in `web-vue/src/constants/aiProviders.ts` (camelCase) and update `normalizeProviderPreset` in `web-vue/src/api/ai.ts` only if the wire schema itself grows.
- **Abstract fetchers**: Adding a new publisher = one new module under `papervault/services/abstract_fetchers/<host>.py` that subclasses `Fetcher`, declares its `allowed_hosts` / `source`, and is registered in `abstract_fetchers/__init__.py:FETCHER_REGISTRY`. Do **not** open a second dispatcher or bypass the registry. Any "Abstract" label stripping (heading + inline label) **must** go through `_http.strip_abstract_label` (first-match by default, `all_matches=True` when the template emits duplicates) — do not open-code `re.sub` / lambdas per fetcher. Every new fetcher **must** ship at least one real-page fixture under `tests/fixtures/abstract_fetchers/` and one regression case in `tests/test_abstract_fetchers.py`; layout variants (modern vs legacy, short-modern → legacy fallback, meta-only pages, non-article path guards) each get their own fixture so a template change fails a specific test rather than the whole suite.
- **Vue/TypeScript**: Use Composition API with `<script setup>` syntax. Component names use PascalCase. Element Plus components and icons are auto-imported (no manual imports needed for most usage). `auto-imports.d.ts` and `components.d.ts` are generated by `unplugin-*` and **must not** be hand-edited.
- **API Endpoints**: All backend API routes are versioned under `/api/v1/*` in production (proxied via Vite's dev server in development). Legacy `/api/search` and `/api/get_guess_you_like` have been removed — do not re-introduce unversioned endpoints.
- **Query DSL**: User-visible search syntax (Smart Search box and Advanced Search builder) is defined in `web-vue/src/utils/queryDsl.ts` + `fields.ts`; any change to the grammar or field set **must** be paired with a new case in `web-vue/src/utils/__tests__/queryDsl.test.mjs` to prevent the kind of regression that the existing suite already pins down (e.g. `AU="Xiaowen Jiang"` → empty-result). The builder ⇄ text conversion is `buildDsl` (rows → text) and `parseDslToRows` (text → rows); the row model only covers flat AND/OR/NOT chains of term/list/range leaves — nested groups / NEAR / leading NOT degrade to a single raw-text topic row with `supported: false` (semantics preserved, rows not individually editable). Count-only callers (e.g. the saved-query preview) must go through `dslToCountPlan` + `combineLegCounts` (single coarse param set, or one param set per top-level OR leg — legs carrying a text `q` merge with `Math.max` as they are usually heavily-overlapping synonyms, legs on other fields are summed; the decision is per leg, never a plan-wide switch; a plan with no narrowing params yields "unknown", never an unfiltered whole-corpus count) — never forward raw DSL text as the backend `q` param (it is a plain substring AND filter and would zero out), and never AND a top-level OR into one `q` (a lower bound that collapses to 0 for synonym merges). The displayed count is an approximation and is labelled "约/~" in the UI. Any change to either direction **must** keep their round-trip tests green. OR-merge helpers for AI-picked keywords are isolated in `web-vue/src/utils/queryMerge.ts` and reused by `AiSearchDialog` / `AiSuggestPanel`.
- **Per-user server data**: Mutable per-user state (saved search queries) lives in the dedicated `users.sqlite3` via `papervault/services/user_store.py:UserStore` (lazily mounted on `app.extensions["user_store"]`), **never** in `papers.sqlite3` (read-only, atomically rebuilt). New per-user endpoints reuse the `require_user` decorator in `papervault/api/v1/saved_queries.py` (identity = OAuth `provider:id`, admin session → `admin:<username>`). Frontend login state must come from the shared `web-vue/src/composables/useAuth.ts` — do not re-fetch `/v1/auth/me` per component.
- **AI secrets on the frontend**: The API key entered on the Settings page lives in **sessionStorage** (wiped when the tab closes); non-secret knobs (provider / base URL / model / temperature / max_keywords / max_tokens) live in **localStorage**. The split is enforced by `web-vue/src/utils/aiSettings.ts` — do not mix the two.
- **Environment Variables**: Frontend variables must use `VITE_` or `VUE_` prefix (configured in `vite.config.ts`).
- **Imports/Resolvers**: The `@` alias points to `web-vue/src`.

## API Surface (v1)

All endpoints are mounted under `/api/v1` by `papervault/app.py:create_app` (via `papervault/api/v1/__init__.py:register_blueprints`). The legacy unversioned routes (`/api/search`, `/api/get_guess_you_like`) have been deleted; do **not** re-introduce them.

| Method & Path | Handler | Request | Response |
|---------------|---------|---------|----------|
| `GET /api/v1/healthz` | `papervault/api/v1/health.py` | — | `{ "status": "ok", "papers": int, "confs": int }` (forces `PaperRepository.ensure_loaded()`) |
| `GET /api/v1/confs` | `papervault/api/v1/confs.py` | — | `{ "items": ConfOut[], "total": int }` with `ConfOut = { name, total, years: [{year, count}] }` |
| `GET /api/v1/publications` | `papervault/api/v1/publications.py` | — | `{ "items": PublicationOut[], "total": int }`; each item contains `name`, `full_name`, `category_zh`, `category_en`, `homepage`, `paper_count`, `code_count`, `years`. The same service powers the server-rendered bilingual `/publications` catalog with semantic HTML and JSON-LD |
| `GET /api/v1/papers` | `papervault/api/v1/papers.py` | Query params validated by `PaperSearchParams` (Pydantic v2): `q?`, `field?∈{title,author,any}` (default `title`), `conf?` (repeatable / comma-separated), `since?`, `until?` (1900–2100), `author?`, `sort?∈{±year,±conf,±title}` (default `-year`), `page?≥1`, `size?≥1` (capped at `settings.max_page_size`, default `50`). **The backend does NOT parse the DSL**: `q` is an AND-ed substring filter over title/abstract, so DSL text must first be split client-side — `splitForBackend` (main search) or `dslToCoarseParams` (count-only callers such as the saved-query preview) hoist `q`/`author`/`conf`/`since`/`until`, and residual OR/NOT/NEAR clauses are evaluated client-side | `{ "items": PaperOut[], "meta": PageMeta }` |
| `POST /api/v1/suggest` | `papervault/api/v1/suggest.py` | JSON body validated by `SuggestRequest`: `{ "query": str (1–200), "provider"?, "base_url"?, "model"?, "api_key"?, "protocol"?∈{openai-compatible,anthropic}, "temperature"?∈[0,2], "max_keywords"?∈[1,50], "max_tokens"?∈[1,4096] }` | `SuggestResponse = { keywords: string[], timecost_ms: float, model: str, provider: str, protocol: str }` |
| `GET /api/v1/ai/providers` | `papervault/api/v1/suggest.py:list_providers` | — | `{ "items": ProviderPreset[] }` — the shipped catalog: `openai`, `deepseek`, `anthropic`, `qwen`, `glm`, `stepfun`, `infron`, `custom` |
| `POST /api/v1/ai/rerank` | `papervault/api/v1/ai.py` | JSON body validated by `RerankRequest`: `{ "query": str (1–200), "paper_ids": string[] (1–300), "provider"?, "base_url"?, "model"?, "api_key"?, "protocol"?, "temperature"? }`. Duplicates in `paper_ids` are collapsed while preserving order | `RerankResponse = { ordered: [{paper_id, score∈[0,1]}], skipped_ids: string[], timecost_ms, model, provider, protocol }` — stale ids surface in `skipped_ids`; if every id is stale the endpoint short-circuits without invoking the LLM |
| `GET /api/v1/saved_queries` | `papervault/api/v1/saved_queries.py` | Login required (`require_user`; identity = OAuth `provider:id` or admin session) | `{ "items": SavedQueryOut[], "total": int }` with `SavedQueryOut = { id, name, dsl, last_count, created_at, updated_at }`, newest update first |
| `POST /api/v1/saved_queries` | `papervault/api/v1/saved_queries.py` | JSON body validated by `SavedQueryCreateIn`: `{ "name": str (1–80), "dsl": str (1–2000), "last_count"?: int ≥ 0 \| null }` | 201 `SavedQueryOut`; 403 `QUOTA_EXCEEDED` past `settings.saved_queries_max_per_user` |
| `PATCH /api/v1/saved_queries/<id>` | `papervault/api/v1/saved_queries.py` | JSON body validated by `SavedQueryUpdateIn` (all of `name` / `dsl` / `last_count` optional, at least one required; explicit `last_count: null` clears the stored count) | Updated `SavedQueryOut`; 404 when missing or owned by another user |
| `DELETE /api/v1/saved_queries/<id>` | `papervault/api/v1/saved_queries.py` | — | `{ "deleted": true }`; 404 when missing or owned by another user |

Errors from any route are normalised by `papervault.errors.register_error_handlers` into a unified envelope `{ "error": { "code": str, "message": str, "details"?: any } }` (HTTP status is preserved on the response). `ApiError` / `NotFoundError` / `UpstreamError` are first-class; raw `HTTPException`s have their `name` upcased into `code` and unexpected exceptions degrade to `INTERNAL_ERROR` / 500. The independent request-id is attached to logs and the `X-Request-Id` response header by `papervault.logging` middleware — it is **not** embedded in the JSON body. Non-`/api/` GET requests fall through to a SPA history fallback that serves `static/dist/index.html`.

### AI dispatch layer

- `papervault/services/ai_clients.py` owns the two SDK adapters: `call_openai_compatible` (via the `openai` SDK, with a `json_mode` fallback path for providers that reject `response_format`) and `call_anthropic` (via the `anthropic` SDK, normalising a trailing `/v1` off `base_url` and passing `extra_body={"thinking": {"type": "disabled"}}` so StepFun's `step_plan` doesn't burn the entire `max_tokens` budget on internal reasoning).
- `papervault/services/ai_providers.py` publishes the `ProviderPreset` catalog. Each preset records `protocol` (`openai-compatible` | `anthropic`), `base_url`, `model`, `note` and the three env-var names (`env_key_var`, `env_base_var`, `env_model_var`) that seed defaults. Adding a new vendor requires exactly one entry in `_PRESETS` — the FE picks it up from `GET /api/v1/ai/providers`.
- `papervault/services/suggest.py` and `papervault/services/rerank.py` share the same provider-resolution helper (`_resolve_provider`, imported from `services.suggest`). Any resolution / retry / logging change lands in one file.

## Data Sources

The collector fetches paper metadata from:
- [ACL Anthology](https://aclanthology.org/) - NLP conferences
- [OpenReview](https://openreview.net/) - ICLR, NeurIPS
- [OpenAccess.thecvf](https://openaccess.thecvf.com/) - CVPR, ICCV, WACV
- [NeurIPS Proceedings](https://papers.nips.cc/) - NeurIPS, MLSys
- [MICCAI Open Access](https://papers.miccai.org/) - MICCAI main-conference papers on the current 2024+ site, including abstracts and explicitly listed code repositories; DBLP records are retained for older years and satellite events
- [IJCAI Proceedings](https://ijcai.org/all_proceedings/) - IJCAI main conferences from 1969 onward; automatic discovery excludes special-track paths, while official per-paper JSON/HTML supplies abstracts without PDF downloads and existing satellite records remain intact
- [DBLP](https://dblp.org/) - 30+ mixed venues

Abstract backfill sources (`scripts/fetch_abstracts.py`):
- [Crossref](https://www.crossref.org/) (by DOI)
- [Semantic Scholar](https://www.semanticscholar.org/) (by DOI; the dedicated ACL pass also batches by `ACL:<Anthology ID>` for all venue series)
- [arXiv](https://arxiv.org/) (by title)
- [OpenAlex](https://openalex.org/) (by DOI)

Domain-specific abstract fetchers (`papervault/services/abstract_fetchers/`):
The DOI/title chain above is preceded by a host-routed fetcher registry
(`FETCHER_REGISTRY` in `papervault/services/abstract_fetchers/__init__.py`)
that scrapes conference publisher pages directly. This is the fast path
for URLs that never had a DOI (JMLR / ISCA / early AAAI issues) and
avoids sending the DOI chain a request it will only ever reject. If no
fetcher claims the URL the dispatcher returns
`AbstractResult(ok=False, reason="no_abstract_available")` and the DOI
chain takes over. Currently registered hosts:

- [ACL Anthology](https://aclanthology.org/) (`aclanthology.org`)
- [PMLR](https://proceedings.mlr.press/) (`proceedings.mlr.press` — ICML / AISTATS / UAI …)
- [JMLR](https://jmlr.org/) (`jmlr.org` — both modern `<p class="abstract">` and legacy v1..v5 heading-sibling layouts)
- [ISCA Archive](https://isca-archive.org/) (`isca-archive.org` — Interspeech / Odyssey; no `<meta name="description">` fallback so truncated snippets never enter the cache)
- [AAAI OJS](https://ojs.aaai.org/) (`ojs.aaai.org` and legacy `aaai.org/ojs/…/article/view/<id>` — path-segment guarded so non-article `aaai.org` pages short-circuit before the network call)
- [IJCAI](https://ijcai.org/) (`ijcai.org`)
- [VLDB](https://vldb.org/) (`vldb.org`)
- [CEUR-WS](https://ceur-ws.org/) (`ceur-ws.org`)
- [SpringerLink](https://link.springer.com/) (`link.springer.com` — LNCS / MICCAI chapters and journal articles; reached both directly and via the DOI redirect dispatch. Sends a self-identifying bot UA: the site's F5 bot defence serves a JS challenge to browser-like UAs but full HTML to non-browser ones)
- [USENIX](https://www.usenix.org/) (`usenix.org` — both the pre-2020 layout and the modern Drupal layout share the `field-name-field-paper-description` container)
- [NDSS Symposium](https://www.ndss-symposium.org/) (`ndss-symposium.org` — legacy `/ndss20xx/<slug>-paper/` and modern `/ndss-paper/<slug>/` pages)

Code links are enriched via regex extraction from abstracts (`scripts/fetch_code_links.py`) and through the [Papers with Code public Beta API](https://paperswithcode.co/docs/api) (`scripts/fetch_pwc_api_backfill.py`). The online pass uses anonymous read-only access, batches up to 500 exact arXiv/title lookups, fetches repositories only when advertised, sends sequential rate-limited requests and never overwrites existing fields. This Beta is a reimplementation of the deprecated API with no uptime SLA, so it supplements rather than replaces the regex and offline-snapshot channels.

`scripts/sync_mlnlp_code_links.py` also imports direct repository links from [MLNLP-World/Top-AI-Conferences-Paper-with-Code](https://github.com/MLNLP-World/Top-AI-Conferences-Paper-with-Code) and exports PaperVault-only papers back to that repository. Its manifest is derived from the upstream supported-conference README table (60 editions); stable paper identifiers and same-edition unique exact titles are the only automatic matching mechanisms. Import mode never overwrites non-empty PaperVault code fields, and reverse exports quarantine ambiguous or anomalously clustered repository assignments. The separate `repair` mode may change only the two explicitly blocked ICLR repository clusters and requires abstract evidence or an unambiguous current-upstream mapping to keep/replace a value.

A further offline enrichment source is the archived Papers with Code snapshot on Hugging Face ([pwc-archive/papers-with-abstracts](https://huggingface.co/datasets/pwc-archive/papers-with-abstracts) and [pwc-archive/links-between-paper-and-code](https://huggingface.co/datasets/pwc-archive/links-between-paper-and-code), both frozen at the 2025-07 final public snapshot). `scripts/fetch_pwc_backfill.py` joins them onto the cache with conservative exact-key matching (arXiv ID / OpenReview ID / normalized URL / globally-unique normalized title guarded by venue year) and only fills fields that are still empty.

## CI/CD Workflows

| Workflow | Trigger | Action |
|----------|---------|--------|
| `ci.yml` | Push / PR on application, frontend, dependency, and container-build files / Manual | Three parallel jobs: **backend** runs `pytest -q` with `PAPERVAULT_OFFLINE=1`; **frontend** runs `npm run type-check` + `npm run lint:check` on Node 20.19.0; **docker** builds the production image. The only quality gate that fails PRs |
| `discover_and_update.yml` | Daily schedule / Manual | Auto-discovers conference configs, commits them directly to `main`, then explicitly dispatches collection when configs changed |
| `docker-publish.yml` | Push to `main` on application/container paths, version tags / Manual | Builds and publishes multi-architecture images to GHCR; the Kubernetes CronJob follows the main digest (see deploy/README.md) |
| `collect_papers.yml` | Monthly (15th 16:00 UTC) / Manual / Push on `conf/*_conf.json` / Explicit dispatch from Discovery | Incrementally collects papers with per-URL progress tracking and soft-timeout graceful save; commits progress and rendered artifacts directly to `main` |
| `backfill_abstracts.yml` | Every 6 hours (UTC 01:00/07:00/13:00/19:00) / Manual | Backfills missing abstracts (main pass ≤220 minutes; 345-minute step budget plus a 15-minute overhead reserve), runs dedicated CVF (≤20 minutes) and all-series ACL Anthology-ID (≤20 minutes, no PDF) passes, runs a bounded online PWC abstract + repository pass (≤5000 papers / 15 minutes, based on the first production run's 1000 papers in 171 seconds), re-scans GitHub code links, and commits only the progress report directly to `main` (statistics are regenerated by Collect/README workflows) |
| `update_readme.yml` | Daily (00:20 UTC) / Manual (`workflow_dispatch`) | Refreshes both GitHub READMEs and statistics from the latest HF cache every day, syncs the HF README with its bilingual publication catalog, and commits rendered artifacts directly to `main`; manual `force` mode rebuilds the cache |
| `sync_modelscope.yml` | Daily (03:37 UTC) / Manual (`workflow_dispatch`, optional dry-run) | Mirrors the main cache, optional `.gitattributes`, four README charts and the non-empty `PaperVault.py` loader to `youngfish42/PaperVault` on ModelScope, with a ModelScope-specific README derived from the pinned HF card (ModelScope `text` / `license` / `configs` metadata, no HF-only YAML/Viewer/progress content). Skips unchanged files and verifies remote size/SHA-256. Reads HF without taking its writer lock and writes only ModelScope |
| `publication_links.yml` | Weekly (Monday 02:37 UTC) / Manual | Checks every publication homepage with bounded concurrency and retries; fails on confirmed 404/410/TLS errors and reports anti-bot responses and transient network failures separately |

There are eight GitHub Actions workflows in total: one **quality-gate** workflow (`ci.yml`), five **data-mutation / maintenance** workflows, one container publication/deployment workflow (`docker-publish.yml`), and one read-only publication-link health check (`publication_links.yml`). All Python jobs use **Python 3.10**. The collected `cache/cache.jsonl.gz` is **always** synced to the Hugging Face dataset repo named by `PAPERVAULT_HF_REPO_ID` (HF is now the authoritative store; Git no longer ships this file). The four HF maintenance workflows use separate concurrency groups so a long-running workflow cannot cancel another workflow's queued run. Collect, Backfill and README rebuilds share the `scripts/maintenance_lock.py` Git-ref lock to serialise HF snapshots; `parent_commit` optimistic locking remains the fallback for local writers. The ModelScope mirror has its own concurrency group and reads a pinned HF revision without joining that writer lock. Because a `GITHUB_TOKEN` push does not trigger more workflows, Discovery explicitly dispatches Collect after changing `conf/*_conf.json`.

Discovery, Collect, Backfill and README run summaries are generated by `scripts/generate_run_summary.py` and appended to `$GITHUB_STEP_SUMMARY`. Summaries contain concise latest-run metrics and a workflow-run link, are capped at 8,000 characters, and limit optional details to 15 items × 120 characters. Keep these limits and the relevant run metrics in sync when changing workflow summaries or their underlying count semantics. The ModelScope mirror writes its own concise source-revision, file-count and byte-count summary from `scripts/sync_modelscope.py`.

### Retired Wayback automation and manual rollback

The scheduled `wayback_repair.yml` workflow and the manual `wayback-repair` job in `backfill_abstracts.yml` were removed after PR #233. Title-only matching could not reliably distinguish generic front-matter titles, same-title editions, or the original venue version, and HF writes occurred before PR review. No GitHub Actions workflow now invokes `repair_wayback_urls.py`; the repair and audit scripts remain only for supervised manual use.

For historical repair rollback:

1. **HF dataset is a plain git repo** — each repair push is an ordinary commit. Clone it (`git clone https://<user>:<HF_TOKEN>@huggingface.co/datasets/<repo_id>`), then `git revert <commit>` when that will not discard later independent cache changes, and pull the cache locally again via `ensure_cache_local(refresh=True)`.
2. **Precise per-record undo** — `cache/wayback_repair_log.jsonl` records `{old_url, new_url, action, abstract_filled}` mappings on the main or `auto-wayback-repair` branches; historical workflow artifacts retain additional copies. Use `audit_wayback_repair.py` as an aid, but verify authors, venue and version rather than trusting its title-only verdict, and keep repeated reverts idempotent.
3. **Manual resume state** — if a supervised manual repair run is ever resumed after a rollback, reset or delete `cache/wayback_repair_checkpoint.json` so restored Wayback URLs are not skipped.

## License

This project is licensed under the GNU General Public License v3.0. See [LICENSE](LICENSE) for details.

The original project [MLNLP-World/AI-Paper-Collector](https://github.com/MLNLP-World/AI-Paper-Collector) is also licensed under GPL v3.0. When modifying or distributing this project, ensure compliance with GPL v3 requirements including preservation of copyright notices and attribution.
