/// One delivery attempt, including a failed fetch or a repeated observation.
/// Only the caller's service name, a retry key, a UTC clock and a category cross this boundary.
Class Firline.ServiceCheck Extends %Persistent
{
Property ServiceName As %String(MAXLEN = 128) [ Required ];
Property AttemptKey As %String(MAXLEN = 32) [ Required ];
Property EndedUTC As %String(MAXLEN = 20) [ Required ];
Property Outcome As %String(VALUELIST = ",ok,unavailable,invalid,sync") [ Required ];
Property AttemptCount As %Integer [ InitialExpression = 1 ];
Property ErrorCount As %Integer [ Required ];
Index ByAttempt On (ServiceName, AttemptKey) [ Unique ];
Index ByOutcome On (ServiceName, Outcome);

/// A retry after an interrupted response can safely replay the same batch.
/// The caller serializes writes for its own service.
ClassMethod Record(service As %String, batch As %DynamicArray) As %Status
{
    For i=0:1:batch.%Size()-1 {
        Set event=batch.%Get(i),key=event.key
        If (key'?32AN)||(event.at'?4N1"-"2N1"-"2N1"T"2N1":"2N1":"2N1"Z") {
            Return $$$ERROR($$$GeneralError,"Invalid check key or clock")
        }
        &sql(SELECT Outcome, EndedUTC INTO :previous, :stamp FROM Firline.ServiceCheck
            WHERE ServiceName = :service AND AttemptKey = :key)
        If SQLCODE<0 { Return $$$ERROR($$$GeneralError,"Cannot look up production check") }
        If SQLCODE=0 {
            If (previous'=event.outcome)||(stamp'=event.at) {
                Return $$$ERROR($$$GeneralError,"Conflicting production check")
            }
            Continue
        }
        Set check=..%New()
        Set check.ServiceName=service,check.AttemptKey=key,check.EndedUTC=event.at
        Set check.Outcome=event.outcome,check.ErrorCount=(check.Outcome'="ok")
        Set sc=check.%Save()
        If $$$ISERR(sc) { Return sc }
    }
    Quit ##class(%DeepSee.Utils).%BuildCube("FirlineChecks",0,0)
}
}
