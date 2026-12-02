# Raw Data Profile

Output of `python/01_profile_data.py` on the raw Kaggle files (before cleaning). See `docs/PROJECT_ROADMAP.md` for how each issue is handled.

```text

=== customers: 99,441 rows x 5 cols | dup rows: 0
                          dtype  nulls  null%  unique
customer_id                 str      0    0.0   99441
customer_unique_id          str      0    0.0   96096
customer_zip_code_prefix  int64      0    0.0   14994
customer_city               str      0    0.0    4119
customer_state              str      0    0.0      27

=== geolocation: 1,000,163 rows x 5 cols | dup rows: 261,831
                               dtype  nulls  null%  unique
geolocation_zip_code_prefix    int64      0    0.0   19015
geolocation_lat              float64      0    0.0  717372
geolocation_lng              float64      0    0.0  717615
geolocation_city                 str      0    0.0    8011
geolocation_state                str      0    0.0      27

=== order_items: 112,650 rows x 7 cols | dup rows: 0
                       dtype  nulls  null%  unique
order_id                 str      0    0.0   98666
order_item_id          int64      0    0.0      21
product_id               str      0    0.0   32951
seller_id                str      0    0.0    3095
shipping_limit_date      str      0    0.0   93318
price                float64      0    0.0    5968
freight_value        float64      0    0.0    6999

=== order_payments: 103,886 rows x 5 cols | dup rows: 0
                        dtype  nulls  null%  unique
order_id                  str      0    0.0   99440
payment_sequential      int64      0    0.0      29
payment_type              str      0    0.0       5
payment_installments    int64      0    0.0      24
payment_value         float64      0    0.0   29077

=== order_reviews: 99,224 rows x 7 cols | dup rows: 0
                         dtype  nulls  null%  unique
review_id                  str      0   0.00   98410
order_id                   str      0   0.00   98673
review_score             int64      0   0.00       5
review_comment_title       str  87656  88.34    4527
review_comment_message     str  58247  58.70   36159
review_creation_date       str      0   0.00     636
review_answer_timestamp    str      0   0.00   98248

=== orders: 99,441 rows x 8 cols | dup rows: 0
                              dtype  nulls  null%  unique
order_id                        str      0   0.00   99441
customer_id                     str      0   0.00   99441
order_status                    str      0   0.00       8
order_purchase_timestamp        str      0   0.00   98875
order_approved_at               str    160   0.16   90733
order_delivered_carrier_date    str   1783   1.79   81018
order_delivered_customer_date   str   2965   2.98   95664
order_estimated_delivery_date   str      0   0.00     459

=== products: 32,951 rows x 9 cols | dup rows: 0
                              dtype  nulls  null%  unique
product_id                      str      0   0.00   32951
product_category_name           str    610   1.85      73
product_name_lenght         float64    610   1.85      66
product_description_lenght  float64    610   1.85    2960
product_photos_qty          float64    610   1.85      19
product_weight_g            float64      2   0.01    2204
product_length_cm           float64      2   0.01      99
product_height_cm           float64      2   0.01     102
product_width_cm            float64      2   0.01      95

=== sellers: 3,095 rows x 4 cols | dup rows: 0
                        dtype  nulls  null%  unique
seller_id                 str      0    0.0    3095
seller_zip_code_prefix  int64      0    0.0    2246
seller_city               str      0    0.0     611
seller_state              str      0    0.0      23

=== product_category_name_translation: 71 rows x 2 cols | dup rows: 0
                              dtype  nulls  null%  unique
product_category_name           str      0    0.0      71
product_category_name_english   str      0    0.0      71

=== KEY CHECKS
Purchase date range: 2016-09-04 21:15:19 -> 2018-10-17 17:30:18
Orders per month:
 order_purchase_timestamp
2016-09       4
2016-10     324
2016-12       1
2017-01     800
2017-02    1780
2017-03    2682
2017-04    2404
2017-05    3700
2017-06    3245
2017-07    4026
2017-08    4331
2017-09    4285
2017-10    4631
2017-11    7544
2017-12    5673
2018-01    7269
2018-02    6728
2018-03    7211
2018-04    6939
2018-05    6873
2018-06    6167
2018-07    6292
2018-08    6512
2018-09      16
2018-10       4
Freq: M

Order status:
 order_status
delivered      96478
shipped         1107
canceled         625
unavailable      609
invoiced         314
processing       301
created            5
approved           2

Duplicate review_id: 814 | orders with >1 review: 547
Payment types:
 payment_type
credit_card    76795
boleto         19784
voucher         5775
debit_card      1529
not_defined        3
Zero-value payments: 9
Untranslated categories: ['pc_gamer', 'portateis_cozinha_e_preparadores_de_alimentos']
Unique customer_id vs customer_unique_id: 99441 96096
Customers with >1 order: 3.12%
Late deliveries: 8.1%
Carrier date before purchase (impossible): 166
Delivered orders missing delivery date: 8
Orders without items: 775 | orders without payment: 1
Orders where items+freight != payments (>1 BRL): 249
Total GMV (price): 13591643.7
```
