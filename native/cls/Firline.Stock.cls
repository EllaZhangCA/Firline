/// Lot exposure measured in original inventory units, never summed across SKUs.
Class Firline.Stock Extends %Persistent
{
Property LotUID As %String [ Required ];
Property SKU As %String [ Required ];
Property Expires As %String;
Property Units As %Numeric;
Property Held As %Numeric;
Property Available As %Numeric;
Index ByLot On LotUID [ Unique ];
}
