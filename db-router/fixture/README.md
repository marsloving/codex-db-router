# 企业数据库测试集：设计与数据字典

这是合成测试数据，不包含真实客户、联系方式或市场行情。引擎为 SQLite 3；Python 标准库即可运行，无需服务器。

## 元数据记录范围

| 层级 | 明确信息 |
|---|---|
| 数据库 | 名称、中文名称、业务说明、范围边界、引擎、编码、币种、时区、日期范围 |
| 表 | 所属数据库、表名、中文名称、用途、行粒度、业务别名、样本行数 |
| 字段 | 字段名、SQLite类型、业务说明、主键、唯一、可空、默认值、示例、关联目标 |
| 关联 | 两端库/表/字段、基数、唯一性、显式外键或人工维护关系、是否由数据库约束 |

金额全部为整数人民币分，展示元时除以100.0。日期为 YYYY-MM-DD；时间含 +08:00。SQL 默认值均为无。
NULL 表示未提供；空值按相关字段说明处理。全数据仅 CNY；汇率表只用于路由干扰测试，不代表真实行情。

## 业务口径与刻意设置的难点

- 销售额：未取消订单的订单明细成交额；不扣退货。净销售额需另外按退货日期或原订单日期明确口径。
- 客户数：按客户主键去重；JOIN订单或订单明细后不能直接COUNT(*)当客户数。
- 订单总额是订单级指标；与明细、发票或发货单关联后，直接SUM订单总额会重复。
- CRM与财务都有customers，前者是客户档案，后者是财务账户。CRM客户ID为1–30，财务为1001–1030，必须按customer_code映射。
- 60张表只有6张表声明外键，每库2条；其他关联由业务关系目录提供。仅查询数据库外键会遗漏大量可用关系。
- 表名相似：orders与purchase_orders，products与items，customers与finance.customers；字段status的枚举也因表不同而不同。
- 一部分客户没有订单，一部分订单没有商品行，部分工单没有关联订单；覆盖LEFT JOIN和缺失记录场景。
- 库存余额是独立快照，流水只用于期间变动；未提供期初余额，不能假设流水合计等于库存余额。
- 各模块是小型独立业务样本；订单、发票、出库数量不保证完整闭环对账。局部单据金额、核销余额和会计借贷保持一致。
- 显式关系的父键均唯一；一对一关系单独标注。未声明关联的同名字段不能自动视作关联键。

## 文件与运行

- `crm_sales.sqlite`、`erp_supply.sqlite`、`finance.sqlite`：3个数据库文件。
- 同名`.sql`：含DDL及INSERT的SQLite导入脚本；不可直接当MySQL/PostgreSQL脚本。
- `database_catalog.json`：选库目录；`table_catalog.json`：选表目录，不含完整字段。
- `full_schema.json`：完整字段字典；`relationships.json`：显式/业务/跨库关联。
- `benchmark.json`：15个问题、参考SQL、表集合、结果和说明；只供评估，不要放入路由模型输入。
- `build.py`：重建数据和文档；`validate.py`：验证结构、关联、金额一致性和参考结果。
- 执行 `python build.py` 重建；执行 `python validate.py` 检查（仅使用Python标准库）。
- 跨库查询通过 SQLite ATTACH，并使用数据库名限定表名；benchmark 使用固定日期，避免“上月”随时间漂移。

## 数据库与表清单

### crm_sales — 客户与销售库

客户档案、销售线索、商机、报价、订单和售后；订单金额是交易口径，不等同于财务收款。

边界：采购库存查 erp_supply；开票、收款与会计查 finance

| 表 | 中文名称 | 一行代表什么 | 字段数 | 行数 |
|---|---|---|---:|---:|
| regions | 销售区域 | 一行一个销售区域 | 6 | 30 |
| customers | 客户主档 | 一行一个客户 | 20 | 30 |
| contacts | 客户联系人 | 一行一个客户联系人 | 9 | 30 |
| sales_reps | 销售人员 | 一行一个销售人员 | 8 | 30 |
| product_categories | 产品分类 | 一行一个产品分类 | 7 | 30 |
| products | 销售产品 | 一行一个可销售产品 | 9 | 30 |
| price_lists | 产品价格表 | 一行一个产品在某渠道的价格版本 | 8 | 30 |
| leads | 销售线索 | 一行一条销售线索 | 9 | 30 |
| opportunities | 销售商机 | 一行一个商机 | 9 | 30 |
| quotes | 销售报价 | 一行一份报价单 | 9 | 30 |
| quote_items | 报价明细 | 一行一个报价商品行 | 8 | 30 |
| orders | 销售订单 | 一行一张订单；一个客户可有多张订单 | 11 | 60 |
| order_items | 订单明细 | 一行一个订单商品行；一张订单可有多行 | 9 | 60 |
| sales_returns | 销售退货 | 一行一条已批准退货明细 | 9 | 30 |
| contracts | 销售合同 | 一行一份合同 | 9 | 30 |
| customer_addresses | 客户地址 | 一行一个客户地址 | 9 | 30 |
| customer_tags | 客户标签记录 | 一行一个客户的一条标签记录 | 8 | 30 |
| campaigns | 营销活动 | 一行一个营销活动 | 9 | 30 |
| campaign_members | 活动参与客户 | 一行一个客户参与某活动的记录 | 8 | 30 |
| support_tickets | 客户售后工单 | 一行一个售后工单 | 11 | 30 |

### erp_supply — 采购与库存库

供应商、采购订单、仓库、库存、物流与生产；产品编码对接销售产品。

边界：客户订单查 crm_sales；供应商付款查 finance

| 表 | 中文名称 | 一行代表什么 | 字段数 | 行数 |
|---|---|---|---:|---:|
| suppliers | 供应商主档 | 一行一个供应商 | 9 | 30 |
| supplier_contacts | 供应商联系人 | 一行一个供应商联系人 | 8 | 30 |
| warehouses | 仓库 | 一行一个仓库 | 8 | 30 |
| warehouse_bins | 仓库库位 | 一行一个仓库内的库位 | 8 | 30 |
| items | 物料主档 | 一行一种库存物料 | 9 | 30 |
| supplier_items | 供应商物料报价 | 一行一个供应商对一种物料的报价 | 9 | 30 |
| purchase_orders | 采购订单 | 一行一张采购订单 | 9 | 30 |
| purchase_order_items | 采购订单明细 | 一行一条采购物料行 | 8 | 30 |
| goods_receipts | 采购收货单 | 一行一张采购收货单 | 8 | 30 |
| goods_receipt_items | 收货明细 | 一行一条收货物料明细 | 8 | 30 |
| inventory_balances | 库存余额 | 一行一种物料在一个仓库的当前快照；与流水独立生成 | 9 | 30 |
| inventory_movements | 库存流水 | 一行一笔物料出入库；用于期间变动，不直接等于余额快照 | 10 | 60 |
| stock_transfers | 调拨单 | 一行一张跨仓调拨单 | 8 | 30 |
| stock_transfer_items | 调拨明细 | 一行一张调拨单中的一种物料 | 8 | 30 |
| stocktakes | 盘点单 | 一行一张仓库盘点单 | 8 | 30 |
| stocktake_items | 盘点明细 | 一行一种物料的盘点记录 | 8 | 30 |
| shipments | 销售发货单 | 一行一张发货单；一个销售订单可拆分发货 | 9 | 30 |
| shipment_items | 发货明细 | 一行一条发货物料明细 | 8 | 30 |
| carriers | 承运商 | 一行一个承运商 | 8 | 30 |
| quality_inspections | 采购质检记录 | 一行一种收货物料的质检记录 | 10 | 30 |

### finance — 财务与结算库

发票、应收应付、收付款、费用、预算与会计分录；按原币 CNY 测试。

边界：销售订单明细查 crm_sales；实物库存查 erp_supply

