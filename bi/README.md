# Who can deliver more orders without breaking existing picks?

The [Power BI Desktop project](Firline.pbip) compares 56 in-transit shipments from the Dec 11 SCO snapshot. Each row shows what would change if that truck arrived on its own. The chart shows the **best single delivery** for each supplier. Adding the rows would count the same stock and orders more than once.

## Refresh from SCO

1. Follow the [SCO setup](../README.md#install-with-sco) and leave the desk running. On the same PC, check [the local shipment feed](http://127.0.0.1:53842/api/bi). The CSV preview cannot serve the report.
2. In a recent Power BI Desktop for Windows, open `bi/Firline.pbip`. Keep both adjacent folders with the project. The checkout contains the model and report layout only.
3. Choose **Home → Refresh**. If asked for web credentials, choose **Anonymous** for `http://127.0.0.1:53842`. Power Query reads the [SCO-backed route](../run.py) on loopback. The report has no connection to the IRIS administration port.

## Make the call

[All shipments](../docs/images/powerbi.jpg) · [After filtering](../docs/images/powerbi-filtered.jpg)

With all shipments visible, Harvest Hollow and Cocoa Ridge both add 95 net orders. Either delivery lets the crew pack 104 more orders and displaces nine others.

Select **No displacement** to keep the original picks. The first remaining row should be rank 5, Prairie Crunch Snacks, shipment `a91f55ee`. It adds 58 orders with no losses. Select its bar to inspect that supplier's other shipments. Clear the selections to restore all rows.

The table retains the original call rank when filtered. **On time** is the supplier's past performance against its promised date. **Net** is orders gained minus orders displaced. To see individual orders behind a row, find the same shipment in **Dispatch → Call list** in Firline.

[Power Query and measure](Firline.SemanticModel/model.bim) · [Microsoft's Power BI project guide](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-overview)
