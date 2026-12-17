Class Firline.ObservationCube Extends %DeepSee.CubeDefinition [ DependsOn = Firline.Observation, ProcedureBlock ]
{
XData Cube [ XMLNamespace = "http://www.intersystems.com/deepsee" ]
{
<cube xmlns="http://www.intersystems.com/deepsee" name="FirlineClimate" sourceClass="Firline.Observation" namedFactNums="false" countMeasureName="%COUNT" defaultListing="ObservationListing">
  <dimension name="FocusD" type="data" hasAll="true">
    <hierarchy name="H1">
      <level name="Focus" sourceProperty="Focus" factNumber="2" />
    </hierarchy>
  </dimension>
  <dimension name="WarehouseD" type="data" hasAll="true">
    <hierarchy name="H1">
      <level name="Warehouse" sourceProperty="Warehouse" factNumber="3" />
    </hierarchy>
  </dimension>
  <dimension name="ObservedAtD" type="data" hasAll="true">
    <hierarchy name="H1">
      <level name="ObservedAt" sourceProperty="ObservedAt" factNumber="4" />
    </hierarchy>
  </dimension>
  <dimension name="DecisionD" type="data" hasAll="true">
    <hierarchy name="H1">
      <level name="Decision" sourceProperty="Decision" factNumber="5" />
    </hierarchy>
  </dimension>
  <dimension name="IncidentD" type="data" hasAll="true">
    <hierarchy name="H1">
      <level name="Incident" sourceProperty="Incident" factNumber="6" />
    </hierarchy>
  </dimension>
  <measure name="Humidity" sourceProperty="RelativeHumidity" aggregate="MAX" type="number" />
  <listing name="ObservationListing" listingType="table" fieldList="ReadingUID,Warehouse,ObservedAt,RelativeHumidity,Decision,Incident" />
</cube>
}
}