| 表 | 中文名称 | 一行代表什么 | 字段数 | 行数 |
|---|---|---|---:|---:|
| customers | 财务客户账户 | 一行一个客户财务账户；区别于CRM客户档案 | 9 | 30 |
| vendors | 财务供应商账户 | 一行一个供应商财务账户 | 8 | 30 |
| bank_accounts | 企业银行账户 | 一行一个模拟银行账户 | 8 | 30 |
| invoices | 销项发票 | 一行一张销售发票；可多张对应同一订单 | 11 | 30 |
| invoice_lines | 销项发票明细 | 一行一张发票的一条商品明细 | 8 | 60 |
| receipts | 客户收款 | 一行一笔实际收款；不等同于销售额 | 9 | 30 |
| receipt_allocations | 收款核销明细 | 一行一笔收款分配到一张发票的金额 | 8 | 30 |
| receivables | 应收余额 | 一行一张发票的余额快照 | 9 | 30 |
| vendor_invoices | 进项发票 | 一行一张供应商发票 | 9 | 30 |
| payments | 供应商付款 | 一行一笔实际付款 | 9 | 30 |
| payment_allocations | 付款核销明细 | 一行一笔付款分配到一张进项发票的金额 | 8 | 30 |
| payables | 应付余额 | 一行一张进项发票的余额快照 | 8 | 30 |
| cost_centers | 成本中心 | 一行一个成本中心 | 8 | 30 |
| expense_claims | 费用报销单 | 一行一张报销单 | 9 | 30 |
| expense_lines | 报销明细 | 一行一个费用项目 | 8 | 30 |
| gl_accounts | 会计科目 | 一行一个会计科目 | 8 | 30 |
| journal_entries | 会计凭证 | 一行一张会计凭证 | 9 | 30 |
| journal_lines | 会计分录 | 一行一条借方或贷方分录；同凭证借贷平衡 | 9 | 60 |
| budgets | 预算 | 一行一个成本中心在某期间的预算 | 8 | 30 |
| exchange_rates | 汇率参考 | 一行一个日期一个币种对的汇率；本样本交易仅CNY | 8 | 30 |

## 完整字段字典

### crm_sales.regions — 销售区域

一行一个销售区域

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| region_code | TEXT | 区域业务编码 | UNIQUE,NOT NULL | — | ["REGIONS-0001", "REGIONS-0002", "REGIONS-0003"] |
| region_name | TEXT | 区域名称，如华南 | NOT NULL | — | ["华南", "华东", "华北"] |
| active | INTEGER | 启用标志，0或1 | NOT NULL | — | [1] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### crm_sales.customers — 客户主档

一行一个客户

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| customer_code | TEXT | 客户业务编码，跨库映射使用 | UNIQUE,NOT NULL | — | ["C001", "C002", "C003"] |
| customer_name | TEXT | 客户名称 | NOT NULL | — | ["客户主档-customer_name-01", "客户主档-customer_name-02", "客户主档-customer_name-03"] |
| region_id | INTEGER | 所属销售区域ID | NOT NULL | crm_sales.regions.id（业务关联） | [1, 2, 3] |
| industry | TEXT | 行业 | NOT NULL | — | ["零售", "服务", "制造"] |
| tier | TEXT | 客户级别 A/B/C | NOT NULL | — | ["B", "C", "A"] |
| status | TEXT | active或inactive | NOT NULL | — | ["active"] |
| owner_id | INTEGER | 销售负责人ID | NOT NULL | crm_sales.sales_reps.id（业务关联） | [1, 2, 3] |
| phone | TEXT | 模拟电话，不是真实个人信息 | 可空 | — | ["SYNTH-00001", "SYNTH-00002", "SYNTH-00003"] |
| email | TEXT | 模拟邮箱，example.invalid域 | 可空 | — | ["customers1@example.invalid", "customers2@example.invalid", "customers3@example.invalid"] |
| tax_no | TEXT | 模拟纳税识别号 | UNIQUE,NOT NULL | — | ["TAX-crm_sales-00001", "TAX-crm_sales-00002", "TAX-crm_sales-00003"] |
| credit_limit_cents | INTEGER | 授信额度，人民币分 | NOT NULL | — | [1100, 1200, 1300] |
| registered_on | TEXT | 注册日期 YYYY-MM-DD | NOT NULL | — | ["2026-08-01", "2026-09-02", "2026-10-03"] |
| address | TEXT | 模拟地址 | NOT NULL | — | ["客户主档-address-01", "客户主档-address-02", "客户主档-address-03"] |
| contact_name | TEXT | 模拟联系人 | NOT NULL | — | ["客户主档-contact_name-01", "客户主档-contact_name-02", "客户主档-contact_name-03"] |
| source_channel | TEXT | 获客渠道 | NOT NULL | — | ["线上", "经销", "直销"] |
| is_deleted | INTEGER | 软删除标志，0或1 | NOT NULL | — | [0] |
| notes | TEXT | 客户备注 | 可空 | — | ["合成测试备注", null] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### crm_sales.contacts — 客户联系人

一行一个客户联系人

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| customer_id | INTEGER | 所属客户ID，可重复 | NOT NULL | crm_sales.customers.id（业务关联） | [1, 2, 3] |
| contact_name | TEXT | 联系人名称 | NOT NULL | — | ["客户联系人-contact_name-01", "客户联系人-contact_name-02", "客户联系人-contact_name-03"] |
| role | TEXT | 联系人角色 | NOT NULL | — | ["客户联系人-role-01", "客户联系人-role-02", "客户联系人-role-03"] |
| email | TEXT | 模拟邮箱 | 可空 | — | ["contacts1@example.invalid", "contacts2@example.invalid", "contacts3@example.invalid"] |
| phone | TEXT | 模拟电话 | 可空 | — | ["SYNTH-00001", "SYNTH-00002", "SYNTH-00003"] |
| is_primary | INTEGER | 是否主要联系人 | NOT NULL | — | [1] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### crm_sales.sales_reps — 销售人员

一行一个销售人员

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| rep_code | TEXT | 员工业务编码 | UNIQUE,NOT NULL | — | ["SALES_REPS-0001", "SALES_REPS-0002", "SALES_REPS-0003"] |
| rep_name | TEXT | 员工姓名 | NOT NULL | — | ["销售人员-rep_name-01", "销售人员-rep_name-02", "销售人员-rep_name-03"] |
| region_id | INTEGER | 所属区域ID | NOT NULL | crm_sales.regions.id（业务关联） | [1, 2, 3] |
| email | TEXT | 模拟工作邮箱 | NOT NULL | — | ["sales_reps1@example.invalid", "sales_reps2@example.invalid", "sales_reps3@example.invalid"] |
| active | INTEGER | 在职标志 | NOT NULL | — | [1] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### crm_sales.product_categories — 产品分类

一行一个产品分类

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| category_code | TEXT | 分类业务编码 | UNIQUE,NOT NULL | — | ["PRODUCT_CATEGORIES-0001", "PRODUCT_CATEGORIES-0002", "PRODUCT_CATEGORIES-0003"] |
| category_name | TEXT | 分类名称 | NOT NULL | — | ["产品分类-category_name-01", "产品分类-category_name-02", "产品分类-category_name-03"] |
| description | TEXT | 分类用途 | NOT NULL | — | ["产品分类合成记录1", "产品分类合成记录2", "产品分类合成记录3"] |
| active | INTEGER | 启用标志 | NOT NULL | — | [1] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### crm_sales.products — 销售产品

一行一个可销售产品

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| sku | TEXT | 产品业务编码，与ERP物料编码对接 | UNIQUE,NOT NULL | — | ["SKU001", "SKU002", "SKU003"] |
| product_name | TEXT | 产品名称 | NOT NULL | — | ["销售产品-product_name-01", "销售产品-product_name-02", "销售产品-product_name-03"] |
| category_id | INTEGER | 产品分类ID | NOT NULL | crm_sales.product_categories.id（业务关联） | [1, 2, 3] |
| unit | TEXT | 计量单位 | NOT NULL | — | ["件"] |
| list_price_cents | INTEGER | 标价，人民币分 | NOT NULL | — | [1100, 1200, 1300] |
| status | TEXT | active或inactive | NOT NULL | — | ["active"] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### crm_sales.price_lists — 产品价格表

一行一个产品在某渠道的价格版本

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| product_id | INTEGER | 销售产品ID | NOT NULL | crm_sales.products.id（业务关联） | [1, 2, 3] |
| channel | TEXT | 销售渠道 | NOT NULL | — | ["线上", "经销", "直销"] |
| price_cents | INTEGER | 单价，人民币分 | NOT NULL | — | [1100, 1200, 1300] |
| valid_from | TEXT | 生效日期 | NOT NULL | — | ["2026-08-01", "2026-09-02", "2026-10-03"] |
| valid_to | TEXT | 失效日期 | NOT NULL | — | ["2027-12-31"] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### crm_sales.leads — 销售线索

一行一条销售线索

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| lead_code | TEXT | 线索编号 | UNIQUE,NOT NULL | — | ["LEADS-0001", "LEADS-0002", "LEADS-0003"] |
| company_name | TEXT | 潜在客户名称 | NOT NULL | — | ["销售线索-company_name-01", "销售线索-company_name-02", "销售线索-company_name-03"] |
| owner_id | INTEGER | 销售负责人ID | NOT NULL | crm_sales.sales_reps.id（业务关联） | [1, 2, 3] |
| source_channel | TEXT | 线索来源 | NOT NULL | — | ["线上", "经销", "直销"] |
| status | TEXT | new或qualified或closed | NOT NULL | — | ["qualified"] |
| estimated_cents | INTEGER | 预估金额，分 | NOT NULL | — | [1100, 1200, 1300] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### crm_sales.opportunities — 销售商机

