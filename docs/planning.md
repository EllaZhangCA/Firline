# Can we fill the whole order?

On December 11, **82 overdue orders can be packed from stock**. The first
shortfall is due that day. For Main Street Market order
`de9a5575-66ce-4c5f-ba9e-02d317e45ac9`, two baskets have shipped and
one Peppermint Lovers Basket remains. After earlier allocations, its recipe
needs two more packs of candy canes (`PART001`). An expedited delivery of
those two packs makes this order packable without displacing another one.

The base plan uses the December 11 inventory snapshot and confirmed orders.
For January orders, a shortage shows what happens **if nothing arrives**.
The crew still needs staff and carrier capacity to ship on time.

## Recalculate the queue

1. Start with open and partially shipped sales orders placed by December 11.
   For each active line, subtract the quantities shipped or delivered by the
   snapshot date. Link `salesShipmentLines.OrderLineId` to `salesOrderLines.ID`
   and check the parent order and product. Zero-quantity dispatches subtract
   zero. Sixteen of the 120 partially shipped headers have no units remaining.
   That leaves 400 open and 104 partial orders, totaling 916 baskets.
2. Expand each remaining basket using the primary, single-level BOM in units
   of Each. Sum common parts across lines. Missing recipes, incompatible units
   on demand, ambiguous shipment links or missing dates produce an unknown
   order. Unknown orders take no stock.
3. Sort by committed ship day, falling back to the requested ship day. Break
   ties by order ID. Count an order as late when that day precedes the
   planning date. Use the later of those dates for shelf life. Advancing the
   date ages the same stock and backlog while dispatch history stays frozen.
4. At `LOC-WARE-001`, consider only positive whole units with a known lot ID
   and expiry strictly **after** ship day plus 21 calendar days. Pick earliest
   expiry first, breaking ties by lot ID. Split across lots as needed.
5. Reserve in memory only if **all** remaining baskets in an order fit.
   Otherwise record each component gap and leave stock for the next order.
   Bottleneck counts overlap. Summed unit gaps are per-order observations,
   unsuitable as a purchase quantity because several blocked orders may
   depend on the same unreserved units.

## Compare decisions

| Scenario on December 11 | Ready | Blocked | Newly blocked | Newly ready |
|---|---:|---:|---:|---:|
| Snapshot only | 173 | 331 | — | — |
| Hold the earliest eligible PART001 lot | 170 | 334 | 4 | 1 |
| Hold the earliest eligible PART004 lot | 162 | 342 | 11 | 0 |
| Expedite Main Street Market's missing pair | 174 | 330 | 0 | 1 |
| Receive Harvest Hollow shipment 5b2b1e26 | 268 | 236 | 9 | 104 |

A hold removes one lot and reruns the entire queue. With fewer candy canes,
some larger orders fail to fit, leaving enough material for a different order.
The stock page marks the held lot and recommends the next eligible one.
The JSON link always returns the original inventory.

Each call list entry tests one shipment against the original plan. Receiving
the full truck replaces any open test. For shipment 5b2b1e26, earlier orders
can now use gingerbread that nine later orders need.

An expedite supplies only the selected order's gaps at its turn, assuming
those extra units meet the shelf-life cutoff. The pick list labels them
`EXPEDITE` with no physical lot or known expiry. Recompute downstream orders
because the newly packed order may use other scarce stock. If a hold is
also active, the expedite comparison keeps the same lot on hold in both runs.

## Minimum load

If Sam can get only part of a shipment, which products should he request?
The call list starts with a full truck. Every eligible lot already on the
shelf comes before the truck, regardless of expiry. Only accepted whole
orders consume stock. Firline records how many units each accepted pick
takes from the truck, grouped by product, and which order uses the last one.

Replay the queue with just these amounts. At each step every previously
accepted order can still take its original picks. A previously blocked
order cannot gain stock by reducing the shipment. The crew gets the same
order IDs. One unit below a positive minimum, the last order that needed
that component loses its pick. A later order might then use that stock.
The total alone cannot prove that the same stores are covered.

For Harvest Hollow shipment `5b2b1e26`, compare [the minimum](images/minimum.png)
with 228 packs of candy canes and no cookies. Order `81e74160` for Hearthside
Gifts drops out. It needs two packs and only one remains. At 229 packs,
the original 268 orders are covered again, with nine displaced from the
starting plan. This is the minimum for the same picks under Firline's
priority rule. It does not optimize over alternative picking sequences.

## Verify locally

From the project root, use Python 3.10 or newer.

```sh
python setup.py data
python -m unittest discover -s tests -p test_planning.py -v
```

[The reconciliation test](../tests/test_planning.py) independently subtracts
all recorded dispatches from all sales lines, then tracks individual units
in expiry order. It checks every order's component gaps in the base case and
both hold cases. The synthetic cases also demonstrate a rescue displacing
another order. These checks use CSV inputs and require no running SCO instance.
