-- Demo catalog for one Egyptian women's fashion Merchant.

insert into products (code, name_en, name_ar, category, gender, style_code) values
  ('NF-DRS-01', 'Linen midi dress',   'فستان ميدي كتان',   'dresses',  'women', 'midi'),
  ('NF-ABY-02', 'Crepe abaya',        'عباية كريب',        'abayas',   'women', 'abaya'),
  ('NF-BLZ-03', 'Chiffon blouse',     'بلوزة شيفون',       'tops',     'women', 'blouse'),
  ('NF-JNS-04', 'Wide-leg jeans',     'بنطلون جينز واسع',  'bottoms',  'women', 'wide-leg'),
  ('NF-HJB-05', 'Chiffon hijab',      'طرحة شيفون',        'hijabs',   'women', 'hijab'),
  ('NF-SKR-06', 'Pleated midi skirt', 'جيبة بليسيه ميدي',  'bottoms',  'women', 'pleated');

insert into variants (sku, product_id, size, color, color_group, pack_size, price_egp, stock_qty, reorder_point)
select v.sku, p.id, v.size, v.color, v.color_group, v.pack_size, v.price_egp, v.stock_qty, v.reorder_point
from (values
  ('NF-DRS-01-S-BLK',  'NF-DRS-01', 'S',  'أسود', 'dark',    1, 650, 4, 2),
  ('NF-DRS-01-M-BLK',  'NF-DRS-01', 'M',  'أسود', 'dark',    1, 650, 6, 2),
  ('NF-DRS-01-L-BLK',  'NF-DRS-01', 'L',  'أسود', 'dark',    1, 650, 0, 2),
  ('NF-DRS-01-M-BEG',  'NF-DRS-01', 'M',  'بيج',  'neutral', 1, 650, 3, 2),
  ('NF-ABY-02-54-BLK', 'NF-ABY-02', '54', 'أسود', 'dark',    1, 900, 5, 2),
  ('NF-ABY-02-56-BLK', 'NF-ABY-02', '56', 'أسود', 'dark',    1, 900, 2, 2),
  ('NF-ABY-02-56-NVY', 'NF-ABY-02', '56', 'كحلي', 'dark',    1, 900, 3, 2),
  ('NF-BLZ-03-M-WHT',  'NF-BLZ-03', 'M',  'أبيض', 'light',   1, 350, 8, 3),
  ('NF-BLZ-03-L-PNK',  'NF-BLZ-03', 'L',  'بمبي', 'pastel',  1, 350, 5, 3),
  ('NF-JNS-04-30-BLU', 'NF-JNS-04', '30', 'أزرق', 'blue',    1, 550, 7, 3),
  ('NF-JNS-04-32-BLU', 'NF-JNS-04', '32', 'أزرق', 'blue',    1, 550, 1, 3),
  ('NF-HJB-05-1-BEG',  'NF-HJB-05', 'one size', 'بيج',  'neutral', 1, 120, 20, 5),
  ('NF-HJB-05-3-MIX',  'NF-HJB-05', 'one size', 'ألوان مشكلة', 'mixed', 3, 300, 10, 4),
  ('NF-SKR-06-S-BLK',  'NF-SKR-06', 'S',  'أسود', 'dark',    1, 480, 4, 2),
  ('NF-SKR-06-M-OLV',  'NF-SKR-06', 'M',  'زيتي', 'green',   1, 480, 0, 2)
) as v(sku, code, size, color, color_group, pack_size, price_egp, stock_qty, reorder_point)
join products p on p.code = v.code;