一行一个商机

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| opportunity_code | TEXT | 商机编号 | UNIQUE,NOT NULL | — | ["OPPORTUNITIES-0001", "OPPORTUNITIES-0002", "OPPORTUNITIES-0003"] |
| customer_id | INTEGER | 客户ID | NOT NULL | crm_sales.customers.id（业务关联） | [1, 2, 3] |
| owner_id | INTEGER | 负责人ID | NOT NULL | crm_sales.sales_reps.id（业务关联） | [1, 2, 3] |
| stage | TEXT | 商机阶段 | NOT NULL | — | ["negotiation"] |
| expected_cents | INTEGER | 预计金额，分 | NOT NULL | — | [1100, 1200, 1300] |
| expected_close_on | TEXT | 预计成交日期 | NOT NULL | — | ["2026-08-01", "2026-09-02", "2026-10-03"] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### crm_sales.quotes — 销售报价

一行一份报价单

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| quote_no | TEXT | 报价单号 | UNIQUE,NOT NULL | — | ["QUOTES-0001", "QUOTES-0002", "QUOTES-0003"] |
| customer_id | INTEGER | 客户ID | NOT NULL | crm_sales.customers.id（业务关联） | [1, 2, 3] |
| opportunity_id | INTEGER | 商机ID | NOT NULL | crm_sales.opportunities.id（业务关联） | [1, 2, 3] |
| quote_date | TEXT | 报价日期 | NOT NULL | — | ["2026-08-01", "2026-09-02", "2026-10-03"] |
| total_cents | INTEGER | 报价总额，分 | NOT NULL | — | [4800, 9000, 13600] |
| status | TEXT | draft或accepted或rejected | NOT NULL | — | ["accepted"] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### crm_sales.quote_items — 报价明细

一行一个报价商品行

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| quote_id | INTEGER | 报价单ID | NOT NULL | crm_sales.quotes.id（业务关联） | [1, 2, 3] |
| product_id | INTEGER | 产品ID | NOT NULL | crm_sales.products.id（业务关联） | [1, 2, 3] |
| quantity | INTEGER | 报价数量 | NOT NULL | — | [2, 3, 4] |
| unit_price_cents | INTEGER | 报价单价，分 | NOT NULL | — | [1100, 1200, 1300] |
| line_total_cents | INTEGER | 数量乘单价，分 | NOT NULL | — | [2200, 3600, 5200] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### crm_sales.orders — 销售订单

一行一张订单；一个客户可有多张订单

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| order_no | TEXT | 订单业务编号，跨库对接使用 | UNIQUE,NOT NULL | — | ["SO0001", "SO0002", "SO0003"] |
| customer_id | INTEGER | 客户ID，重复表示同一客户多个订单 | NOT NULL | crm_sales.customers.id（外键） | [1, 2, 3] |
| rep_id | INTEGER | 销售人员ID | NOT NULL | crm_sales.sales_reps.id（业务关联） | [1, 2, 3] |
| order_date | TEXT | 下单日期 YYYY-MM-DD | NOT NULL | — | ["2026-08-01", "2026-09-02", "2026-10-03"] |
| status | TEXT | paid或cancelled；取消订单不计销售额 | NOT NULL | — | ["paid", "cancelled"] |
| total_cents | INTEGER | 订单商品成交总额，分；等于明细合计 | NOT NULL | — | [5800, 6600, 7800] |
| currency | TEXT | 币种，本数据固定CNY | NOT NULL | — | ["CNY"] |
| channel | TEXT | 销售渠道 | NOT NULL | — | ["线上", "经销", "直销"] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### crm_sales.order_items — 订单明细

一行一个订单商品行；一张订单可有多行

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| order_id | INTEGER | 订单ID，可重复 | NOT NULL | crm_sales.orders.id（外键） | [1, 2, 3] |
| product_id | INTEGER | 产品ID | NOT NULL | crm_sales.products.id（业务关联） | [1, 2, 3] |
| quantity | INTEGER | 成交数量 | NOT NULL | — | [2, 3, 4] |
| unit_price_cents | INTEGER | 成交单价，分 | NOT NULL | — | [1100, 1200, 1300] |
| line_total_cents | INTEGER | 该行成交额，数量乘单价，分 | NOT NULL | — | [2200, 3600, 5200] |
| discount_cents | INTEGER | 已计入成交单价的折扣，仅供分析，不可重复扣减 | NOT NULL | — | [0] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### crm_sales.sales_returns — 销售退货

一行一条已批准退货明细

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| order_item_id | INTEGER | 原销售明细ID | NOT NULL | crm_sales.order_items.id（业务关联） | [1, 2, 3] |
| return_no | TEXT | 退货编号 | UNIQUE,NOT NULL | — | ["SALES_RETURNS-0001", "SALES_RETURNS-0002", "SALES_RETURNS-0003"] |
| return_date | TEXT | 退货日期 | NOT NULL | — | ["2026-08-01", "2026-09-02", "2026-10-03"] |
| quantity | INTEGER | 退货数量 | NOT NULL | — | [1] |
| refund_cents | INTEGER | 退货金额，分 | NOT NULL | — | [1100, 1200, 1300] |
| reason | TEXT | 退货原因 | NOT NULL | — | ["销售退货-reason-01", "销售退货-reason-02", "销售退货-reason-03"] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### crm_sales.contracts — 销售合同

一行一份合同

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| contract_no | TEXT | 合同编号 | UNIQUE,NOT NULL | — | ["CONTRACTS-0001", "CONTRACTS-0002", "CONTRACTS-0003"] |
| customer_id | INTEGER | 客户ID | NOT NULL | crm_sales.customers.id（业务关联） | [1, 2, 3] |
| signed_on | TEXT | 签约日期 | NOT NULL | — | ["2026-08-01", "2026-09-02", "2026-10-03"] |
| expires_on | TEXT | 到期日期 | NOT NULL | — | ["2027-12-31"] |
| amount_cents | INTEGER | 合同金额，分 | NOT NULL | — | [1100, 1200, 1300] |
| status | TEXT | active或expired | NOT NULL | — | ["active"] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### crm_sales.customer_addresses — 客户地址

一行一个客户地址

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| customer_id | INTEGER | 客户ID | NOT NULL | crm_sales.customers.id（业务关联） | [1, 2, 3] |
| address_type | TEXT | billing或shipping | NOT NULL | — | ["shipping"] |
| province | TEXT | 省份 | NOT NULL | — | ["客户地址-province-01", "客户地址-province-02", "客户地址-province-03"] |
| city | TEXT | 城市 | NOT NULL | — | ["客户地址-city-01", "客户地址-city-02", "客户地址-city-03"] |
| address | TEXT | 模拟详细地址 | NOT NULL | — | ["客户地址-address-01", "客户地址-address-02", "客户地址-address-03"] |
| is_default | INTEGER | 是否默认地址 | NOT NULL | — | [1, 2, 3] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### crm_sales.customer_tags — 客户标签记录

一行一个客户的一条标签记录

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| customer_id | INTEGER | 客户ID | NOT NULL | crm_sales.customers.id（业务关联） | [1, 2, 3] |
| tag_name | TEXT | 标签名称 | NOT NULL | — | ["客户标签记录-tag_name-01", "客户标签记录-tag_name-02", "客户标签记录-tag_name-03"] |
| assigned_on | TEXT | 赋标日期 | NOT NULL | — | ["2026-08-01", "2026-09-02", "2026-10-03"] |
| assigned_by | TEXT | 赋标人员 | NOT NULL | — | ["客户标签记录-assigned_by-01", "客户标签记录-assigned_by-02", "客户标签记录-assigned_by-03"] |
| source_channel | TEXT | 赋标来源 | NOT NULL | — | ["线上", "经销", "直销"] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### crm_sales.campaigns — 营销活动

一行一个营销活动

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| campaign_code | TEXT | 活动编号 | UNIQUE,NOT NULL | — | ["CAMPAIGNS-0001", "CAMPAIGNS-0002", "CAMPAIGNS-0003"] |
| campaign_name | TEXT | 活动名称 | NOT NULL | — | ["营销活动-campaign_name-01", "营销活动-campaign_name-02", "营销活动-campaign_name-03"] |
| start_on | TEXT | 开始日期 | NOT NULL | — | ["2026-08-01", "2026-09-02", "2026-10-03"] |
| end_on | TEXT | 结束日期 | NOT NULL | — | ["2026-08-01", "2026-09-02", "2026-10-03"] |
| budget_cents | INTEGER | 活动预算，分 | NOT NULL | — | [1100, 1200, 1300] |
| channel | TEXT | 投放渠道 | NOT NULL | — | ["线上", "经销", "直销"] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### crm_sales.campaign_members — 活动参与客户

