<?xml version="1.0" encoding="UTF-8"?>
<StyledLayerDescriptor version="1.0.0"
  xmlns="http://www.opengis.net/sld"
  xmlns:ogc="http://www.opengis.net/ogc">
  <NamedLayer>
    <Name>landuse_corine</Name>
    <UserStyle>
      <Title>EEA land use</Title>
      <FeatureTypeStyle>
        <Rule>
          <Filter><ogc:PropertyIsEqualTo>
            <ogc:PropertyName>landuse_class</ogc:PropertyName>
            <ogc:Literal>forest</ogc:Literal>
          </ogc:PropertyIsEqualTo></Filter>
          <PolygonSymbolizer>
            <Fill><CssParameter name="fill">#2d6a4f</CssParameter></Fill>
            <Stroke><CssParameter name="stroke">#1b4332</CssParameter></Stroke>
          </PolygonSymbolizer>
        </Rule>
        <Rule>
          <Filter><ogc:PropertyIsEqualTo>
            <ogc:PropertyName>landuse_class</ogc:PropertyName>
            <ogc:Literal>urban</ogc:Literal>
          </ogc:PropertyIsEqualTo></Filter>
          <PolygonSymbolizer>
            <Fill><CssParameter name="fill">#adb5bd</CssParameter></Fill>
            <Stroke><CssParameter name="stroke">#495057</CssParameter></Stroke>
          </PolygonSymbolizer>
        </Rule>
        <Rule>
          <Filter><ogc:PropertyIsEqualTo>
            <ogc:PropertyName>landuse_class</ogc:PropertyName>
            <ogc:Literal>agriculture</ogc:Literal>
          </ogc:PropertyIsEqualTo></Filter>
          <PolygonSymbolizer>
            <Fill><CssParameter name="fill">#ffe066</CssParameter></Fill>
            <Stroke><CssParameter name="stroke">#e9c46a</CssParameter></Stroke>
          </PolygonSymbolizer>
        </Rule>
      </FeatureTypeStyle>
    </UserStyle>
  </NamedLayer>
</StyledLayerDescriptor>
