/// Fallback for a fresh SC namespace with no running production.
Class Firline.ReplayProduction Extends Ens.Production [ DependsOn = Firline.WeatherService ]
{
XData ProductionDefinition
{
<Production Name="Firline.ReplayProduction">
  <Item Name="Firline.WeatherService" ClassName="Firline.WeatherService" PoolSize="0" Enabled="true" />
</Production>
}
}