一行一个客户参与某活动的记录

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| campaign_id | INTEGER | 活动ID | NOT NULL | crm_sales.campaigns.id（业务关联） | [1, 2, 3] |
| customer_id | INTEGER | 客户ID | NOT NULL | crm_sales.customers.id（业务关联） | [1, 2, 3] |
| joined_on | TEXT | 参与日期 | NOT NULL | — | ["2026-08-01", "2026-09-02", "2026-10-03"] |
| response | TEXT | 响应类型 | NOT NULL | — | ["registered"] |
| converted | INTEGER | 是否转化 | NOT NULL | — | [1, 0] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### crm_sales.support_tickets — 客户售后工单

一行一个售后工单

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| ticket_no | TEXT | 工单编号 | UNIQUE,NOT NULL | — | ["SUPPORT_TICKETS-0001", "SUPPORT_TICKETS-0002", "SUPPORT_TICKETS-0003"] |
| customer_id | INTEGER | 客户ID | NOT NULL | crm_sales.customers.id（业务关联） | [1, 2, 3] |
| order_id | INTEGER | 关联订单ID，可空 | 可空 | crm_sales.orders.id（业务关联） | [1, 2, 3] |
| subject | TEXT | 问题摘要 | NOT NULL | — | ["客户售后工单-subject-01", "客户售后工单-subject-02", "客户售后工单-subject-03"] |
| status | TEXT | open或closed | NOT NULL | — | ["closed"] |
| priority | TEXT | 优先级 | NOT NULL | — | ["normal"] |
| opened_on | TEXT | 创建日期 | NOT NULL | — | ["2026-08-01", "2026-09-02", "2026-10-03"] |
| closed_on | TEXT | 关闭日期 | 可空 | — | ["2026-08-01", "2026-09-02", "2026-10-03"] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### erp_supply.suppliers — 供应商主档

一行一个供应商

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| supplier_code | TEXT | 供应商业务编码，跨库使用 | UNIQUE,NOT NULL | — | ["S001", "S002", "S003"] |
| supplier_name | TEXT | 供应商名称 | NOT NULL | — | ["供应商主档-supplier_name-01", "供应商主档-supplier_name-02", "供应商主档-supplier_name-03"] |
| status | TEXT | active或inactive | NOT NULL | — | ["active"] |
| payment_terms_days | INTEGER | 账期天数 | NOT NULL | — | [1, 2, 3] |
| contact_name | TEXT | 模拟联系人 | NOT NULL | — | ["供应商主档-contact_name-01", "供应商主档-contact_name-02", "供应商主档-contact_name-03"] |
| email | TEXT | 模拟邮箱 | 可空 | — | ["suppliers1@example.invalid", "suppliers2@example.invalid", "suppliers3@example.invalid"] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### erp_supply.supplier_contacts — 供应商联系人

一行一个供应商联系人

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| supplier_id | INTEGER | 供应商ID | NOT NULL | erp_supply.suppliers.id（业务关联） | [1, 2, 3] |
| contact_name | TEXT | 联系人姓名 | NOT NULL | — | ["供应商联系人-contact_name-01", "供应商联系人-contact_name-02", "供应商联系人-contact_name-03"] |
| role | TEXT | 联系人角色 | NOT NULL | — | ["供应商联系人-role-01", "供应商联系人-role-02", "供应商联系人-role-03"] |
| phone | TEXT | 模拟电话 | 可空 | — | ["SYNTH-00001", "SYNTH-00002", "SYNTH-00003"] |
| email | TEXT | 模拟邮箱 | 可空 | — | ["supplier_contacts1@example.invalid", "supplier_contacts2@example.invalid", "supplier_contacts3@example.invalid"] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### erp_supply.warehouses — 仓库

一行一个仓库

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| warehouse_code | TEXT | 仓库编码 | UNIQUE,NOT NULL | — | ["WAREHOUSES-0001", "WAREHOUSES-0002", "WAREHOUSES-0003"] |
| warehouse_name | TEXT | 仓库名称 | NOT NULL | — | ["仓库-warehouse_name-01", "仓库-warehouse_name-02", "仓库-warehouse_name-03"] |
| city | TEXT | 城市 | NOT NULL | — | ["仓库-city-01", "仓库-city-02", "仓库-city-03"] |
| capacity_units | INTEGER | 仓库容量，件 | NOT NULL | — | [1, 2, 3] |
| active | INTEGER | 启用标志 | NOT NULL | — | [1] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### erp_supply.warehouse_bins — 仓库库位

一行一个仓库内的库位

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| warehouse_id | INTEGER | 仓库ID | NOT NULL | erp_supply.warehouses.id（业务关联） | [1, 2, 3] |
| bin_code | TEXT | 库位编码 | UNIQUE,NOT NULL | — | ["WAREHOUSE_BINS-0001", "WAREHOUSE_BINS-0002", "WAREHOUSE_BINS-0003"] |
| zone | TEXT | 库区 | NOT NULL | — | ["仓库库位-zone-01", "仓库库位-zone-02", "仓库库位-zone-03"] |
| capacity_units | INTEGER | 库位容量，件 | NOT NULL | — | [1, 2, 3] |
| active | INTEGER | 启用标志 | NOT NULL | — | [1] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### erp_supply.items — 物料主档

一行一种库存物料

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| item_code | TEXT | 物料业务编码；等于销售产品SKU | UNIQUE,NOT NULL | crm_sales.products.sku（业务关联） | ["SKU001", "SKU002", "SKU003"] |
| item_name | TEXT | 物料名称 | NOT NULL | — | ["物料主档-item_name-01", "物料主档-item_name-02", "物料主档-item_name-03"] |
| unit | TEXT | 计量单位 | NOT NULL | — | ["件"] |
| standard_cost_cents | INTEGER | 标准单位成本，分 | NOT NULL | — | [1100, 1200, 1300] |
| reorder_point | INTEGER | 补货阈值，件 | NOT NULL | — | [1, 2, 3] |
| status | TEXT | active或inactive | NOT NULL | — | ["active"] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### erp_supply.supplier_items — 供应商物料报价

一行一个供应商对一种物料的报价

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| supplier_id | INTEGER | 供应商ID | NOT NULL | erp_supply.suppliers.id（业务关联） | [1, 2, 3] |
| item_id | INTEGER | 物料ID | NOT NULL | erp_supply.items.id（业务关联） | [1, 2, 3] |
| supplier_sku | TEXT | 供应商侧物料编码 | NOT NULL | — | ["供应商物料报价-supplier_sku-01", "供应商物料报价-supplier_sku-02", "供应商物料报价-supplier_sku-03"] |
| purchase_price_cents | INTEGER | 采购单价，分 | NOT NULL | — | [1100, 1200, 1300] |
| lead_time_days | INTEGER | 供货周期天数 | NOT NULL | — | [1, 2, 3] |
| minimum_quantity | INTEGER | 最小采购数量 | NOT NULL | — | [1, 2, 3] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### erp_supply.purchase_orders — 采购订单

一行一张采购订单

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| po_no | TEXT | 采购订单编号 | UNIQUE,NOT NULL | — | ["PO0001", "PO0002", "PO0003"] |
| supplier_id | INTEGER | 供应商ID | NOT NULL | erp_supply.suppliers.id（外键） | [1, 2, 3] |
| ordered_on | TEXT | 采购日期 | NOT NULL | — | ["2026-08-01", "2026-09-02", "2026-10-03"] |
| expected_on | TEXT | 预计到货日期 | NOT NULL | — | ["2026-08-01", "2026-09-02", "2026-10-03"] |
| status | TEXT | received或open | NOT NULL | — | ["received"] |
| total_cents | INTEGER | 采购金额，分 | NOT NULL | — | [4800, 9000, 13600] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### erp_supply.purchase_order_items — 采购订单明细

一行一条采购物料行

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| purchase_order_id | INTEGER | 采购订单ID | NOT NULL | erp_supply.purchase_orders.id（外键） | [1, 2, 3] |
| item_id | INTEGER | 物料ID | NOT NULL | erp_supply.items.id（业务关联） | [1, 2, 3] |
| quantity | INTEGER | 采购数量 | NOT NULL | — | [2, 3, 4] |
| unit_cost_cents | INTEGER | 采购单位成本，分 | NOT NULL | — | [1100, 1200, 1300] |
| line_total_cents | INTEGER | 采购行总额，分 | NOT NULL | — | [2200, 3600, 5200] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### erp_supply.goods_receipts — 采购收货单

一行一张采购收货单

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| receipt_no | TEXT | 收货编号 | UNIQUE,NOT NULL | — | ["GOODS_RECEIPTS-0001", "GOODS_RECEIPTS-0002", "GOODS_RECEIPTS-0003"] |
| purchase_order_id | INTEGER | 采购订单ID | NOT NULL | erp_supply.purchase_orders.id（业务关联） | [1, 2, 3] |
| warehouse_id | INTEGER | 收货仓库ID | NOT NULL | erp_supply.warehouses.id（业务关联） | [1, 2, 3] |
| received_on | TEXT | 收货日期 | NOT NULL | — | ["2026-08-01", "2026-09-02", "2026-10-03"] |
| status | TEXT | accepted或pending | NOT NULL | — | ["accepted"] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### erp_supply.goods_receipt_items — 收货明细

