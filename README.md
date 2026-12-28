# Firline · CrunchCo dispatch

**TL;DR** Ask Harvest Hollow for 229 packs of candy canes. On the Dec 11 snapshot, those packs alone cover the same 268 orders as the whole truck. That’s 104 newly covered orders and nine that lose their gingerbread. Firline shows Sam which stores to call before promising ship dates.

[Try Firline in your browser](https://ellazhangca.github.io/Firline/) · [Watch the SCO demo (1:33)](https://ellazhangca.github.io/Firline/firline-sco-demo.mp4) · [Install with SCO](https://github.com/EllaZhangCA/Firline#install-with-sco) · [Test results](https://github.com/EllaZhangCA/Firline/blob/main/docs/verification.md)

**Try it in a minute.** Open **Call list → Test receipt** on the first truck. Choose **Use minimum**. The cookies can wait. Click **Test 228** and open **Hearthside Gifts** to see where the last pack goes. **Restore 229** brings the order back.

The online demo runs the [same allocation engine](https://github.com/EllaZhangCA/Firline/blob/main/planning.py) on the public CrunchCo snapshot in your browser. No login. Each tab gets a fresh weather replay. Use the SCO install below for IRIS REST, the native dashboard and persistent issues.

![How much of the truck does the crew need to pack the same 268 orders?](https://raw.githubusercontent.com/EllaZhangCA/Firline/main/docs/images/minimum.png)

## The Dec 11 shift

Stock covers all 82 overdue orders. In **Dispatch**, open **Pick list** for Northpoint Foods’ last basket. Then open **First shortage** and choose **Test extra stock** for the two packs of candy canes Main Street Market needs. The ready count rises to 174. Choose **Clear**.

Harvest Hollow’s truck had a Dec 8 ETA and a Dec 16 delivery promise. In the [**Call list**](https://github.com/EllaZhangCA/Firline/blob/main/docs/images/calls.png), choose **Test receipt** for shipment `5b2b1e26`. Its 280 packs of candy canes and 270 packs of butter sugar cookies let earlier orders take gingerbread from later ones.

Under **Displaced**, check Hilltop General Store order `acae8c74`. It’s now three packs short for Dec 24. Choose **Clear**.

| Page | What to try | What to look for |
| --- | --- | --- |
| **Stock** | Look up [gingerbread cookies](https://github.com/EllaZhangCA/Firline/blob/main/docs/images/lots.png) (`PART004`). Choose **Test hold** on lot `7c6c1fec`. | Jan 1 is too soon, exactly 21 days away. Holding the first eligible lot (93 units expiring Jan 4) affects [11 orders](https://github.com/EllaZhangCA/Firline/blob/main/docs/images/hold.png). |
| **Suppliers** | Select Golden Oven Bakery. Find [PO `bd62c1bf`](https://github.com/EllaZhangCA/Firline/blob/main/docs/images/receipt.png). | Cocoa arrived on time on Nov 22. Peppermint bark came a day later, making the whole order late. |
| **Humidity** | On a fresh replay, choose **Refresh**, **Simulate outage**, then **Refresh** again. | The [log](https://github.com/EllaZhangCA/Firline/blob/main/docs/images/humidity.png) starts at 06:00 EST with 78% humidity. Issue `FL-RH-W01` stays open through the outage. |

Switch pages with **1**–**4** or the warehouse map. The humidity slider previews readings without advancing the station.

## Install with SCO

Tested in Chrome with InterSystems Supply Chain Orchestrator (SCO) Community Edition `2026.1-1.7.3` and the CSV preview. Screenshots show SCO.

Use a clean checkout, Python 3.10+, Linux containers and Docker Compose v2+. Allow 10 GB of Docker storage, free ports 53842–53844 and access to GitHub, InterSystems Container Registry and Docker Hub.

Check that `docker version` lists a server and `docker compose version` works. Run beside [compose.yaml](https://github.com/EllaZhangCA/Firline/blob/main/compose.yaml), using `python3` if needed. Stop on errors.

```sh
python setup.py start
```

Check the ID counts, `PART004` SQL results, weather receipt and verification message. SCO mode reads `SC_Data` at startup and queries IRIS for lots, with no CSV fallback.

Open [Firline](http://127.0.0.1:53842) and choose [**SCO dashboard**](http://127.0.0.1:53843/csp/sc/_DeepSee.UserPortal.DashboardViewer.zen?DASHBOARD=Firline/Warehouse.dashboard&WORKLISTS=0&RESIZE=0). [Five panels](https://github.com/EllaZhangCA/Firline/blob/main/docs/images/native.png) show supplier scores, deliveries, stock, humidity and weather service failures.

In a second terminal, run `python setup.py verify` for [native checks](https://github.com/EllaZhangCA/Firline/blob/main/native/README.md) covering row counts, orders, REST results, KPIs, issues, stock and dashboard registration.

### Local access and restarts

* Compose uses project `firline50` and the [official starter](https://openexchange.intersystems.com/package/sc-developer-contest-setup) image tags. Docker access is enough. No sudo or IPM required.
* The demo binds to loopback only. The database port stays internal. Setup clears initial password expiry for SuperUser and CSPSystem in this container. Override the client defaults (`SuperUser` / `SYS`) with `SCO_USER` and `SCO_PASSWORD`.
* Stop the desk with Ctrl+C. Use `docker compose stop` to preserve the database. To resume, run `docker compose start`, wait for healthy services and run `python run.py --sco`. Recreating containers loses the database and replay position.
* For a second installation use a fresh checkout and set `COMPOSE_PROJECT_NAME`, `FIRLINE_PORT`, `FIRLINE_GATEWAY_PORT` and `FIRLINE_WEATHER_PORT` in the shell before starting. Use those ports in local links and the Power BI query.
* If an import fails, run `docker compose ps` and `docker compose logs --tail 80 sco webgateway weather`. Check the failing table and `%SQL_Diag.Message` in SC. Let active loads finish before retrying. The [loader](https://github.com/EllaZhangCA/Firline/blob/main/bridge.py) maps CSV headers to installed columns, rejects unrelated rows and loads missing UIDs in dependency order.

### Install only the lot API with IPM

On a separate SCO instance with CrunchCo data and IPM, open a fresh IRIS terminal in `SC`. Check `zpm "repo -list"` first. If there are no repositories, follow the [bootstrap steps](https://github.com/EllaZhangCA/Firline/blob/main/docs/ipm.md#install-in-the-sc-namespace). Run `zpm "install firline-lots"` and check `zpm "list"` for version 1.1.0. From the checkout run `python ipm/check.py --port 53843`. Expect 93 units from lot `7c6c1fec`. The [installation guide](https://github.com/EllaZhangCA/Firline/blob/main/docs/ipm.md) also covers a stock SCO container and [offline installation](https://ellazhangca.github.io/Firline/firline-lots-1.1.0.tgz).

## Run the CSV preview

Run beside `setup.py` with Python 3.10+. Setup fetches 17 files from GitHub. The preview then runs offline with the standard library.

```sh
python setup.py data
python -m unittest discover -v
python run.py
```

Open [Firline](http://127.0.0.1:53842). The preview serves simulated weather on `127.0.0.1:53845` with a separate history. Press Ctrl+C before switching to [SCO](https://github.com/EllaZhangCA/Firline#install-with-sco).

## How Firline allocates stock

The Dec 11, 2026 snapshot leaves 916 unshipped baskets. Firline [allocates stock](https://github.com/EllaZhangCA/Firline/blob/main/docs/planning.md) in ship date order only when every remaining basket fits. The 38 forecast rows reserve nothing.

**Lot choice.** Use positive stock with more than 21 local calendar days left on the shipping date. Pick the earliest expiry first, then the lowest lot ID. A known item with no eligible lot returns HTTP 200 with `lot: null`. Invalid dates or item IDs return 400. Compare [preview JSON](http://127.0.0.1:53842/api/lots?item=PART004&asOf=2026-12-11) with [IRIS REST](http://127.0.0.1:53843/firline/lots/PART004?asOf=2026-12-11) and the [Embedded Python code](https://github.com/EllaZhangCA/Firline/blob/main/iris/Firline/LotAPI.cls).

**Call order.** Firline tests [56 shipments](http://127.0.0.1:53842/api/calls?asOf=2026-12-11) with an ETA by Dec 11. Each trial starts from the original plan and uses eligible stock first. Rank by net orders gained, then fewer displaced orders, earlier ETA and shipment ID. Harvest Hollow and Cocoa Ridge both net 95 orders. The shipment ID breaks the tie.

**Minimum load.** Existing lots come first. Firline keeps a count of every pack picked from the simulated truck. Those counts reproduce the same set of ready orders under this allocation rule. Try one fewer and the last order using that component can no longer take its full pick. [Receipt calculations and limits](https://github.com/EllaZhangCA/Firline/blob/main/docs/planning.md#minimum-load)

**If the crew has already started picking**, open the [Power BI report](https://github.com/EllaZhangCA/Firline/blob/main/bi/README.md) and select **No displacement**. Prairie Crunch Snacks can add 58 orders without taking stock from any of the original 173. Each row tests one truck against the same starting inventory.

## How supplier delivery is scored

[Firline](https://github.com/EllaZhangCA/Firline/blob/main/engine.py) matches active purchase lines to receipts by line UID, order, supplier and product. Count each PO once. One late, short or missing line fails the order. Surplus on another line cannot cover it. Exclude future deadlines, invalid records and missing or conflicting promises.

| Deadline across six suppliers | On time | Due by Dec 11 | Rate |
| --- | ---: | ---: | ---: |
| Supplier promise | 672 | 1,277 | 52.6% |
| Buyer request | 1,006 | 1,267 | 79.4% |

SCBI rounds the promised-date score to 53%. At startup Firline checks the raw counts against each supplier’s receipts and shows one decimal place. Buyer dates come from purchase orders.

## Task 3 — Data Integration in SCO

A separate [weather container](https://github.com/EllaZhangCA/Firline/blob/main/weather.py) serves [36 simulated outdoor readings](https://github.com/EllaZhangCA/Firline/blob/main/data/harrisburg.json). Setup installs a hand-coded IRIS interoperability service without the Workbench generator.

1. The [installer](https://github.com/EllaZhangCA/Firline/blob/main/native/cls/Firline.Loader.cls) registers `Firline.WeatherService` in the SC production. The [HTTP client](https://github.com/EllaZhangCA/Firline/blob/main/climate.py) fetches the current reading.
2. The [adapterless business service](https://github.com/EllaZhangCA/Firline/blob/main/native/cls/Firline.WeatherService.cls) receives it through `ProcessInput`, checks the warehouse and timestamp, then writes it once to [Firline.Observation](https://github.com/EllaZhangCA/Firline/blob/main/native/cls/Firline.Observation.cls). See the [IRIS service reference](https://docs.intersystems.com/supplychain20261/csp/docbook/DocBook.UI.Page.cls?KEY=EGDV_adv#:~:text=adapterless%20business%20service).
3. The [FirlineClimate cube](https://github.com/EllaZhangCA/Firline/blob/main/native/cls/Firline.ObservationCube.cls) reads the table. The [FirlineRH KPI](https://github.com/EllaZhangCA/Firline/blob/main/native/kpis.json) returns the latest humidity. The [SCO client](https://github.com/EllaZhangCA/Firline/blob/main/native/install.py) checks the KPI before each change and reads the issue back through the SCO Data API. Issues open at 75% or higher and close below 70%.

From W01, choose **Next reading** four times. W02 and W03 keep the first issue open. W04 closes it at 67%. W05 opens `FL-RH-W05` at 75%. Run `python setup.py verify`, then compare the five observations on the [native dashboard](https://github.com/EllaZhangCA/Firline/blob/main/docs/images/native.png) with the [issue log](https://github.com/EllaZhangCA/Firline/blob/main/docs/images/humidity.png). The replay ends at W36.

**Is the station still reporting?** Choose **Simulate outage**, then **Refresh**. The issue stays open, the failure count increases by one and the weather service records the recovery. The [native dashboard](https://github.com/EllaZhangCA/Firline/blob/main/native/README.md#weather-service-errors) groups failures by cause.

## Limits and tests

Advancing to Jan 31, 2027 ages the same stock and backlog. Earlier inventory is unavailable. Recipes use one level and whole units (`Each`). The call ranking assumes a full load. Partial receipts use the quantities you enter. Both assume the new stock stays fresh through the last pick.

“Ready” covers stock availability. The warehouse still needs staff and a carrier. Tests change the plan on screen, leaving the inventory records intact. A humidity alert prompts an inspection.

After data setup, `python -m unittest discover -v` covers calculations, HTTP and offline SCO contracts. An [independent stock ledger](https://github.com/EllaZhangCA/Firline/blob/main/tests/test_planning.py) checks every order in three scenarios.

For the optional Chrome test, start at W01. In another terminal with Node 22, install Playwright and choose one test below.

```sh
npm install --prefix .local/qa https://registry.npmjs.org/playwright-core/-/playwright-core-1.56.1.tgz --ignore-scripts --no-audit --no-fund
```

| Mode | Browser test |
| --- | --- |
| CSV | `node tests/browser.cjs 53842 .local/screens` |
| SCO | `node tests/browser.cjs 53842 .local/screens --sco` |

Both tests advance to W05. The SCO test closes the first issue and opens another. Rerun `python setup.py verify` in SCO and compare [expected counts](https://github.com/EllaZhangCA/Firline/blob/main/docs/verification.md).

To repeat the browser checks on SCO at W05 without advancing the replay, run `node tests/browser.cjs 53842 .local/screens --sco --read-only`. This mode blocks all writes from the browser.

### Browser trial

To check the [hosted demo](https://ellazhangca.github.io/Firline/), run `node tests/trial.cjs https://ellazhangca.github.io/Firline/` after installing the browser test dependency. The test visits twice with separate histories and checks desktop and mobile layouts. For a local build run `python setup.py data`, then `python demo/build.py` into an empty `.local/site/Firline` and `python -m http.server 53864 --bind 127.0.0.1 --directory .local/site`. Open [the local trial](http://127.0.0.1:53864/Firline/). The worker loads Pyodide from jsDelivr and reads a verified subset of the public contest files. [Credits](https://github.com/EllaZhangCA/Firline/blob/main/demo/NOTICE.txt)

## Sources and license

Setup downloads the pinned [CrunchCo dataset](https://github.com/isc-chlangle/sc-developer-contest-setup/tree/90f15b90705043aab2cd79092db925acc3604a62) and [gateway files](https://github.com/intersystems-community/sco-community-setup-example/tree/6e0119435e209739f59cb325ce68c5f5433b1f76) into `.local`. It normalizes line endings before checking SHA-256 hashes. [Workbench reference](https://github.com/intersystems-community/sco-workbench/tree/2e003fbb2f98327d1b5c00f7d922e74fb4e9c4a8) · [MIT license](https://github.com/EllaZhangCA/Firline/blob/main/LICENSE)

The [warehouse map](https://github.com/EllaZhangCA/Firline/blob/main/web/yard.js) uses illustrative rack positions and truck counts. Local fonts use the SIL Open Font License for [IBM Plex Sans](https://github.com/EllaZhangCA/Firline/blob/main/web/fonts/Plex-OFL.txt), [IBM Plex Mono](https://github.com/EllaZhangCA/Firline/blob/main/web/fonts/Mono-OFL.txt) and [Barlow Condensed](https://github.com/EllaZhangCA/Firline/blob/main/web/fonts/Barlow-OFL.txt).

## Bonus Table

| Bonus Title | Proof | Added |
| --- | --- | --- |
| Build Your Own Dataset | [36 synthetic readings](https://github.com/EllaZhangCA/Firline/blob/main/data/harrisburg.json) · [New observation table](https://github.com/EllaZhangCA/Firline/blob/main/native/cls/Firline.Observation.cls) · [Cube using the table](https://github.com/EllaZhangCA/Firline/blob/main/native/cls/Firline.ObservationCube.cls) · [KPI](https://github.com/EllaZhangCA/Firline/blob/main/native/kpis.json) · [Replay](https://github.com/EllaZhangCA/Firline/blob/main/docs/images/humidity.png) | + |
| Business Intelligence Visualization | [Power BI project](https://github.com/EllaZhangCA/Firline/blob/main/bi/Firline.pbip) · [SCO connection and filter](https://github.com/EllaZhangCA/Firline/blob/main/bi/README.md) · [All shipments](https://github.com/EllaZhangCA/Firline/blob/main/docs/images/powerbi.jpg) · [Zero displacement](https://github.com/EllaZhangCA/Firline/blob/main/docs/images/powerbi-filtered.jpg) | + |
| Embedded Python | [IRIS REST class](https://github.com/EllaZhangCA/Firline/blob/main/iris/Firline/LotAPI.cls) · [Inventory query](https://github.com/EllaZhangCA/Firline/blob/main/firline_lots.py) · [Verified lot](https://github.com/EllaZhangCA/Firline/blob/main/docs/images/lots.png) | + |
| Docker Container Usage | [Compose](https://github.com/EllaZhangCA/Firline/blob/main/compose.yaml) · [Install with SCO](https://github.com/EllaZhangCA/Firline#install-with-sco) · [Warehouse task](https://github.com/EllaZhangCA/Firline#the-dec-11-shift) · [Native dashboard](https://github.com/EllaZhangCA/Firline/blob/main/docs/images/native.png) | + |
| IPM Package Deployment | [Registry · firline-lots](https://pm.community.intersystems.com/packages/firline-lots) · [Install and verify](https://github.com/EllaZhangCA/Firline/blob/main/docs/ipm.md) · [Version 1.1.0 archive](https://ellazhangca.github.io/Firline/firline-lots-1.1.0.tgz) · [Manifest](https://github.com/EllaZhangCA/Firline/blob/main/module.xml) | + |
| Online Demo | [Run the snapshot demo](https://ellazhangca.github.io/Firline/) · No credentials · [First shipment](https://github.com/EllaZhangCA/Firline#the-dec-11-shift) · [Browser test](https://github.com/EllaZhangCA/Firline/blob/main/tests/trial.cjs) | + |
| Implement an InterSystems Community Idea | [DPI-I-772](https://ideas.intersystems.com/ideas/DPI-I-772) · [Weather service failures by cause](https://github.com/EllaZhangCA/Firline/blob/main/native/README.md#weather-service-errors) · [Production cube](https://github.com/EllaZhangCA/Firline/blob/main/native/cls/Firline.ServiceCheckCube.cls) · [Outage](https://github.com/EllaZhangCA/Firline/blob/main/docs/images/outage.png) · [SCO dashboard](https://github.com/EllaZhangCA/Firline/blob/main/docs/images/native.png) | + |
| Find a Bug in Supply Chain Orchestrator | [#126, forecast discards 90 units when only 60 remain](https://github.com/intersystems-community/sco-bug-reports/issues/126) · [#127, forecast sends 50 units to the wrong warehouse](https://github.com/intersystems-community/sco-bug-reports/issues/127) · Both reports include clean-container steps and Data API checks on SCO CE 1.7.3. | + |
| Complete the Survey | Submitted the [SCO participant questionnaire](https://forms.cloud.microsoft/r/AGuRKF5Jpn) for [Firline](https://openexchange.intersystems.com/package/Firline). | + |
| First Article on Developer Community | [Simplified Chinese original](https://cn.community.intersystems.com/post/%E9%85%8D%E9%BD%90%E5%90%8C%E4%B8%80%E6%89%B9%E8%AE%A2%E5%8D%95%EF%BC%8C%E5%A6%82%E4%BD%95%E5%8F%8D%E6%8E%A8%E6%AF%8F%E4%B8%AA-sku-%E7%9A%84%E6%9C%80%E5%B0%8F%E8%A1%A5%E8%B4%A7%E9%87%8F%EF%BC%9F) · Firline uses SCO orders and inventory lots to find the minimum delivery per SKU for the same 268 orders. Submitted for moderation Dec 27. | + |
| Second Article on Developer Community | [English translation](https://community.intersystems.com/post/how-do-you-find-minimum-quantity-each-sku-needed-fill-same-orders) · Linked to the original through the Developer Community translation form. Submitted for moderation Dec 27. | + |
| Video | [Monday dispatch in SCO (1:33, MP4)](https://ellazhangca.github.io/Firline/firline-sco-demo.mp4) · Sam tests a partial delivery and checks which order drops off the pick list at 228 packs. | + |
