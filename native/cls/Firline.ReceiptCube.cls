Class Firline.ReceiptCube Extends %DeepSee.CubeDefinition [ DependsOn = Firline.Receipt, ProcedureBlock ]
{
XData Cube [ XMLNamespace = "http://www.intersystems.com/deepsee" ]
{
<cube xmlns="http://www.intersystems.com/deepsee" name="FirlineDelivery" sourceClass="Firline.Receipt" namedFactNums="false" countMeasureName="%COUNT" defaultListing="ReceiptListing">
  <dimension name="SupplierD" type="data" hasAll="true">
    <hierarchy name="H1">
      <level name="Supplier" sourceProperty="Supplier" factNumber="2" />
    </hierarchy>
  </dimension>
  <dimension name="SupplierLabelD" type="data" hasAll="true">
    <hierarchy name="H1">
      <level name="SupplierLabel" sourceProperty="SupplierLabel" factNumber="3" />
    </hierarchy>
  </dimension>
  <dimension name="OutcomeD" type="data" hasAll="true">
    <hierarchy name="H1">
      <level name="Outcome" sourceProperty="Outcome" factNumber="4" />
    </hierarchy>
  </dimension>
  <dimension name="CohortD" type="data" hasAll="true">
    <hierarchy name="H1">
      <level name="Cohort" sourceProperty="Cohort" factNumber="5" />
    </hierarchy>
  </dimension>
  <dimension name="PurchaseUIDD" type="data" hasAll="true">
    <hierarchy name="H1">
      <level name="PurchaseUID" sourceProperty="PurchaseUID" factNumber="6" />
    </hierarchy>
  </dimension>
  <measure name="Orders" sourceProperty="OrderCount" aggregate="SUM" type="number" />
  <measure name="OnTime" sourceProperty="OnTimeCount" aggregate="SUM" type="number" />
  <measure name="OTDPercent" sourceProperty="OnTimeScore" aggregate="AVG" type="number" />
  <listing name="ReceiptListing" listingType="table" fieldList="PurchaseUID,Supplier,SupplierLabel,DueOn,CompletedOn,Outcome,OnTimeCount" />
</cube>
}
}