一行一条收货物料明细

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| receipt_id | INTEGER | 收货单ID | NOT NULL | erp_supply.goods_receipts.id（业务关联） | [1, 2, 3] |
| item_id | INTEGER | 物料ID | NOT NULL | erp_supply.items.id（业务关联） | [1, 2, 3] |
| received_quantity | INTEGER | 收货数量 | NOT NULL | — | [11, 12, 13] |
| accepted_quantity | INTEGER | 验收合格数量 | NOT NULL | — | [10, 11, 12] |
| rejected_quantity | INTEGER | 不合格数量 | NOT NULL | — | [1] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### erp_supply.inventory_balances — 库存余额

一行一种物料在一个仓库的当前快照；与流水独立生成

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| warehouse_id | INTEGER | 仓库ID | NOT NULL | erp_supply.warehouses.id（业务关联） | [1, 2, 3] |
| item_id | INTEGER | 物料ID | NOT NULL | erp_supply.items.id（业务关联） | [1, 2, 3] |
| on_hand_quantity | INTEGER | 在库数量 | NOT NULL | — | [51, 52, 53] |
| reserved_quantity | INTEGER | 预留数量 | NOT NULL | — | [1, 2, 3] |
| snapshot_on | TEXT | 快照日期 | NOT NULL | — | ["2026-10-20"] |
| unit_cost_cents | INTEGER | 单位库存成本，分 | NOT NULL | — | [1100, 1200, 1300] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### erp_supply.inventory_movements — 库存流水

一行一笔物料出入库；用于期间变动，不直接等于余额快照

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| warehouse_id | INTEGER | 仓库ID | NOT NULL | erp_supply.warehouses.id（业务关联） | [1, 2, 3] |
| item_id | INTEGER | 物料ID | NOT NULL | erp_supply.items.id（业务关联） | [1, 2, 3] |
| movement_type | TEXT | in或out | NOT NULL | — | ["in", "out"] |
| quantity | INTEGER | 有符号变动数量，入库正出库负 | NOT NULL | — | [1, -2, 3] |
| movement_on | TEXT | 业务日期 | NOT NULL | — | ["2026-08-01", "2026-09-02", "2026-10-03"] |
| source_no | TEXT | 来源凭证号 | NOT NULL | — | ["INVENTORY_MOVEMENTS-0001", "INVENTORY_MOVEMENTS-0002", "INVENTORY_MOVEMENTS-0003"] |
| unit_cost_cents | INTEGER | 单位成本，分 | NOT NULL | — | [1100, 1200, 1300] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### erp_supply.stock_transfers — 调拨单

一行一张跨仓调拨单

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| transfer_no | TEXT | 调拨编号 | UNIQUE,NOT NULL | — | ["STOCK_TRANSFERS-0001", "STOCK_TRANSFERS-0002", "STOCK_TRANSFERS-0003"] |
| from_warehouse_id | INTEGER | 调出仓库ID | NOT NULL | erp_supply.warehouses.id（业务关联） | [1, 2, 3] |
| to_warehouse_id | INTEGER | 调入仓库ID，不等于调出仓库 | NOT NULL | erp_supply.warehouses.id（业务关联） | [2, 3, 4] |
| transfer_on | TEXT | 调拨日期 | NOT NULL | — | ["2026-08-01", "2026-09-02", "2026-10-03"] |
| status | TEXT | completed或pending | NOT NULL | — | ["completed"] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### erp_supply.stock_transfer_items — 调拨明细

一行一张调拨单中的一种物料

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| transfer_id | INTEGER | 调拨单ID | NOT NULL | erp_supply.stock_transfers.id（业务关联） | [1, 2, 3] |
| item_id | INTEGER | 物料ID | NOT NULL | erp_supply.items.id（业务关联） | [1, 2, 3] |
| quantity | INTEGER | 调拨数量 | NOT NULL | — | [2, 3, 4] |
| unit_cost_cents | INTEGER | 单位成本，分 | NOT NULL | — | [1100, 1200, 1300] |
| notes | TEXT | 备注 | 可空 | — | ["合成测试备注", null] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### erp_supply.stocktakes — 盘点单

一行一张仓库盘点单

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| stocktake_no | TEXT | 盘点编号 | UNIQUE,NOT NULL | — | ["STOCKTAKES-0001", "STOCKTAKES-0002", "STOCKTAKES-0003"] |
| warehouse_id | INTEGER | 仓库ID | NOT NULL | erp_supply.warehouses.id（业务关联） | [1, 2, 3] |
| counted_on | TEXT | 盘点日期 | NOT NULL | — | ["2026-08-01", "2026-09-02", "2026-10-03"] |
| status | TEXT | completed或pending | NOT NULL | — | ["completed"] |
| counter_name | TEXT | 盘点人员 | NOT NULL | — | ["盘点单-counter_name-01", "盘点单-counter_name-02", "盘点单-counter_name-03"] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### erp_supply.stocktake_items — 盘点明细

一行一种物料的盘点记录

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| stocktake_id | INTEGER | 盘点单ID | NOT NULL | erp_supply.stocktakes.id（业务关联） | [1, 2, 3] |
| item_id | INTEGER | 物料ID | NOT NULL | erp_supply.items.id（业务关联） | [1, 2, 3] |
| book_quantity | INTEGER | 账面数量 | NOT NULL | — | [51, 52, 53] |
| counted_quantity | INTEGER | 实盘数量 | NOT NULL | — | [50, 51, 52] |
| variance_quantity | INTEGER | 实盘减账面差异数量 | NOT NULL | — | [-1] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### erp_supply.shipments — 销售发货单

一行一张发货单；一个销售订单可拆分发货

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| shipment_no | TEXT | 发货单编号 | UNIQUE,NOT NULL | — | ["SHIPMENTS-0001", "SHIPMENTS-0002", "SHIPMENTS-0003"] |
| sales_order_no | TEXT | 销售订单业务编号，关联CRM订单号 | NOT NULL | crm_sales.orders.order_no（业务关联） | ["SO0001", "SO0002", "SO0003"] |
| warehouse_id | INTEGER | 发货仓库ID | NOT NULL | erp_supply.warehouses.id（业务关联） | [1, 2, 3] |
| carrier_id | INTEGER | 承运商ID | NOT NULL | erp_supply.carriers.id（业务关联） | [1, 2, 3] |
| shipped_on | TEXT | 发货日期 | NOT NULL | — | ["2026-08-01", "2026-09-02", "2026-10-03"] |
| status | TEXT | delivered或in_transit | NOT NULL | — | ["delivered"] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### erp_supply.shipment_items — 发货明细

一行一条发货物料明细

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| shipment_id | INTEGER | 发货单ID | NOT NULL | erp_supply.shipments.id（业务关联） | [1, 2, 3] |
| item_id | INTEGER | 物料ID | NOT NULL | erp_supply.items.id（业务关联） | [1, 2, 3] |
| quantity | INTEGER | 发货数量 | NOT NULL | — | [2, 3, 4] |
| lot_no | TEXT | 批次号 | NOT NULL | — | ["SHIPMENT_ITEMS-0001", "SHIPMENT_ITEMS-0002", "SHIPMENT_ITEMS-0003"] |
| notes | TEXT | 备注 | 可空 | — | ["合成测试备注", null] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### erp_supply.carriers — 承运商

一行一个承运商

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| carrier_code | TEXT | 承运商编码 | UNIQUE,NOT NULL | — | ["CARRIERS-0001", "CARRIERS-0002", "CARRIERS-0003"] |
| carrier_name | TEXT | 承运商名称 | NOT NULL | — | ["承运商-carrier_name-01", "承运商-carrier_name-02", "承运商-carrier_name-03"] |
| service_type | TEXT | 运输类型 | NOT NULL | — | ["承运商-service_type-01", "承运商-service_type-02", "承运商-service_type-03"] |
| phone | TEXT | 模拟电话 | 可空 | — | ["SYNTH-00001", "SYNTH-00002", "SYNTH-00003"] |
| active | INTEGER | 启用标志 | NOT NULL | — | [1] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### erp_supply.quality_inspections — 采购质检记录

一行一种收货物料的质检记录

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| inspection_no | TEXT | 质检单号 | UNIQUE,NOT NULL | — | ["QUALITY_INSPECTIONS-0001", "QUALITY_INSPECTIONS-0002", "QUALITY_INSPECTIONS-0003"] |
| receipt_id | INTEGER | 收货单ID | NOT NULL | erp_supply.goods_receipts.id（业务关联） | [1, 2, 3] |
| item_id | INTEGER | 物料ID | NOT NULL | erp_supply.items.id（业务关联） | [1, 2, 3] |
| inspected_quantity | INTEGER | 检测数量 | NOT NULL | — | [11, 12, 13] |
| defect_quantity | INTEGER | 缺陷数量 | NOT NULL | — | [1] |
| inspected_on | TEXT | 检测日期 | NOT NULL | — | ["2026-08-01", "2026-09-02", "2026-10-03"] |
| result | TEXT | pass或fail | NOT NULL | — | ["pass"] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### finance.customers — 财务客户账户

