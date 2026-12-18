/// Compiling this library container installs the dashboard in the SC namespace.
Class Firline.Dashboard Extends %DeepSee.UserLibrary.Container [ DependsOn = (Firline.ReceiptCube, Firline.StockCube, Firline.ObservationCube, Firline.ServiceCheckCube) ]
{
XData Contents [ XMLNamespace = "http://www.intersystems.com/deepsee/library" ]
{
<items xmlns="http://www.intersystems.com/deepsee/library">
  <pivot name="Supplier scorecard" folderName="Firline" cubeName="FirlineDelivery" shared="true" public="true"
         manualMode="true" autoExecute="true" showZebra="true" cellWidth="90" rowHeaderStyle="font-size:12px;"
         userMDX="SELECT {[Measures].[Orders],[Measures].[OnTime],[Measures].[OTDPercent]} ON 0, NON EMPTY [SupplierLabelD].[H1].[SupplierLabel].Members ON 1 FROM [FirlineDelivery]" />
  <pivot name="Receipt outcomes" folderName="Firline" cubeName="FirlineDelivery" shared="true" public="true"
         manualMode="true" autoExecute="true" showZebra="true" cellWidth="90" rowHeaderStyle="font-size:12px;"
         userMDX="SELECT {[Measures].[Orders]} ON 0, NON EMPTY [OutcomeD].[H1].[Outcome].Members ON 1 FROM [FirlineDelivery]" />
  <pivot name="Lot exposure" folderName="Firline" cubeName="FirlineInventory" shared="true" public="true"
         manualMode="true" autoExecute="true" showZebra="true" cellWidth="90" rowHeaderStyle="font-size:12px;"
         userMDX="SELECT {[Measures].[Units],[Measures].[Held],[Measures].[Available]} ON 0, NON EMPTY [SKUD].[H1].[SKU].Members ON 1 FROM [FirlineInventory]" />
  <pivot name="Humidity history" folderName="Firline" cubeName="FirlineClimate" shared="true" public="true"
         manualMode="true" autoExecute="true" showZebra="true" cellWidth="90" rowHeaderStyle="font-size:12px;"
         userMDX="SELECT {[Measures].[Humidity]} ON 0, NON EMPTY [ObservedAtD].[H1].[ObservedAt].Members ON 1 FROM [FirlineClimate]" />
  <pivot name="Feed checks" folderName="Firline" cubeName="FirlineChecks" shared="true" public="true"
         manualMode="true" autoExecute="true" showZebra="true" cellWidth="90" rowHeaderStyle="font-size:12px;"
         userMDX="SELECT {[Measures].[Checks],[Measures].[Errors]} ON 0, NON EMPTY [OutcomeD].[H1].[Outcome].Members ON 1 FROM [FirlineChecks] WHERE [ServiceD].[H1].[ServiceName].&amp;[Firline.WeatherService]" />
  <dashboard name="Warehouse" folderName="Firline" title="Firline / CrunchCo" shared="true" public="true"
             showTitleBar="true" gridRows="8" gridCols="5" snapGrid="true" snapTo="false" canResize="true">
    <widget name="Panel1" type="pivot" subtype="pivot" title="On time by supplier (%)"
            dataSource="Firline/Supplier scorecard.pivot"
            width="200" height="200" homeRowL="0" homeColL="0" colSpanL="3" rowSpanL="3" showToolbar="true" />
    <widget name="Panel2" type="pivot" subtype="pivot" title="Purchase orders due by snapshot"
            dataSource="Firline/Receipt outcomes.pivot"
            width="200" height="200" homeRowL="0" homeColL="3" colSpanL="2" rowSpanL="3" showToolbar="true" />
    <widget name="Panel3" type="pivot" subtype="pivot" title="Units by SKU / hold through day 21"
            dataSource="Firline/Lot exposure.pivot"
            width="200" height="200" homeRowL="3" homeColL="0" colSpanL="3" rowSpanL="5" showToolbar="true" />
    <widget name="Panel4" type="pivot" subtype="pivot" title="Simulated warehouse RH (%) / alert at 75"
            dataSource="Firline/Humidity history.pivot"
            width="200" height="200" homeRowL="3" homeColL="3" colSpanL="2" rowSpanL="3" showToolbar="true" />
    <widget name="Panel5" type="pivot" subtype="pivot" title="Weather service / checks by outcome"
            dataSource="Firline/Feed checks.pivot"
            width="200" height="200" homeRowL="6" homeColL="3" colSpanL="2" rowSpanL="2" showToolbar="true" />
  </dashboard>
</items>
}
}
