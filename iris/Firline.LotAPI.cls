/// Isolated REST surface. Item and asOf are validated before any selection.
Class Firline.LotAPI Extends %CSP.REST
{
Parameter CHARSET = "utf-8";

XData UrlMap [ XMLNamespace = "http://www.intersystems.com/urlmap" ]
{
<Routes>
<Route Url="/lots/:item" Method="GET" Call="Lot"/>
</Routes>
}

ClassMethod Lot(item As %String) As %Status
{
    Set %response.ContentType="application/json"
    Set day=$Get(%request.Data("asOf",1),"2026-12-11")
    Set result=..Choose(item,day)
    Set obj=##class(%DynamicObject).%FromJSON(result)
    If obj.%IsDefined("error") { Set %response.Status="400 Bad Request" }
    Write result
    Quit $$$OK
}

ClassMethod Choose(item As %String, asOf As %String) As %String [ Language = python ]
{
    import iris, json, sys
    if '/app' not in sys.path:
        sys.path.insert(0, '/app')
    from engine import fefo
    from bridge import lot_tables
    try:
        return json.dumps(fefo(lot_tables(iris.sql), item, asOf))
    except ValueError as exc:
        return json.dumps({'error':str(exc)})
}
}