一行一个客户财务账户；区别于CRM客户档案

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1001, 1002, 1003] |
| customer_code | TEXT | 客户业务编码，关联CRM客户编码；本表ID不可直接关联CRM ID | UNIQUE,NOT NULL | crm_sales.customers.customer_code（业务关联） | ["C001", "C002", "C003"] |
| account_name | TEXT | 财务账户名称 | NOT NULL | — | ["财务客户账户-account_name-01", "财务客户账户-account_name-02", "财务客户账户-account_name-03"] |
| tax_no | TEXT | 模拟纳税识别号 | UNIQUE,NOT NULL | — | ["TAX-finance-00001", "TAX-finance-00002", "TAX-finance-00003"] |
| credit_limit_cents | INTEGER | 财务授信额度，分 | NOT NULL | — | [1100, 1200, 1300] |
| payment_terms_days | INTEGER | 收款账期天数 | NOT NULL | — | [1, 2, 3] |
| status | TEXT | active或inactive | NOT NULL | — | ["active"] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### finance.vendors — 财务供应商账户

一行一个供应商财务账户

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| supplier_code | TEXT | 供应商业务编码，关联ERP供应商编码 | UNIQUE,NOT NULL | erp_supply.suppliers.supplier_code（业务关联） | ["S001", "S002", "S003"] |
| account_name | TEXT | 供应商账户名称 | NOT NULL | — | ["财务供应商账户-account_name-01", "财务供应商账户-account_name-02", "财务供应商账户-account_name-03"] |
| tax_no | TEXT | 模拟税号 | UNIQUE,NOT NULL | — | ["TAX-finance-00001", "TAX-finance-00002", "TAX-finance-00003"] |
| payment_terms_days | INTEGER | 付款账期天数 | NOT NULL | — | [1, 2, 3] |
| status | TEXT | active或inactive | NOT NULL | — | ["active"] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### finance.bank_accounts — 企业银行账户

一行一个模拟银行账户

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| account_code | TEXT | 内部账户编码 | UNIQUE,NOT NULL | — | ["BANK_ACCOUNTS-0001", "BANK_ACCOUNTS-0002", "BANK_ACCOUNTS-0003"] |
| bank_name | TEXT | 银行名称 | NOT NULL | — | ["企业银行账户-bank_name-01", "企业银行账户-bank_name-02", "企业银行账户-bank_name-03"] |
| masked_account | TEXT | 模拟脱敏账号 | NOT NULL | — | ["SYNTH-****-0001", "SYNTH-****-0002", "SYNTH-****-0003"] |
| currency | TEXT | 币种CNY | NOT NULL | — | ["CNY"] |
| active | INTEGER | 启用标志 | NOT NULL | — | [1] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### finance.invoices — 销项发票

一行一张销售发票；可多张对应同一订单

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| invoice_no | TEXT | 发票编号 | UNIQUE,NOT NULL | — | ["INVOICES-0001", "INVOICES-0002", "INVOICES-0003"] |
| customer_id | INTEGER | 财务客户账户ID，不是CRM客户ID | NOT NULL | finance.customers.id（外键） | [1001, 1002, 1003] |
| sales_order_no | TEXT | CRM销售订单号 | NOT NULL | crm_sales.orders.order_no（业务关联） | ["SO0001", "SO0002", "SO0003"] |
| issued_on | TEXT | 开票日期 | NOT NULL | — | ["2026-08-01", "2026-09-02", "2026-10-03"] |
| net_cents | INTEGER | 未税金额，分 | NOT NULL | — | [2300, 2700, 3100] |
| tax_cents | INTEGER | 税额，分 | NOT NULL | — | [299, 351, 403] |
| gross_cents | INTEGER | 含税金额，分 | NOT NULL | — | [2599, 3051, 3503] |
| status | TEXT | issued或void | NOT NULL | — | ["issued", "void"] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### finance.invoice_lines — 销项发票明细

一行一张发票的一条商品明细

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| invoice_id | INTEGER | 发票ID | NOT NULL | finance.invoices.id（外键） | [1, 2, 3] |
| sku | TEXT | 销售产品业务编码 | NOT NULL | crm_sales.products.sku（业务关联） | ["SKU001", "SKU002", "SKU003"] |
| quantity | INTEGER | 开票数量 | NOT NULL | — | [2, 3, 4] |
| net_cents | INTEGER | 该行未税金额，分 | NOT NULL | — | [1100, 1200, 1300] |
| tax_cents | INTEGER | 该行税额，分 | NOT NULL | — | [143, 156, 169] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### finance.receipts — 客户收款

一行一笔实际收款；不等同于销售额

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| receipt_no | TEXT | 收款流水号 | UNIQUE,NOT NULL | — | ["RECEIPTS-0001", "RECEIPTS-0002", "RECEIPTS-0003"] |
| customer_id | INTEGER | 财务客户ID | NOT NULL | finance.customers.id（业务关联） | [1001, 1002, 1003] |
| bank_account_id | INTEGER | 收款银行账户ID | NOT NULL | finance.bank_accounts.id（业务关联） | [1, 2, 3] |
| received_on | TEXT | 到账日期 | NOT NULL | — | ["2026-08-01", "2026-09-02", "2026-10-03"] |
| amount_cents | INTEGER | 收款金额，分 | NOT NULL | — | [1000, 0] |
| status | TEXT | posted或reversed | NOT NULL | — | ["posted", "reversed"] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### finance.receipt_allocations — 收款核销明细

一行一笔收款分配到一张发票的金额

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| receipt_id | INTEGER | 收款ID | NOT NULL | finance.receipts.id（业务关联） | [1, 2, 3] |
| invoice_id | INTEGER | 发票ID | NOT NULL | finance.invoices.id（业务关联） | [1, 2, 3] |
| allocated_cents | INTEGER | 核销金额，分 | NOT NULL | — | [500, 0] |
| allocated_on | TEXT | 核销日期 | NOT NULL | — | ["2026-08-01", "2026-09-02", "2026-10-03"] |
| notes | TEXT | 备注 | 可空 | — | ["合成测试备注", null] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### finance.receivables — 应收余额

一行一张发票的余额快照

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| invoice_id | INTEGER | 发票ID，本表内唯一 | UNIQUE,NOT NULL | finance.invoices.id（业务关联） | [1, 2, 3] |
| customer_id | INTEGER | 财务客户ID | NOT NULL | finance.customers.id（业务关联） | [1001, 1002, 1003] |
| due_on | TEXT | 到期日期 | NOT NULL | — | ["2026-10-15", "2026-09-15"] |
| original_cents | INTEGER | 发票原始含税金额，分 | NOT NULL | — | [2599, 3051, 3503] |
| outstanding_cents | INTEGER | 未收余额，分 | NOT NULL | — | [1599, 2051, 2503] |
| snapshot_on | TEXT | 快照日期 | NOT NULL | — | ["2026-10-20"] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### finance.vendor_invoices — 进项发票

一行一张供应商发票

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| invoice_no | TEXT | 进项发票编号 | UNIQUE,NOT NULL | — | ["VENDOR_INVOICES-0001", "VENDOR_INVOICES-0002", "VENDOR_INVOICES-0003"] |
| vendor_id | INTEGER | 财务供应商ID | NOT NULL | finance.vendors.id（业务关联） | [1, 2, 3] |
| purchase_order_no | TEXT | ERP采购订单号 | NOT NULL | erp_supply.purchase_orders.po_no（业务关联） | ["PO0001", "PO0002", "PO0003"] |
| issued_on | TEXT | 开票日期 | NOT NULL | — | ["2026-08-01", "2026-09-02", "2026-10-03"] |
| gross_cents | INTEGER | 含税金额，分 | NOT NULL | — | [1100, 1200, 1300] |
| status | TEXT | issued或void | NOT NULL | — | ["issued", "void"] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### finance.payments — 供应商付款

一行一笔实际付款

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| payment_no | TEXT | 付款流水号 | UNIQUE,NOT NULL | — | ["PAYMENTS-0001", "PAYMENTS-0002", "PAYMENTS-0003"] |
| vendor_id | INTEGER | 财务供应商ID | NOT NULL | finance.vendors.id（业务关联） | [1, 2, 3] |
| bank_account_id | INTEGER | 付款银行账户ID | NOT NULL | finance.bank_accounts.id（业务关联） | [1, 2, 3] |
| paid_on | TEXT | 付款日期 | NOT NULL | — | ["2026-08-01", "2026-09-02", "2026-10-03"] |
| amount_cents | INTEGER | 付款金额，分 | NOT NULL | — | [550, 600, 0] |
| status | TEXT | posted或reversed | NOT NULL | — | ["posted", "reversed"] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### finance.payment_allocations — 付款核销明细

