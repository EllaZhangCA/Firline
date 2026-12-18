Class Firline.ServiceCheckCube Extends %DeepSee.CubeDefinition [ DependsOn = Firline.ServiceCheck, ProcedureBlock ]
{
XData Cube [ XMLNamespace = "http://www.intersystems.com/deepsee" ]
{
<cube xmlns="http://www.intersystems.com/deepsee" name="FirlineChecks" sourceClass="Firline.ServiceCheck" namedFactNums="false" countMeasureName="%COUNT" defaultListing="CheckListing">
  <dimension name="ServiceD" type="data" hasAll="true">
    <hierarchy name="H1">
      <level name="ServiceName" sourceProperty="ServiceName" factNumber="2" />
    </hierarchy>
  </dimension>
  <dimension name="OutcomeD" type="data" hasAll="true">
    <hierarchy name="H1">
      <level name="Outcome" sourceProperty="Outcome" factNumber="3" />
    </hierarchy>
  </dimension>
  <measure name="Checks" sourceProperty="AttemptCount" aggregate="SUM" type="number" />
  <measure name="Errors" sourceProperty="ErrorCount" aggregate="SUM" type="number" />
  <listing name="CheckListing" listingType="table" fieldList="ServiceName,EndedUTC,Outcome,ErrorCount" />
</cube>
}
}
