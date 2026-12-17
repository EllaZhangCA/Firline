Include Ensemble

Class Firline.Loader Extends %RegisteredObject [ DependsOn = (Firline.Receipt, Firline.Stock) ]
{

/// Load the derived snapshot only. Leave SCO source tables and observations intact.
ClassMethod Refresh(path As %String) As %Status
{
    Set level=$TLEVEL, result=$$$OK
    Try {
        Set stream=##class(%Stream.FileCharacter).%New()
        $$$ThrowOnError(stream.LinkToFile(path))
        TSTART
        &sql(DELETE FROM Firline.Receipt)
        If SQLCODE<0 { Throw ##class(%Exception.SQL).CreateFromSQLCODE(SQLCODE,"Receipt refresh") }
        &sql(DELETE FROM Firline.Stock)
        If SQLCODE<0 { Throw ##class(%Exception.SQL).CreateFromSQLCODE(SQLCODE,"Stock refresh") }
        Set n=0,m=0
        While 'stream.AtEnd {
            Set line=stream.ReadLine(,.sc)
            $$$ThrowOnError(sc)
            Continue:line=""
            Set row=##class(%DynamicObject).%FromJSON(line)
            If row.kind="po" {
                Set fact=##class(Firline.Receipt).%New()
                Set fact.PurchaseUID=row.id, fact.Supplier=row.supplier, fact.SupplierLabel=row.label
                Set fact.DueOn=row.due, fact.CompletedOn=row.completed, fact.Outcome=row.outcome
                Set fact.OnTimeCount=(row.outcome="on_time"), fact.OnTimeScore=fact.OnTimeCount*100
                Set n=n+1
            } Else {
                Set fact=##class(Firline.Stock).%New()
                Set fact.LotUID=row.id, fact.SKU=row.sku, fact.Expires=row.expires
                Set fact.Units=row.units, fact.Held=row.held, fact.Available=row.units-row.held
                Set m=m+1
            }
            $$$ThrowOnError(fact.%Save())
        }
        If ('n)||('m) { Throw ##class(%Exception.General).%New("No due POs or lots in SCO snapshot") }
        TCOMMIT
        $$$ThrowOnError(##class(%DeepSee.Utils).%BuildCube("FirlineDelivery",0,1))
        $$$ThrowOnError(##class(%DeepSee.Utils).%BuildCube("FirlineInventory",0,1))
    } Catch ex {
        If $TLEVEL>level { TROLLBACK 1 }
        Set result=ex.AsStatus()
    }
    Quit result
}

/// Configure only the dedicated demo namespace in the project's disposable SCO container.
ClassMethod Configure() As %Status
{
    Set sc=##class(Ens.Director).GetProductionStatus(.prodName,.state)
    Quit:$$$ISERR(sc) sc
    If state=$$$eProductionStateStopped {
        Quit ##class(Ens.Director).StartProduction("Firline.ReplayProduction")
    }
    If state'=$$$eProductionStateRunning {
        Quit $$$ERROR($$$GeneralError,"SCO production is not healthy. Inspect it in the portal.")
    }
    Set prod=##class(Ens.Config.Production).%OpenId(prodName)
    If '$IsObject(prod) { Quit $$$ERROR($$$GeneralError,"Cannot open the SC production") }
    Set key="Firline.WeatherService"
    Set item=prod.FindItemByConfigName(key)
    If '$IsObject(item) {
        Set item=##class(Ens.Config.Item).%New()
        Set item.Name=key,item.ClassName=key,item.PoolSize=0,item.Enabled=1
        Do prod.Items.Insert(item)
        Set sc=prod.%Save()
        Quit:$$$ISERR(sc) sc
    } ElseIf (item.ClassName'=key)||('item.Enabled) {
        Quit $$$ERROR($$$GeneralError,"Check the existing Firline.WeatherService item")
    }
    Quit ##class(Ens.Director).UpdateProduction(30)
}
}
