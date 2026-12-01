WITH RECURSIVE fashion_cats AS (
  SELECT category_id 
  FROM categories 
  WHERE name = 'fashion'
  UNION ALL
  SELECT c.category_id
  FROM categories c
  INNER JOIN fashion_cats fc ON c.parent_category_id = fc.category_id
)
SELECT p.product_id, p.name, p.brand, pv.variant_id, pv.size, pv.color, pv.quantity_available
FROM products p
INNER JOIN fashion_cats fc ON p.category_id = fc.category_id
INNER JOIN product_variants pv ON p.product_id = pv.product_id
WHERE pv.is_active AND pv.quantity_available > 0 AND (LOWER(pv.color) = 'blue' OR LOWER(pv.size) = 'large')
ORDER BY p.product_id, pv.variant_id;