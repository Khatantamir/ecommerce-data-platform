"""Tiny hand-written Olist-shaped dataset (same file names and columns) so the
whole pipeline, including every dbt model and test, runs in seconds in CI."""
import csv
from pathlib import Path

import pytest

FILES = {
    "olist_customers_dataset": (
        ["customer_id", "customer_unique_id", "customer_zip_code_prefix", "customer_city", "customer_state"],
        [["c1", "u1", "01001", "Sao Paulo", "sp"], ["c2", "u2", "20040", "rio de janeiro", "RJ"],
         ["c3", "u1", "01001", "sao paulo", "SP"], ["c4", "u3", "1310", "sao paulo", "SP"]]),
    "olist_sellers_dataset": (
        ["seller_id", "seller_zip_code_prefix", "seller_city", "seller_state"],
        [["s1", "01001", "sao paulo", "SP"], ["s2", "20040", "rio de janeiro", "RJ"]]),
    "olist_products_dataset": (
        ["product_id", "product_category_name", "product_name_lenght", "product_description_lenght",
         "product_photos_qty", "product_weight_g", "product_length_cm", "product_height_cm", "product_width_cm"],
        [["p1", "beleza_saude", "40", "300", "2", "500", "20", "10", "15"],
         ["p2", "", "", "", "", "800", "30", "10", "20"]]),
    "olist_geolocation_dataset": (
        ["geolocation_zip_code_prefix", "geolocation_lat", "geolocation_lng", "geolocation_city", "geolocation_state"],
        [["01001", "-23.55", "-46.63", "sao paulo", "SP"], ["01001", "-23.56", "-46.64", "sao paulo", "SP"],
         ["20040", "-22.90", "-43.17", "rio de janeiro", "RJ"], ["01310", "-23.56", "-46.65", "sao paulo", "SP"]]),
    "product_category_name_translation": (
        ["product_category_name", "product_category_name_english"], [["beleza_saude", "health_beauty"]]),
    "olist_orders_dataset": (
        ["order_id", "customer_id", "order_status", "order_purchase_timestamp", "order_approved_at",
         "order_delivered_carrier_date", "order_delivered_customer_date", "order_estimated_delivery_date"],
        [["o1", "c1", "delivered", "2017-01-05 10:00:00", "2017-01-05 11:00:00", "2017-01-06 10:00:00",
          "2017-01-10 10:00:00", "2017-01-20 00:00:00"],
         ["o2", "c2", "delivered", "2017-01-20 09:00:00", "2017-01-20 10:00:00", "2017-01-22 10:00:00",
          "2017-02-15 10:00:00", "2017-02-05 00:00:00"],
         ["o3", "c3", "delivered", "2017-02-02 08:00:00", "2017-02-02 09:00:00", "2017-02-03 10:00:00",
          "2017-02-08 10:00:00", "2017-02-20 00:00:00"],
         ["o4", "c4", "canceled", "2017-02-10 12:00:00", "", "", "", "2017-03-01 00:00:00"]]),
    "olist_order_items_dataset": (
        ["order_id", "order_item_id", "product_id", "seller_id", "shipping_limit_date", "price", "freight_value"],
        [["o1", "1", "p1", "s1", "2017-01-08 10:00:00", "100.00", "10.00"],
         ["o1", "2", "p2", "s2", "2017-01-08 10:00:00", "50.00", "5.50"],
         ["o2", "1", "p1", "s1", "2017-01-23 10:00:00", "100.00", "20.00"],
         ["o3", "1", "p2", "s2", "2017-02-05 10:00:00", "50.00", "8.00"]]),
    "olist_order_payments_dataset": (
        ["order_id", "payment_sequential", "payment_type", "payment_installments", "payment_value"],
        [["o1", "1", "credit_card", "3", "165.50"], ["o2", "1", "boleto", "1", "100.00"],
         ["o2", "2", "voucher", "1", "20.00"], ["o3", "1", "credit_card", "1", "50.00"],
         ["o4", "1", "credit_card", "1", "70.00"]]),
    "olist_order_reviews_dataset": (
        ["review_id", "order_id", "review_score", "review_comment_title", "review_comment_message",
         "review_creation_date", "review_answer_timestamp"],
        [["r1", "o1", "5", "", "otimo", "2017-01-11 00:00:00", "2017-01-12 00:00:00"],
         ["r2", "o2", "1", "", "atrasou", "2017-02-16 00:00:00", "2017-02-17 00:00:00"],
         ["r2b", "o2", "2", "", "", "2017-02-16 00:00:00", "2017-02-16 00:00:00"],
         ["r3", "o3", "4", "", "", "2017-02-09 00:00:00", "2017-02-10 00:00:00"]]),
}


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    d = tmp_path / "data"
    d.mkdir()
    for name, (header, rows) in FILES.items():
        with open(d / f"{name}.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(header)
            w.writerows(rows)
    return d
