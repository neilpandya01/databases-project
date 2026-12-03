from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "generator" / "output"
NULL = r"\N"

MYSQL_COLUMNS = {
    "users": "user_id email phone password_hash first_name last_name created_at",
    "addresses": "address_id line1 line2 city state postal_code country",
    "user_addresses": "user_address_id user_id address_id is_default",
    "payment_methods": "payment_method_id user_id method_type provider provider_token last4 brand_or_institution "
                       "exp_month exp_year is_default is_active created_at",
    "categories": "category_id parent_category_id name",
    "products": "product_id category_id name description brand created_at",
    "product_variants": "variant_id product_id sku price restocking_fee size color quantity_on_hand "
                        "quantity_reserved is_active",
    "carts": "cart_id user_id status last_device_type created_at updated_at",
    "cart_items": "cart_item_id cart_id variant_id quantity unit_price",
    "shipping_options": "shipping_option_id name base_fee est_days_min est_days_max",
    "orders": "order_id user_id cart_id user_address_id shipping_option_id status subtotal tax_amount shipping_fee "
              "total_amount placed_at expected_delivery_date",
    "order_items": "order_item_id order_id variant_id quantity unit_price",
    "payments": "payment_id order_id user_id payment_method_id status amount provider_txn_id created_at",
    "shipments": "shipment_id order_id carrier tracking_number shipped_at delivered_at",
    "return_shipping_options": "return_shipping_option_id name fee est_days_min est_days_max",
    "returns": "return_id order_id return_shipping_option_id status return_carrier return_tracking_number "
               "requested_at completed_at",
    "return_items": "return_item_id return_id order_id order_item_id quantity reason resolution exchange_variant_id "
                    "restocking_fee refund_amount",
    "refunds": "refund_id order_id payment_id return_id amount status provider_refund_id created_at completed_at",
}

SHARED_COLUMNS = {
    "users": "user_id first_name",
    "categories": "category_id parent_category_id name",
    "products": "product_id category_id name",
    "product_variants": "variant_id product_id sku size color quantity_available is_active",
    "carts": "cart_id user_id status last_device_type created_at updated_at",
    "cart_items": "cart_id variant_id quantity",
}
