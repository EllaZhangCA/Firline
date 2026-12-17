/// One row per external observation. Keep the incident link after recovery.
Class Firline.Observation Extends %Persistent
{
Property ReadingUID As %String [ Required ];
Property Warehouse As %String [ Required ];
Property ObservedAt As %String [ Required ];
Property RelativeHumidity As %Numeric;
Property Focus As %String;
Property Incident As %String;
Property Decision As %String;
Index ByReading On ReadingUID [ Unique ];
}
