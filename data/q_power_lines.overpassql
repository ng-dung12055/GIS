[out:json][timeout:170];
area["ISO3166-2"="VN-HN"]->.hn;
way["power"~"^(line|minor_line|cable)$"](area.hn);
out tags geom;
