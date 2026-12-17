# Firline · CrunchCo dispatch

**TL;DR** CrunchCo can pack 173 of 504 orders on Dec 11. If Harvest Hollow’s truck arrives, the crew can pack 104 more orders, but nine others will run short of gingerbread. Firline shows which nine and why. The new total is 268.

[Install with SCO](#install-with-sco) · [Run the CSV preview](#run-the-csv-preview) · [See the test results](docs/verification.md)

![Orders waiting to ship and the first pick of the day](docs/images/board.png)

## The Dec 11 shift

Stock covers all 82 overdue orders. In **Dispatch**, open **Pick list** for Northpoint Foods’ last basket. Then open **First shortage** and choose **Test extra stock** for the two packs of candy canes Main Street Market needs. The ready count rises to 174. Choose **Clear**.

Harvest Hollow’s truck had a Dec 8 ETA and a Dec 16 delivery promise. In the [**Call list**](docs/images/calls.png), choose **Test receipt** for shipment `5b2b1e26`. Its 280 packs of candy canes and 270 packs of butter sugar cookies let earlier orders take gingerbread from later ones.

Under **Displaced**, check Hilltop General Store order `acae8c74`. It’s now three packs short for Dec 24. Choose **Clear**.

| Page | What to try | What to look for |
| --- | --- | --- |
| **Stock** | Look up [gingerbread cookies](docs/images/lots.png) (`PART004`). Choose **Test hold** on lot `7c6c1fec`. | Jan 1 is too soon, exactly 21 days away. Holding the first eligible lot (93 units expiring Jan 4) affects [11 orders](docs/images/hold.png). |
| **Suppliers** | Select Golden Oven Bakery. Find [PO `bd62c1bf`](docs/images/receipt.png). | Cocoa arrived on time on Nov 22. Peppermint bark came a day later, making the whole order late. |
| **Humidity** | On a fresh replay, choose **Refresh**, **Simulate outage**, then **Refresh** again. | The [log](docs/images/humidity.png) starts at 06:00 EST with 78% humidity. Issue `FL-RH-W01` stays open through the outage. |

Switch pages with **1**–**4** or the warehouse map. The humidity slider previews readings without advancing the station.

## Install with SCO

Tested in Chrome with InterSystems Supply Chain Orchestrator (SCO) Community Edition `2026.1-1.7.3` and the CSV preview. Screenshots show SCO.

Use a clean checkout, Python 3.10+, Linux containers and Docker Compose v2+. Allow 10 GB of Docker storage, free ports 53842–53844 and access to GitHub, InterSystems Container Registry and Docker Hub.

Check that `docker version` lists a server and `docker compose version` works. Run beside [compose.yaml](compose.yaml), using `python3` if needed. Stop on errors.

```sh
python setup.py prepare
docker compose config --quiet
python setup.py sco
python run.py --sco
```

Check the ID counts, `PART004` SQL results, weather receipt and verification message. SCO mode reads `SC_Data` at startup and queries IRIS for lots, with no CSV fallback.

Open [Firline](http://127.0.0.1:53842) and choose [**SCO dashboard**](http://127.0.0.1:53843/csp/sc/_DeepSee.UserPortal.DashboardViewer.zen?DASHBOARD=Firline/Warehouse.dashboard&WORKLISTS=0&RESIZE=0). [Four panels](docs/images/native.png) show supplier scores, deliveries, stock and humidity.

In a second terminal, run `python setup.py verify` for [native checks](native/README.md) covering row counts, orders, REST results, KPIs, issues, stock and dashboard registration.

### Local access and restarts

* Compose uses project `firline50` and the [official starter](https://openexchange.intersystems.com/package/sc-developer-contest-setup) image tags. Docker access is enough. No sudo or IPM required.
* The demo binds to loopback only. The database port stays internal. Setup clears initial password expiry for SuperUser and CSPSystem in this container. Override the client defaults (`SuperUser` / `SYS`) with `SCO_USER` and `SCO_PASSWORD`.
* Use `docker compose stop` and `docker compose start`. Recreating containers loses the database and replay position. For another installation, stop the first and change `COMPOSE_PROJECT_NAME` in a fresh checkout.
* If an import fails, run `docker compose ps` and `docker compose logs --tail 80 sco webgateway weather`. Check the failing table and `%SQL_Diag.Message` in SC. Let active loads finish before retrying. The [loader](bridge.py) maps CSV headers to installed columns, rejects unrelated rows and loads missing UIDs in dependency order.

## Run the CSV preview

Run beside `setup.py` with Python 3.10+. Setup fetches 17 files from GitHub. The preview then runs offline with the standard library.

```sh
python setup.py data
python -m unittest discover -v
python run.py
```

Open [Firline](http://127.0.0.1:53842). The preview serves simulated weather on `127.0.0.1:53845` with a separate history. Press Ctrl+C before switching to [SCO](#install-with-sco).

## How Firline allocates stock

The Dec 11, 2026 snapshot leaves 916 unshipped baskets. Firline [allocates stock](docs/planning.md) in ship date order only when every remaining basket fits. The 38 forecast rows reserve nothing.

**Lot choice.** Use positive stock with more than 21 local calendar days left on the shipping date. Pick the earliest expiry first, then the lowest lot ID. A known item with no eligible lot returns HTTP 200 with `lot: null`. Invalid dates or item IDs return 400. Compare [preview JSON](http://127.0.0.1:53842/api/lots?item=PART004&asOf=2026-12-11) with [IRIS REST](http://127.0.0.1:53843/firline/lots/PART004?asOf=2026-12-11) and the [Embedded Python code](iris/Firline.LotAPI.cls).

**Call order.** Firline tests [56 shipments](http://127.0.0.1:53842/api/calls?asOf=2026-12-11) with an ETA by Dec 11. Each trial starts from the original plan and uses eligible stock first. Rank by net orders gained, then fewer displaced orders, earlier ETA and shipment ID. Harvest Hollow and Cocoa Ridge both net 95 orders. The shipment ID breaks the tie.

## How supplier delivery is scored

[Firline](engine.py) matches active purchase lines to receipts by line UID, order, supplier and product. Count each PO once. One late, short or missing line fails the order. Surplus on another line cannot cover it. Exclude future deadlines, invalid records and missing or conflicting promises.

| Deadline across six suppliers | On time | Due by Dec 11 | Rate |
| --- | ---: | ---: | ---: |
| Supplier promise | 672 | 1,277 | 52.6% |
| Buyer request | 1,006 | 1,267 | 79.4% |

SCBI rounds the promised-date score to 53%. At startup Firline checks the raw counts against each supplier’s receipts and shows one decimal place. Buyer dates come from purchase orders.

## Task 3 — Data Integration in SCO

A separate [weather container](weather.py) serves [36 simulated outdoor readings](data/harrisburg.json). Setup installs a hand-coded IRIS interoperability service without the Workbench generator.

1. The [installer](native/cls/Firline.Loader.cls) registers `Firline.WeatherService` in the SC production. The [HTTP client](climate.py) fetches the current reading.
2. The [adapterless business service](native/cls/Firline.WeatherService.cls) receives it through `ProcessInput`, checks the warehouse and timestamp, then writes it once to [Firline.Observation](native/cls/Firline.Observation.cls). See the [IRIS service reference](https://docs.intersystems.com/supplychain20261/csp/docbook/DocBook.UI.Page.cls?KEY=EGDV_adv#:~:text=adapterless%20business%20service).
3. The [FirlineClimate cube](native/cls/Firline.ObservationCube.cls) reads the table. The [FirlineRH KPI](native/kpis.json) returns the latest humidity. The [SCO client](native/install.py) checks the KPI before each change and reads the issue back through the SCO Data API. Issues open at 75% or higher and close below 70%.

From W01, choose **Next reading** four times. W02 and W03 keep the first issue open. W04 closes it at 67%. W05 opens `FL-RH-W05` at 75%. Run `python setup.py verify`, then compare the five observations on the [native dashboard](docs/images/native.png) with the [issue log](docs/images/humidity.png). The replay ends at W36.

## Limits and tests

Advancing to Jan 31, 2027 ages the same stock and backlog. Earlier inventory is unavailable. Recipes use one level and whole units (`Each`). Test receipts assume full delivery and freshness through the last pick.

“Ready” covers stock availability. The warehouse still needs staff and a carrier. Tests change the plan on screen, leaving the inventory records intact. A humidity alert prompts an inspection.

After data setup, `python -m unittest discover -v` covers calculations, HTTP and offline SCO contracts. An [independent stock ledger](tests/test_planning.py) checks every order in three scenarios.

For the optional Chrome test, start at W01. In another terminal with Node 22, install Playwright and choose one test below.

```sh
npm install --prefix .local/qa playwright-core@1.56.1 --ignore-scripts --no-audit --no-fund
```

| Mode | Browser test |
| --- | --- |
| CSV | `node tests/browser.cjs 53842 .local/screens` |
| SCO | `node tests/browser.cjs 53842 .local/screens --sco` |

Both tests advance to W05. The SCO test closes the first issue and opens another. Rerun `python setup.py verify` in SCO and compare [expected counts](docs/verification.md).

To repeat the browser checks on SCO at W05 without advancing the replay, run `node tests/browser.cjs 53842 .local/screens --sco --read-only`. This mode blocks all writes from the browser.

## Sources and license

Setup downloads the pinned [CrunchCo dataset](https://github.com/isc-chlangle/sc-developer-contest-setup/tree/90f15b90705043aab2cd79092db925acc3604a62) and [gateway files](https://github.com/intersystems-community/sco-community-setup-example/tree/6e0119435e209739f59cb325ce68c5f5433b1f76) into `.local`. It normalizes line endings before checking SHA-256 hashes. [Workbench reference](https://github.com/intersystems-community/sco-workbench/tree/2e003fbb2f98327d1b5c00f7d922e74fb4e9c4a8) · [MIT license](LICENSE)

The [warehouse map](web/yard.js) uses illustrative rack positions and truck counts. Local fonts use the SIL Open Font License for [IBM Plex Sans](web/fonts/Plex-OFL.txt), [IBM Plex Mono](web/fonts/Mono-OFL.txt) and [Barlow Condensed](web/fonts/Barlow-OFL.txt).

## Bonus Table

| Bonus Title | Proof | Added |
| --- | --- | --- |
| Build Your Own Dataset | [36 synthetic readings](data/harrisburg.json) · [New observation table](native/cls/Firline.Observation.cls) · [Cube using the table](native/cls/Firline.ObservationCube.cls) · [KPI](native/kpis.json) · [Replay](docs/images/humidity.png) | + |
| Business Intelligence Visualization | | |
| Embedded Python | [IRIS REST class](iris/Firline.LotAPI.cls) · [Inventory query](bridge.py) · [Verified lot](docs/images/lots.png) | + |
| Docker Container Usage | [Compose](compose.yaml) · [Install with SCO](#install-with-sco) · [Warehouse task](#the-dec-11-shift) · [Native dashboard](docs/images/native.png) | + |
| IPM Package Deployment | | |
| Online Demo | | |
| Implement an InterSystems Community Idea | | |
| Find a Bug in Supply Chain Orchestrator | | |
| Complete the Survey | | |
| First Article on Developer Community | | |
| Second Article on Developer Community | | |
| Video | | |
