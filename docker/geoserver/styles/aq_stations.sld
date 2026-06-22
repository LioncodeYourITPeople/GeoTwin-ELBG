<?xml version="1.0" encoding="UTF-8"?>
<StyledLayerDescriptor version="1.0.0"
  xmlns="http://www.opengis.net/sld"
  xmlns:ogc="http://www.opengis.net/ogc">
  <NamedLayer>
    <Name>aq_stations</Name>
    <UserStyle>
      <Title>Air quality observations</Title>
      <FeatureTypeStyle>
        <Rule>
          <PointSymbolizer>
            <Graphic>
              <Mark><WellKnownName>circle</WellKnownName></Mark>
              <Size>10</Size>
              <Fill><CssParameter name="fill">#1971c2</CssParameter></Fill>
              <Stroke><CssParameter name="stroke">#1864ab</CssParameter></Stroke>
            </Graphic>
          </PointSymbolizer>
        </Rule>
      </FeatureTypeStyle>
    </UserStyle>
  </NamedLayer>
</StyledLayerDescriptor>
