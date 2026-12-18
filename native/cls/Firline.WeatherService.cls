/// An adapterless service. The host sends a JSON observation from the external HTTP replay.
Class Firline.WeatherService Extends Ens.BusinessService [ DependsOn = (Firline.Observation, Firline.ServiceCheck) ]
{
Parameter ADAPTER = "";

Method OnProcessInput(pInput As %RegisteredObject, Output pOutput As %RegisteredObject) As %Status
{
    Set sc=$$$OK
    Lock +^FirlineClimateWrite:5
    If '$TEST { Quit $$$ERROR($$$GeneralError,"Humidity service busy") }
    Try {
        If pInput.operation="check" {
            Set sc=##class(Firline.ServiceCheck).Record("Firline.WeatherService",pInput.events)
            Set pOutput={}
        } Else {
            Set sc=..Record(pInput,.pOutput)
        }
    } Catch ex {
        Set sc=ex.AsStatus()
    }
    Lock -^FirlineClimateWrite
    Quit sc
}

ClassMethod Record(input As %DynamicObject, Output output As %DynamicObject) As %Status
{
    If (input.location'="LOC-WARE-001")||('input.simulated)||(input.id="") {
        Quit $$$ERROR($$$GeneralError,"Unexpected feed or warehouse")
    }
    If (input.%GetTypeOf("rh")'="number")||(input.rh<0)||(input.rh>100) {
        Quit $$$ERROR($$$GeneralError,"Invalid RH")
    }
    Set rowID="",incident="",isOpen=0
    &sql(SELECT TOP 1 ID INTO :rowID FROM Firline.Observation ORDER BY ID DESC)
    If SQLCODE<0 { Quit $$$ERROR($$$GeneralError,"Cannot read observation history") }
    If rowID'="" {
        Set prev=##class(Firline.Observation).%OpenId(rowID)
        If prev.ReadingUID=input.id {
            If (prev.ObservedAt'=input.at)||(prev.RelativeHumidity'=input.rh) {
                Quit $$$ERROR($$$GeneralError,"Observation ID conflict")
            }
            Set output=..Summary(prev)
            Quit $$$OK
        }
        If input.at']prev.ObservedAt { Quit $$$ERROR($$$GeneralError,"Out-of-order observation") }
        Set isOpen=(prev.Decision="open")
        If isOpen { Set incident=prev.Incident }
    }
    Set row=##class(Firline.Observation).%New()
    Set row.ReadingUID=input.id,row.ObservedAt=input.at,row.Warehouse=input.location
    Set row.RelativeHumidity=input.rh,row.Focus="Latest",row.Decision="clear"
    If isOpen {
        Set row.Incident=incident,row.Decision=$Select(input.rh<70:"closed",1:"open")
    } ElseIf input.rh>=75 {
        Set row.Incident="FL-RH-"_input.id,row.Decision="open"
    }
    Set level=$TLEVEL, sc=$$$OK
    Try {
        TSTART
        If rowID'="" {
            Set prev.Focus="Past"
            $$$ThrowOnError(prev.%Save())
        }
        $$$ThrowOnError(row.%Save())
        TCOMMIT
        Set output=..Summary(row)
    } Catch ex {
        If $TLEVEL>level { TROLLBACK 1 }
        Set sc=ex.AsStatus()
    }
    Quit sc
}

ClassMethod Summary(row As Firline.Observation) As %DynamicObject
{
    Set out={}
    Set out.uid=row.Incident,out.status=row.Decision,out.at=row.ObservedAt,out.rh=+row.RelativeHumidity
    Quit out
}

/// Invoke the configured SC production and synchronously rebuild before reading SCBI.
ClassMethod Ingest(encoded As %String(MAXLEN = 8192)) As %Status
{
    Set input=##class(%DynamicObject).%FromJSON($System.Encryption.Base64Decode(encoded))
    Set sc=##class(Ens.Director).CreateBusinessService("Firline.WeatherService",.service)
    Quit:$$$ISERR(sc) sc
    Set sc=service.ProcessInput(input,.output)
    Quit:$$$ISERR(sc) sc
    Quit:input.operation="check" sc
    Set sc=##class(%DeepSee.Utils).%BuildCube("FirlineClimate",0,0)
    If $$$ISOK(sc) { Write !,"FL_OBS=",output.%ToJSON(),! }
    Quit sc
}
}
