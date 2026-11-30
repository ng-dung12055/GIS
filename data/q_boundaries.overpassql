[out:xml][timeout:170];
area["ISO3166-2"="VN-HN"]->.hn;
(
  rel["boundary"="administrative"]["admin_level"~"^(4|6)$"](area.hn);
  >;
);
out body;