一行一笔付款分配到一张进项发票的金额

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| payment_id | INTEGER | 付款ID | NOT NULL | finance.payments.id（业务关联） | [1, 2, 3] |
| vendor_invoice_id | INTEGER | 进项发票ID | NOT NULL | finance.vendor_invoices.id（业务关联） | [1, 2, 3] |
| allocated_cents | INTEGER | 核销金额，分 | NOT NULL | — | [275, 300, 0] |
| allocated_on | TEXT | 核销日期 | NOT NULL | — | ["2026-08-01", "2026-09-02", "2026-10-03"] |
| notes | TEXT | 备注 | 可空 | — | ["合成测试备注", null] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### finance.payables — 应付余额

一行一张进项发票的余额快照

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| vendor_invoice_id | INTEGER | 进项发票ID，本表内唯一 | UNIQUE,NOT NULL | finance.vendor_invoices.id（业务关联） | [1, 2, 3] |
| vendor_id | INTEGER | 财务供应商ID | NOT NULL | finance.vendors.id（业务关联） | [1, 2, 3] |
| due_on | TEXT | 到期日期 | NOT NULL | — | ["2026-10-15", "2026-09-15"] |
| outstanding_cents | INTEGER | 未付余额，分 | NOT NULL | — | [550, 600, 700] |
| snapshot_on | TEXT | 快照日期 | NOT NULL | — | ["2026-10-20"] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### finance.cost_centers — 成本中心

一行一个成本中心

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| center_code | TEXT | 成本中心编码 | UNIQUE,NOT NULL | — | ["COST_CENTERS-0001", "COST_CENTERS-0002", "COST_CENTERS-0003"] |
| center_name | TEXT | 成本中心名称 | NOT NULL | — | ["成本中心-center_name-01", "成本中心-center_name-02", "成本中心-center_name-03"] |
| department | TEXT | 所属部门 | NOT NULL | — | ["成本中心-department-01", "成本中心-department-02", "成本中心-department-03"] |
| manager_name | TEXT | 负责人 | NOT NULL | — | ["成本中心-manager_name-01", "成本中心-manager_name-02", "成本中心-manager_name-03"] |
| active | INTEGER | 启用标志 | NOT NULL | — | [1] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### finance.expense_claims — 费用报销单

一行一张报销单

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| claim_no | TEXT | 报销编号 | UNIQUE,NOT NULL | — | ["EXPENSE_CLAIMS-0001", "EXPENSE_CLAIMS-0002", "EXPENSE_CLAIMS-0003"] |
| employee_code | TEXT | 报销员工编码 | NOT NULL | — | ["EXPENSE_CLAIMS-0001", "EXPENSE_CLAIMS-0002", "EXPENSE_CLAIMS-0003"] |
| cost_center_id | INTEGER | 成本中心ID | NOT NULL | finance.cost_centers.id（业务关联） | [1, 2, 3] |
| claimed_on | TEXT | 报销日期 | NOT NULL | — | ["2026-08-01", "2026-09-02", "2026-10-03"] |
| total_cents | INTEGER | 报销明细合计，分 | NOT NULL | — | [3700, 3900, 4100] |
| status | TEXT | approved或pending | NOT NULL | — | ["approved"] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### finance.expense_lines — 报销明细

一行一个费用项目

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| claim_id | INTEGER | 报销单ID | NOT NULL | finance.expense_claims.id（业务关联） | [1, 2, 3] |
| category | TEXT | 费用类别 | NOT NULL | — | ["报销明细-category-01", "报销明细-category-02", "报销明细-category-03"] |
| occurred_on | TEXT | 费用发生日期 | NOT NULL | — | ["2026-08-01", "2026-09-02", "2026-10-03"] |
| amount_cents | INTEGER | 费用金额，分 | NOT NULL | — | [1100, 1200, 1300] |
| description | TEXT | 费用事由 | NOT NULL | — | ["报销明细合成记录1", "报销明细合成记录2", "报销明细合成记录3"] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### finance.gl_accounts — 会计科目

一行一个会计科目

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| account_code | TEXT | 会计科目编码 | UNIQUE,NOT NULL | — | ["GL_ACCOUNTS-0001", "GL_ACCOUNTS-0002", "GL_ACCOUNTS-0003"] |
| account_name | TEXT | 科目名称 | NOT NULL | — | ["会计科目-account_name-01", "会计科目-account_name-02", "会计科目-account_name-03"] |
| account_type | TEXT | asset或liability或income或expense | NOT NULL | — | ["liability", "income", "expense"] |
| normal_balance | TEXT | debit或credit | NOT NULL | — | ["debit", "credit"] |
| active | INTEGER | 启用标志 | NOT NULL | — | [1] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### finance.journal_entries — 会计凭证

一行一张会计凭证

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| entry_no | TEXT | 凭证编号 | UNIQUE,NOT NULL | — | ["JOURNAL_ENTRIES-0001", "JOURNAL_ENTRIES-0002", "JOURNAL_ENTRIES-0003"] |
| posting_on | TEXT | 记账日期 | NOT NULL | — | ["2026-08-01", "2026-09-02", "2026-10-03"] |
| period | TEXT | 会计期间 YYYY-MM | NOT NULL | — | ["2026-08", "2026-09", "2026-10"] |
| source_no | TEXT | 来源单号，仅描述，不保证可关联 | NOT NULL | — | ["JOURNAL_ENTRIES-0001", "JOURNAL_ENTRIES-0002", "JOURNAL_ENTRIES-0003"] |
| status | TEXT | posted或draft | NOT NULL | — | ["posted"] |
| description | TEXT | 凭证摘要 | NOT NULL | — | ["会计凭证合成记录1", "会计凭证合成记录2", "会计凭证合成记录3"] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### finance.journal_lines — 会计分录

一行一条借方或贷方分录；同凭证借贷平衡

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| entry_id | INTEGER | 会计凭证ID | NOT NULL | finance.journal_entries.id（业务关联） | [1, 2, 3] |
| account_id | INTEGER | 会计科目ID | NOT NULL | finance.gl_accounts.id（业务关联） | [1, 2, 3] |
| cost_center_id | INTEGER | 成本中心ID | NOT NULL | finance.cost_centers.id（业务关联） | [1, 2, 3] |
| debit_cents | INTEGER | 借方金额，分 | NOT NULL | — | [1000, 0, 2000] |
| credit_cents | INTEGER | 贷方金额，分 | NOT NULL | — | [0, 1000, 2000] |
| description | TEXT | 分录摘要 | NOT NULL | — | ["会计分录合成记录1", "会计分录合成记录2", "会计分录合成记录3"] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### finance.budgets — 预算

一行一个成本中心在某期间的预算

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| cost_center_id | INTEGER | 成本中心ID | NOT NULL | finance.cost_centers.id（业务关联） | [1, 2, 3] |
| period | TEXT | 预算期间 YYYY-MM | NOT NULL | — | ["2026-08", "2026-09", "2026-10"] |
| category | TEXT | 预算类别 | NOT NULL | — | ["预算-category-01", "预算-category-02", "预算-category-03"] |
| amount_cents | INTEGER | 预算金额，分 | NOT NULL | — | [1100, 1200, 1300] |
| version | TEXT | 预算版本 | NOT NULL | — | ["v1"] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

### finance.exchange_rates — 汇率参考

一行一个日期一个币种对的汇率；本样本交易仅CNY

| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |
|---|---|---|---|---|---|
| id | INTEGER | 本表记录主键；不同表的 id 不可直接关联 | PK,UNIQUE,NOT NULL | — | [1, 2, 3] |
| rate_date | TEXT | 汇率日期 | NOT NULL | — | ["2026-08-01", "2026-09-02", "2026-10-03"] |
| from_currency | TEXT | 原币CNY | NOT NULL | — | ["CNY"] |
| to_currency | TEXT | 目标币USD | NOT NULL | — | ["USD"] |
| rate | REAL | 一单位原币可兑换的目标币数量 | NOT NULL | — | [0.14] |
| source | TEXT | 模拟来源，非真实行情 | NOT NULL | — | ["synthetic"] |
| created_at | TEXT | 记录创建时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |
| updated_at | TEXT | 记录更新时间，ISO 8601，本地时间 Asia/Shanghai | NOT NULL | — | ["2026-08-01T09:00:00+08:00", "2026-09-02T09:00:00+08:00", "2026-10-03T09:00:00+08:00"] |

## 关联目录

