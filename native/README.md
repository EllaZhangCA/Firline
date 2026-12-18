# Native SCO analytics

Run `python setup.py sco` from the repository root. The bootstrap loads SC_Data, installs the classes in this directory and verifies the results. Use only the dedicated local Compose project. The installer enables analytics for `/csp/sc` in that container. It adds an adapterless business service to the running SC production, or starts `Firline.ReplayProduction` when the production is stopped. No change to the host's IRIS services is needed.

## Review the result

1. Open the [Firline dashboard](http://127.0.0.1:53843/csp/sc/_DeepSee.UserPortal.DashboardViewer.zen?DASHBOARD=Firline/Warehouse.dashboard&WORKLISTS=0&RESIZE=0) with a local SCO account. The portal route is **SC → Analytics → User Portal → Firline → Warehouse**. Compare the supplier scores, receipt outcomes, units held by SKU and simulated readings. Open a cell's detail listing for the linked IDs. The browser desk exposes purchase lines and receipts by PO.
2. Query the [supplier KPI](http://127.0.0.1:53843/api/SC/scbi/v1/kpi/values/FirlineOTD?expandDimension=supplier) and [latest humidity KPI](http://127.0.0.1:53843/api/SC/scbi/v1/kpi/values/FirlineRH). Alternatively run `python setup.py verify` for an authenticated comparison against the SC_Data export and the current weather reading.
3. On a fresh replay, [inspect FL-RH-W01](http://127.0.0.1:53843/api/SC/scdata/v1/issues/FL-RH-W01). Advance the external station from the desk. W02 and W03 keep the same issue, W04 closes it, and W05 opens FL-RH-W05. A failed read cannot close an issue. Refresh the current reading to retry a failed synchronization.

## Weather service errors

The fifth panel implements [Community Idea DPI-I-772](https://ideas.intersystems.com/ideas/DPI-I-772). If humidity still reads 78% after a failed poll, Sam can see when the feed last worked and whether to inspect the weather link or the SCO integration.

1. In **Humidity**, note the check count, latest successful check and issue ID. Choose **Simulate outage**. A real HTTP 503 adds one `unavailable` error. The issue and observation stay unchanged.
2. Choose **Refresh**. The count rises again and the last success advances. The failure remains in the totals. A repeat of the same reading adds no observation or issue.
3. Reload **Weather service / checks by outcome** on the native dashboard. Compare its rows with the [SCBI breakdown](http://127.0.0.1:53843/api/SC/scbi/v1/kpi/values/FirlineFeedChecks?expandDimension=outcome). On a new installation, setup and first desk launch each contribute one successful check. With the two steps above, expect three successes and one failure, or 25% of four checks.

For each attempt the client sends a separate outcome message through [the SC business service](cls/Firline.WeatherService.cls). This also covers failures before a weather record reaches SCO. [ServiceCheck](cls/Firline.ServiceCheck.cls) retains a service name, retry token, actual UTC completion time, category and counters. Observation time stays on the simulated warehouse clock. The [cube](cls/Firline.ServiceCheckCube.cls) groups attempts by service and outcome. The `FirlineFeedChecks` KPI selects the weather service. Counts cover the lifetime of this local SC instance. A telemetry interruption marks the counts stale and queues the unacknowledged metadata for retry on the next check. A replayed token cannot count twice.

| Outcome | Meaning |
|---|---|
| `ok` | Reading accepted, KPI and issue state reconciled |
| `unavailable` | Feed connection or HTTP failure, including the outage exercise |
| `invalid` | Invalid response, stale sequence or conflicting reading |
| `sync` | SCO ingestion, KPI, issue or local state synchronization failed |

```sql
SELECT Outcome, COUNT(*) AS Checks, SUM(ErrorCount) AS Errors, MAX(EndedUTC) AS LastCheck
FROM Firline.ServiceCheck
WHERE ServiceName = 'Firline.WeatherService'
GROUP BY Outcome
```

## What each number means

* The installer stages one derived fact per due, scorable purchase order and one per warehouse lot from `engine.load_sco()`. These are projections of the December 11 snapshot. Scenario controls in the desk never write stock or move this cutoff. Refreshing replaces only the derived receipt and stock rows.
* `FirlineOTD` uses the `FirlineDelivery` cube. Its numerator is the count of on-time POs, its denominator the due cohort. The dashboard independently averages a 0 or 100 score over those same facts. The loaded snapshot yields 672 of 1,277. SCO 1.7.3 returns a whole percentage in `value` (53). Firline shows one decimal (52.6%) and verifies `details.rawValue` and `details.baseValue` for every supplier and the overall score. Check the counts with the SQL below.
* `FirlineInventory` holds stock through day 21 and separates items to avoid adding incompatible SKUs.
* `Firline.WeatherService` ingests the simulated HTTP reading through SC interoperability, with one latest observation. `FirlineRH` selects that observation from `FirlineClimate`. The client verifies the KPI before writing the location issue. Automatic issue generation is off to prevent per-observation duplicates. A threshold of 75% opens an episode, below 70% closes it. Issue mutations are read back via the SCO Data API, including after the analytics close operation.

```sql
SELECT Supplier, SUM(OnTimeCount) AS OnTimePOs, COUNT(*) AS DuePOs
FROM Firline.Receipt GROUP BY Supplier ORDER BY Supplier
```

## Diagnostics

Run `python -m unittest native.test_contract` for offline input, reference and API-contract tests. These tests do not compile ObjectScript. `python -m native.install` reinstalls just this layer on an already loaded local instance. Do not use that command while advancing the replay.

The native build, five dashboard panels, SCBI read-backs and W01–W05 issue lifecycle were tested against SCO Community Edition 2026.1-1.7.3 on Docker Desktop for Windows (Linux containers, x86-64). The integration targets one local operator. It is unsuitable for multiple writers or public hosting with CE credentials.

The implementation follows the [analytics API](https://docs.intersystems.com/supplychain20261/csp/docbook/DocBook.UI.Page.cls?KEY=SCAPI_kpi), [issue API](https://docs.intersystems.com/supplychain20261/csp/docbook/DocBook.UI.Page.cls?KEY=SCAPI_issue), [business service interface](https://docs.intersystems.com/supplychain20261/csp/docbook/DocBook.UI.Page.cls?KEY=EGDV_adv) and [IRIS BI folder deployment](https://docs.intersystems.com/supplychain20261/csp/documatic/%25CSP.Documatic.cls?CLASSNAME=%25DeepSee.UserLibrary.Container&LIBRARY=%25SYS).
