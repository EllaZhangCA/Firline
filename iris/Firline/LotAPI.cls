/// Select the first eligible inventory lot for an item and shipping date.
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
    import iris, json, os, sys
    # IPM installs the module into IRIS's Python directory. The Compose
    # checkout also works without IPM on the stock SCO image.
    if '/app' not in sys.path and os.path.isfile('/app/firline_lots.py'):
        sys.path.append('/app')
    from firline_lots import fefo, lot_tables
    try:
        return json.dumps(fefo(lot_tables(iris.sql), item, asOf))
    except ValueError as exc:
        return json.dumps({'error':str(exc)})
}
}
