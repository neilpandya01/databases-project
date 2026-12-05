MATCH (:Category {name: 'headphones'})<-[:SUBCATEGORY_OF*0..]-(category:Category)
      <-[:IN_CATEGORY]-(headphone:Product)<-[:VARIANT_OF]-(:ProductVariant)
      <-[:CONTAINS]-(o:Order)
WHERE o.status IN ['paid', 'label_created', 'in_transit', 'delivered']
WITH o, collect(DISTINCT headphone.product_id) AS headphone_ids
MATCH (o)-[:CONTAINS]->(:ProductVariant)-[:VARIANT_OF]->(p:Product)
WHERE size(headphone_ids) > 1 OR NOT p.product_id IN headphone_ids
RETURN p.product_id AS product_id, p.name AS product_name, count(DISTINCT o.order_id) AS order_count
ORDER BY order_count DESC, product_id ASC
LIMIT 3;