| 子表字段 | 父表字段 | 子→父基数 | 来源 |
|---|---|---|---|
| crm_sales.customers.region_id | crm_sales.regions.id | many-to-one | curated_business_relation |
| crm_sales.customers.owner_id | crm_sales.sales_reps.id | many-to-one | curated_business_relation |
| crm_sales.contacts.customer_id | crm_sales.customers.id | many-to-one | curated_business_relation |
| crm_sales.sales_reps.region_id | crm_sales.regions.id | many-to-one | curated_business_relation |
| crm_sales.products.category_id | crm_sales.product_categories.id | many-to-one | curated_business_relation |
| crm_sales.price_lists.product_id | crm_sales.products.id | many-to-one | curated_business_relation |
| crm_sales.leads.owner_id | crm_sales.sales_reps.id | many-to-one | curated_business_relation |
| crm_sales.opportunities.customer_id | crm_sales.customers.id | many-to-one | curated_business_relation |
| crm_sales.opportunities.owner_id | crm_sales.sales_reps.id | many-to-one | curated_business_relation |
| crm_sales.quotes.customer_id | crm_sales.customers.id | many-to-one | curated_business_relation |
| crm_sales.quotes.opportunity_id | crm_sales.opportunities.id | many-to-one | curated_business_relation |
| crm_sales.quote_items.quote_id | crm_sales.quotes.id | many-to-one | curated_business_relation |
| crm_sales.quote_items.product_id | crm_sales.products.id | many-to-one | curated_business_relation |
| crm_sales.orders.customer_id | crm_sales.customers.id | many-to-one | declared_foreign_key |
| crm_sales.orders.rep_id | crm_sales.sales_reps.id | many-to-one | curated_business_relation |
| crm_sales.order_items.order_id | crm_sales.orders.id | many-to-one | declared_foreign_key |
| crm_sales.order_items.product_id | crm_sales.products.id | many-to-one | curated_business_relation |
| crm_sales.sales_returns.order_item_id | crm_sales.order_items.id | many-to-one | curated_business_relation |
| crm_sales.contracts.customer_id | crm_sales.customers.id | many-to-one | curated_business_relation |
| crm_sales.customer_addresses.customer_id | crm_sales.customers.id | many-to-one | curated_business_relation |
| crm_sales.customer_tags.customer_id | crm_sales.customers.id | many-to-one | curated_business_relation |
| crm_sales.campaign_members.campaign_id | crm_sales.campaigns.id | many-to-one | curated_business_relation |
| crm_sales.campaign_members.customer_id | crm_sales.customers.id | many-to-one | curated_business_relation |
| crm_sales.support_tickets.customer_id | crm_sales.customers.id | many-to-one | curated_business_relation |
| crm_sales.support_tickets.order_id | crm_sales.orders.id | many-to-one | curated_business_relation |
| erp_supply.supplier_contacts.supplier_id | erp_supply.suppliers.id | many-to-one | curated_business_relation |
| erp_supply.warehouse_bins.warehouse_id | erp_supply.warehouses.id | many-to-one | curated_business_relation |
| erp_supply.supplier_items.supplier_id | erp_supply.suppliers.id | many-to-one | curated_business_relation |
| erp_supply.supplier_items.item_id | erp_supply.items.id | many-to-one | curated_business_relation |
| erp_supply.purchase_orders.supplier_id | erp_supply.suppliers.id | many-to-one | declared_foreign_key |
| erp_supply.purchase_order_items.purchase_order_id | erp_supply.purchase_orders.id | many-to-one | declared_foreign_key |
| erp_supply.purchase_order_items.item_id | erp_supply.items.id | many-to-one | curated_business_relation |
| erp_supply.goods_receipts.purchase_order_id | erp_supply.purchase_orders.id | many-to-one | curated_business_relation |
| erp_supply.goods_receipts.warehouse_id | erp_supply.warehouses.id | many-to-one | curated_business_relation |
| erp_supply.goods_receipt_items.receipt_id | erp_supply.goods_receipts.id | many-to-one | curated_business_relation |
| erp_supply.goods_receipt_items.item_id | erp_supply.items.id | many-to-one | curated_business_relation |
| erp_supply.inventory_balances.warehouse_id | erp_supply.warehouses.id | many-to-one | curated_business_relation |
| erp_supply.inventory_balances.item_id | erp_supply.items.id | many-to-one | curated_business_relation |
| erp_supply.inventory_movements.warehouse_id | erp_supply.warehouses.id | many-to-one | curated_business_relation |
| erp_supply.inventory_movements.item_id | erp_supply.items.id | many-to-one | curated_business_relation |
| erp_supply.stock_transfers.from_warehouse_id | erp_supply.warehouses.id | many-to-one | curated_business_relation |
| erp_supply.stock_transfers.to_warehouse_id | erp_supply.warehouses.id | many-to-one | curated_business_relation |
| erp_supply.stock_transfer_items.transfer_id | erp_supply.stock_transfers.id | many-to-one | curated_business_relation |
| erp_supply.stock_transfer_items.item_id | erp_supply.items.id | many-to-one | curated_business_relation |
| erp_supply.stocktakes.warehouse_id | erp_supply.warehouses.id | many-to-one | curated_business_relation |
| erp_supply.stocktake_items.stocktake_id | erp_supply.stocktakes.id | many-to-one | curated_business_relation |
| erp_supply.stocktake_items.item_id | erp_supply.items.id | many-to-one | curated_business_relation |
| erp_supply.shipments.warehouse_id | erp_supply.warehouses.id | many-to-one | curated_business_relation |
| erp_supply.shipments.carrier_id | erp_supply.carriers.id | many-to-one | curated_business_relation |
| erp_supply.shipment_items.shipment_id | erp_supply.shipments.id | many-to-one | curated_business_relation |
| erp_supply.shipment_items.item_id | erp_supply.items.id | many-to-one | curated_business_relation |
| erp_supply.quality_inspections.receipt_id | erp_supply.goods_receipts.id | many-to-one | curated_business_relation |
| erp_supply.quality_inspections.item_id | erp_supply.items.id | many-to-one | curated_business_relation |
| finance.invoices.customer_id | finance.customers.id | many-to-one | declared_foreign_key |
| finance.invoice_lines.invoice_id | finance.invoices.id | many-to-one | declared_foreign_key |
| finance.receipts.customer_id | finance.customers.id | many-to-one | curated_business_relation |
| finance.receipts.bank_account_id | finance.bank_accounts.id | many-to-one | curated_business_relation |
| finance.receipt_allocations.receipt_id | finance.receipts.id | many-to-one | curated_business_relation |
| finance.receipt_allocations.invoice_id | finance.invoices.id | many-to-one | curated_business_relation |
| finance.receivables.customer_id | finance.customers.id | many-to-one | curated_business_relation |
| finance.vendor_invoices.vendor_id | finance.vendors.id | many-to-one | curated_business_relation |
| finance.payments.vendor_id | finance.vendors.id | many-to-one | curated_business_relation |
| finance.payments.bank_account_id | finance.bank_accounts.id | many-to-one | curated_business_relation |
| finance.payment_allocations.payment_id | finance.payments.id | many-to-one | curated_business_relation |
| finance.payment_allocations.vendor_invoice_id | finance.vendor_invoices.id | many-to-one | curated_business_relation |
| finance.payables.vendor_id | finance.vendors.id | many-to-one | curated_business_relation |
| finance.expense_claims.cost_center_id | finance.cost_centers.id | many-to-one | curated_business_relation |
| finance.expense_lines.claim_id | finance.expense_claims.id | many-to-one | curated_business_relation |
| finance.journal_lines.entry_id | finance.journal_entries.id | many-to-one | curated_business_relation |
| finance.journal_lines.account_id | finance.gl_accounts.id | many-to-one | curated_business_relation |
| finance.journal_lines.cost_center_id | finance.cost_centers.id | many-to-one | curated_business_relation |
| finance.budgets.cost_center_id | finance.cost_centers.id | many-to-one | curated_business_relation |
| finance.receivables.invoice_id | finance.invoices.id | one-to-one | curated_business_relation |
| finance.payables.vendor_invoice_id | finance.vendor_invoices.id | one-to-one | curated_business_relation |
| finance.customers.customer_code | crm_sales.customers.customer_code | one-to-one | curated_business_relation |
| finance.vendors.supplier_code | erp_supply.suppliers.supplier_code | one-to-one | curated_business_relation |
| erp_supply.items.item_code | crm_sales.products.sku | one-to-one | curated_business_relation |
| finance.invoices.sales_order_no | crm_sales.orders.order_no | many-to-one | curated_business_relation |
| erp_supply.shipments.sales_order_no | crm_sales.orders.order_no | many-to-one | curated_business_relation |
| finance.vendor_invoices.purchase_order_no | erp_supply.purchase_orders.po_no | many-to-one | curated_business_relation |
| finance.invoice_lines.sku | crm_sales.products.sku | many-to-one | curated_business_relation |
