# Warehouse acceptance checks

Tested on Dec 18, 2026 with SCO Community Edition `2026.1-1.7.3`, Linux containers on Docker Desktop, Python 3.13 and Chrome 159. The planning snapshot is Dec 11. Check timestamps use the actual UTC clock. Screenshots show local SCO and Power BI Desktop.

| Review step | Observed result |
| --- | --- |
| [Bootstrap](../setup.py) and `python setup.py verify` | 17 source files, 30,938 rows in SC_Data. The exported order plan matched the CSV plan. |
| [Dispatch](images/board.png) | 173 of 504 orders ready. All 82 overdue orders can be picked. |
| [Call list](images/calls.png) | Testing receipt of shipment 5b2b1e26 makes 104 orders ready and displaces 9, leaving 268 ready. |
| [Partial receipt](images/minimum.png) | Compare 228 and 229 packs. The second plan covers precisely the full truck’s order IDs. The SCO and CSV queues match order by order. |
| [Power BI Desktop](../bi/README.md) | Refresh showed [all shipments](images/powerbi.jpg). [No displacement](images/powerbi-filtered.jpg) moved shipment a91f55ee to the top, with 58 gained and none lost. |
| [Stock](images/lots.png) | Embedded Python queried 9 gingerbread lots. Jan 1 is excluded. The first eligible lot, 7c6c1fec, has 93 units expiring Jan 4. |
| [Test hold](images/hold.png) | 11 orders lose their allocation. Eligible stock falls from 233 to 140. Lot 258f96f8 with 50 units moves to the front. The stored lot stays unchanged. |
| [Supplier receipts](images/receipt.png) | SCBI returned 672 on time of 1,277 due. All six supplier counts matched the receipt ledger. |
| [Humidity](images/humidity.png) | W01 through W03 kept FL-RH-W01 open. W04 closed it at 67%. W05 opened FL-RH-W05 at 75%. Checked both records in the SCO Data API. |
| [Native dashboard](images/native.png) | Five panels displayed in Chrome at 1280 × 760. PART004 shows 713 units, 480 excluded and 233 eligible. |
| [Weather connection](images/outage.png) | HTTP 503 counted as unavailable, with the last reading and issue preserved. Four checks on the native screenshot include three successes and one failure. |
| [IPM](ipm.md) | The standalone package passed six HTTP checks on a separate SCO instance without a source mount. |
| [Mobile](images/mobile.png) | The browser test covers dispatch, order details, suppliers, humidity, stock and empty results at 390 × 844. |

The [browser test](../tests/browser.cjs) checks the desk for console warnings, failed requests and unintended writes. It also verifies that inspecting future weather leaves the station unchanged. The built-in IRIS dashboard viewer was checked separately. Its request for `/csp/sc/none` returned 404. All five panels rendered. No fix to vendor files was applied.

For a reproducible run, follow [Install with SCO](../README.md#install-with-sco) on a new instance. Run the [browser test](../README.md#limits-and-tests) with `--sco` before advancing the station manually.

The W05 read-only run checks that switching the deadline keeps the same supplier and PO, Back restores the filtered order list, and a delayed order response cannot reopen an old drawer. The browser test also simulates a malformed gateway response and retries the stock lookup.
