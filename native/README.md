# Native SCO analytics

Run `python setup.py sco` from the repository root. The bootstrap loads SC_Data, installs the classes in this directory and verifies the results. Use only the dedicated local Compose project. The installer enables analytics for `/csp/sc` in that container. It adds an adapterless business service to the running SC production, or starts `Firline.ReplayProduction` when the production is stopped. No change to the host's IRIS services is needed.

## Review the result

1. Open the [Firline dashboard](http://127.0.0.1:53843/csp/sc/_DeepSee.UserPortal.DashboardViewer.zen?DASHBOARD=Firline/Warehouse.dashboard&WORKLISTS=0&RESIZE=0) with a local SCO account. The portal route is **SC → Analytics → User Portal → Firline → Warehouse**. Compare the supplier scores, receipt outcomes, units held by SKU and simulated readings. Open a cell's detail listing for the linked IDs. The browser desk exposes purchase lines and receipts by PO.
2. Query the [supplier KPI](http://127.0.0.1:53843/api/SC/scbi/v1/kpi/values/FirlineOTD?expandDimension=supplier) and [latest humidity KPI](http://127.0.0.1:53843/api/SC/scbi/v1/kpi/values/FirlineRH). Alternatively run `python setup.py verify` for an authenticated comparison against the SC_Data export and the current weather reading.
3. On a fresh replay, [inspect FL-RH-W01](http://127.0.0.1:53843/api/SC/scdata/v1/issues/FL-RH-W01). Advance the external station from the desk. W02 and W03 keep the same issue, W04 closes it, and W05 opens FL-RH-W05. A failed read cannot close an issue. Refresh the current reading to retry a failed synchronization.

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

The native build, four dashboard panels, SCBI read-backs and W01–W05 issue lifecycle were tested against SCO Community Edition 2026.1-1.7.3 on Docker Desktop for Windows (Linux containers, x86-64). The integration targets one local operator. It is unsuitable for multiple writers or public hosting with CE credentials.

The implementation follows the [analytics API](https://docs.intersystems.com/supplychain20261/csp/docbook/DocBook.UI.Page.cls?KEY=SCAPI_kpi), [issue API](https://docs.intersystems.com/supplychain20261/csp/docbook/DocBook.UI.Page.cls?KEY=SCAPI_issue), [business service interface](https://docs.intersystems.com/supplychain20261/csp/docbook/DocBook.UI.Page.cls?KEY=EGDV_adv) and [IRIS BI folder deployment](https://docs.intersystems.com/supplychain20261/csp/documatic/%25CSP.Documatic.cls?CLASSNAME=%25DeepSee.UserLibrary.Container&LIBRARY=%25SYS).
