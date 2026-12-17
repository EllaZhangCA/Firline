/// One fact per purchase order due by the snapshot. Never one fact per shipment.
Class Firline.Receipt Extends %Persistent
{
Property PurchaseUID As %String [ Required ];
Property Supplier As %String [ Required ];
Property SupplierLabel As %String;
Property DueOn As %String;
Property CompletedOn As %String;
Property Outcome As %String [ Required ];
Property Cohort As %String [ InitialExpression = "Due" ];
Property OrderCount As %Integer [ InitialExpression = 1 ];
Property OnTimeCount As %Integer;
Property OnTimeScore As %Integer;
Index ByPO On PurchaseUID [ Unique ];
}
