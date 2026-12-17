Class Firline.StockCube Extends %DeepSee.CubeDefinition [ DependsOn = Firline.Stock, ProcedureBlock ]
{
XData Cube [ XMLNamespace = "http://www.intersystems.com/deepsee" ]
{
<cube xmlns="http://www.intersystems.com/deepsee" name="FirlineInventory" sourceClass="Firline.Stock" namedFactNums="false" countMeasureName="%COUNT" defaultListing="StockListing">
  <dimension name="SKUD" type="data" hasAll="true">
    <hierarchy name="H1">
      <level name="SKU" sourceProperty="SKU" factNumber="2" />
    </hierarchy>
  </dimension>
  <dimension name="LotUIDD" type="data" hasAll="true">
    <hierarchy name="H1">
      <level name="LotUID" sourceProperty="LotUID" factNumber="3" />
    </hierarchy>
  </dimension>
  <dimension name="ExpiresD" type="data" hasAll="true">
    <hierarchy name="H1">
      <level name="Expires" sourceProperty="Expires" factNumber="4" />
    </hierarchy>
  </dimension>
  <measure name="Units" sourceProperty="Units" aggregate="SUM" type="number" />
  <measure name="Held" sourceProperty="Held" aggregate="SUM" type="number" />
  <measure name="Available" sourceProperty="Available" aggregate="SUM" type="number" />
  <listing name="StockListing" listingType="table" fieldList="LotUID,SKU,Expires,Units,Held,Available" />
</cube>
}
}
