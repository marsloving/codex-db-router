#!/usr/bin/env python3
"""Deterministic synthetic enterprise database fixture; Python standard library only."""
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DBS = []
TABLES = []
RELS = []

def db(name, title, description, excludes):
    DBS.append(dict(name=name, title=title, description=description, excludes=excludes,
                    engine='SQLite 3', encoding='UTF-8', currency='CNY', timezone='Asia/Shanghai',
                    date_range=['2026-08-01', '2026-10-20'], synthetic=True))

def table(database, name, title, grain, fields, aliases=''):
    # Field syntax: name:type:description; ! means unique, ? means nullable.
    cols = [dict(name='id', type='INTEGER', description='本表记录主键；不同表的 id 不可直接关联', primary_key=True, unique=True, nullable=False, default=None)]
    for spec in fields.split('|'):
        key, typ, desc = spec.split(':', 2)
        nullable, unique = '?' in key, '!' in key
        cols.append(dict(name=key.replace('?', '').replace('!', ''), type=typ, description=desc,
                         primary_key=False, unique=unique, nullable=nullable, default=None))
    cols += [dict(name=n, type='TEXT', description=d, primary_key=False, unique=False, nullable=False, default=None)
             for n,d in [('created_at','记录创建时间，ISO 8601，本地时间 Asia/Shanghai'),('updated_at','记录更新时间，ISO 8601，本地时间 Asia/Shanghai')]]
    TABLES.append(dict(database=database, name=name, title=title, description=title+'；'+grain,
                       row_grain=grain, aliases=aliases.split(',') if aliases else [], columns=cols,
                       row_count=60 if name in ('orders','order_items','inventory_movements','invoice_lines','journal_lines') else 30))

def rel(child_db, child, field, parent_db, parent, parent_field='id', declared=False, description='业务关联'):
    RELS.append(dict(child_database=child_db, child_table=child, child_field=field,
                     parent_database=parent_db, parent_table=parent, parent_field=parent_field,
                     cardinality='many-to-one', child_unique=False, parent_unique=True,
                     source='declared_foreign_key' if declared else 'curated_business_relation',
                     database_enforced=declared, description=description))

db('crm_sales','客户与销售库','客户档案、销售线索、商机、报价、订单和售后；订单金额是交易口径，不等同于财务收款。','采购库存查 erp_supply；开票、收款与会计查 finance')
db('erp_supply','采购与库存库','供应商、采购订单、仓库、库存、物流与生产；产品编码对接销售产品。','客户订单查 crm_sales；供应商付款查 finance')
db('finance','财务与结算库','发票、应收应付、收付款、费用、预算与会计分录；按原币 CNY 测试。','销售订单明细查 crm_sales；实物库存查 erp_supply')

# 20 tables: CRM and sales.
table('crm_sales','regions','销售区域','一行一个销售区域','region_code!:TEXT:区域业务编码|region_name:TEXT:区域名称，如华南|active:INTEGER:启用标志，0或1', '地区,销售大区')
table('crm_sales','customers','客户主档','一行一个客户','customer_code!:TEXT:客户业务编码，跨库映射使用|customer_name:TEXT:客户名称|region_id:INTEGER:所属销售区域ID|industry:TEXT:行业|tier:TEXT:客户级别 A/B/C|status:TEXT:active或inactive|owner_id:INTEGER:销售负责人ID|phone?:TEXT:模拟电话，不是真实个人信息|email?:TEXT:模拟邮箱，example.invalid域|tax_no!:TEXT:模拟纳税识别号|credit_limit_cents:INTEGER:授信额度，人民币分|registered_on:TEXT:注册日期 YYYY-MM-DD|address:TEXT:模拟地址|contact_name:TEXT:模拟联系人|source_channel:TEXT:获客渠道|is_deleted:INTEGER:软删除标志，0或1|notes?:TEXT:客户备注', '客户,购买方')
table('crm_sales','contacts','客户联系人','一行一个客户联系人','customer_id:INTEGER:所属客户ID，可重复|contact_name:TEXT:联系人名称|role:TEXT:联系人角色|email?:TEXT:模拟邮箱|phone?:TEXT:模拟电话|is_primary:INTEGER:是否主要联系人')
table('crm_sales','sales_reps','销售人员','一行一个销售人员','rep_code!:TEXT:员工业务编码|rep_name:TEXT:员工姓名|region_id:INTEGER:所属区域ID|email:TEXT:模拟工作邮箱|active:INTEGER:在职标志')
table('crm_sales','product_categories','产品分类','一行一个产品分类','category_code!:TEXT:分类业务编码|category_name:TEXT:分类名称|description:TEXT:分类用途|active:INTEGER:启用标志')
table('crm_sales','products','销售产品','一行一个可销售产品','sku!:TEXT:产品业务编码，与ERP物料编码对接|product_name:TEXT:产品名称|category_id:INTEGER:产品分类ID|unit:TEXT:计量单位|list_price_cents:INTEGER:标价，人民币分|status:TEXT:active或inactive', '商品,SKU')
table('crm_sales','price_lists','产品价格表','一行一个产品在某渠道的价格版本','product_id:INTEGER:销售产品ID|channel:TEXT:销售渠道|price_cents:INTEGER:单价，人民币分|valid_from:TEXT:生效日期|valid_to:TEXT:失效日期')
table('crm_sales','leads','销售线索','一行一条销售线索','lead_code!:TEXT:线索编号|company_name:TEXT:潜在客户名称|owner_id:INTEGER:销售负责人ID|source_channel:TEXT:线索来源|status:TEXT:new或qualified或closed|estimated_cents:INTEGER:预估金额，分')
table('crm_sales','opportunities','销售商机','一行一个商机','opportunity_code!:TEXT:商机编号|customer_id:INTEGER:客户ID|owner_id:INTEGER:负责人ID|stage:TEXT:商机阶段|expected_cents:INTEGER:预计金额，分|expected_close_on:TEXT:预计成交日期')
table('crm_sales','quotes','销售报价','一行一份报价单','quote_no!:TEXT:报价单号|customer_id:INTEGER:客户ID|opportunity_id:INTEGER:商机ID|quote_date:TEXT:报价日期|total_cents:INTEGER:报价总额，分|status:TEXT:draft或accepted或rejected')
table('crm_sales','quote_items','报价明细','一行一个报价商品行','quote_id:INTEGER:报价单ID|product_id:INTEGER:产品ID|quantity:INTEGER:报价数量|unit_price_cents:INTEGER:报价单价，分|line_total_cents:INTEGER:数量乘单价，分')
table('crm_sales','orders','销售订单','一行一张订单；一个客户可有多张订单','order_no!:TEXT:订单业务编号，跨库对接使用|customer_id:INTEGER:客户ID，重复表示同一客户多个订单|rep_id:INTEGER:销售人员ID|order_date:TEXT:下单日期 YYYY-MM-DD|status:TEXT:paid或cancelled；取消订单不计销售额|total_cents:INTEGER:订单商品成交总额，分；等于明细合计|currency:TEXT:币种，本数据固定CNY|channel:TEXT:销售渠道', '销售单,客户订单')
table('crm_sales','order_items','订单明细','一行一个订单商品行；一张订单可有多行','order_id:INTEGER:订单ID，可重复|product_id:INTEGER:产品ID|quantity:INTEGER:成交数量|unit_price_cents:INTEGER:成交单价，分|line_total_cents:INTEGER:该行成交额，数量乘单价，分|discount_cents:INTEGER:已计入成交单价的折扣，仅供分析，不可重复扣减', '销售明细')
table('crm_sales','sales_returns','销售退货','一行一条已批准退货明细','order_item_id:INTEGER:原销售明细ID|return_no!:TEXT:退货编号|return_date:TEXT:退货日期|quantity:INTEGER:退货数量|refund_cents:INTEGER:退货金额，分|reason:TEXT:退货原因')
table('crm_sales','contracts','销售合同','一行一份合同','contract_no!:TEXT:合同编号|customer_id:INTEGER:客户ID|signed_on:TEXT:签约日期|expires_on:TEXT:到期日期|amount_cents:INTEGER:合同金额，分|status:TEXT:active或expired')
table('crm_sales','customer_addresses','客户地址','一行一个客户地址','customer_id:INTEGER:客户ID|address_type:TEXT:billing或shipping|province:TEXT:省份|city:TEXT:城市|address:TEXT:模拟详细地址|is_default:INTEGER:是否默认地址')
table('crm_sales','customer_tags','客户标签记录','一行一个客户的一条标签记录','customer_id:INTEGER:客户ID|tag_name:TEXT:标签名称|assigned_on:TEXT:赋标日期|assigned_by:TEXT:赋标人员|source_channel:TEXT:赋标来源')
table('crm_sales','campaigns','营销活动','一行一个营销活动','campaign_code!:TEXT:活动编号|campaign_name:TEXT:活动名称|start_on:TEXT:开始日期|end_on:TEXT:结束日期|budget_cents:INTEGER:活动预算，分|channel:TEXT:投放渠道')
table('crm_sales','campaign_members','活动参与客户','一行一个客户参与某活动的记录','campaign_id:INTEGER:活动ID|customer_id:INTEGER:客户ID|joined_on:TEXT:参与日期|response:TEXT:响应类型|converted:INTEGER:是否转化')
table('crm_sales','support_tickets','客户售后工单','一行一个售后工单','ticket_no!:TEXT:工单编号|customer_id:INTEGER:客户ID|order_id?:INTEGER:关联订单ID，可空|subject:TEXT:问题摘要|status:TEXT:open或closed|priority:TEXT:优先级|opened_on:TEXT:创建日期|closed_on?:TEXT:关闭日期', '客服,售后')

# 20 tables: procurement and inventory.
table('erp_supply','suppliers','供应商主档','一行一个供应商','supplier_code!:TEXT:供应商业务编码，跨库使用|supplier_name:TEXT:供应商名称|status:TEXT:active或inactive|payment_terms_days:INTEGER:账期天数|contact_name:TEXT:模拟联系人|email?:TEXT:模拟邮箱')
table('erp_supply','supplier_contacts','供应商联系人','一行一个供应商联系人','supplier_id:INTEGER:供应商ID|contact_name:TEXT:联系人姓名|role:TEXT:联系人角色|phone?:TEXT:模拟电话|email?:TEXT:模拟邮箱')
table('erp_supply','warehouses','仓库','一行一个仓库','warehouse_code!:TEXT:仓库编码|warehouse_name:TEXT:仓库名称|city:TEXT:城市|capacity_units:INTEGER:仓库容量，件|active:INTEGER:启用标志')
table('erp_supply','warehouse_bins','仓库库位','一行一个仓库内的库位','warehouse_id:INTEGER:仓库ID|bin_code!:TEXT:库位编码|zone:TEXT:库区|capacity_units:INTEGER:库位容量，件|active:INTEGER:启用标志')
table('erp_supply','items','物料主档','一行一种库存物料','item_code!:TEXT:物料业务编码；等于销售产品SKU|item_name:TEXT:物料名称|unit:TEXT:计量单位|standard_cost_cents:INTEGER:标准单位成本，分|reorder_point:INTEGER:补货阈值，件|status:TEXT:active或inactive', '物料,存货')
table('erp_supply','supplier_items','供应商物料报价','一行一个供应商对一种物料的报价','supplier_id:INTEGER:供应商ID|item_id:INTEGER:物料ID|supplier_sku:TEXT:供应商侧物料编码|purchase_price_cents:INTEGER:采购单价，分|lead_time_days:INTEGER:供货周期天数|minimum_quantity:INTEGER:最小采购数量')
table('erp_supply','purchase_orders','采购订单','一行一张采购订单','po_no!:TEXT:采购订单编号|supplier_id:INTEGER:供应商ID|ordered_on:TEXT:采购日期|expected_on:TEXT:预计到货日期|status:TEXT:received或open|total_cents:INTEGER:采购金额，分', '采购单')
table('erp_supply','purchase_order_items','采购订单明细','一行一条采购物料行','purchase_order_id:INTEGER:采购订单ID|item_id:INTEGER:物料ID|quantity:INTEGER:采购数量|unit_cost_cents:INTEGER:采购单位成本，分|line_total_cents:INTEGER:采购行总额，分')
table('erp_supply','goods_receipts','采购收货单','一行一张采购收货单','receipt_no!:TEXT:收货编号|purchase_order_id:INTEGER:采购订单ID|warehouse_id:INTEGER:收货仓库ID|received_on:TEXT:收货日期|status:TEXT:accepted或pending')
table('erp_supply','goods_receipt_items','收货明细','一行一条收货物料明细','receipt_id:INTEGER:收货单ID|item_id:INTEGER:物料ID|received_quantity:INTEGER:收货数量|accepted_quantity:INTEGER:验收合格数量|rejected_quantity:INTEGER:不合格数量')
table('erp_supply','inventory_balances','库存余额','一行一种物料在一个仓库的当前快照；与流水独立生成','warehouse_id:INTEGER:仓库ID|item_id:INTEGER:物料ID|on_hand_quantity:INTEGER:在库数量|reserved_quantity:INTEGER:预留数量|snapshot_on:TEXT:快照日期|unit_cost_cents:INTEGER:单位库存成本，分', '现存量,可用库存')
table('erp_supply','inventory_movements','库存流水','一行一笔物料出入库；用于期间变动，不直接等于余额快照','warehouse_id:INTEGER:仓库ID|item_id:INTEGER:物料ID|movement_type:TEXT:in或out|quantity:INTEGER:有符号变动数量，入库正出库负|movement_on:TEXT:业务日期|source_no:TEXT:来源凭证号|unit_cost_cents:INTEGER:单位成本，分')
table('erp_supply','stock_transfers','调拨单','一行一张跨仓调拨单','transfer_no!:TEXT:调拨编号|from_warehouse_id:INTEGER:调出仓库ID|to_warehouse_id:INTEGER:调入仓库ID，不等于调出仓库|transfer_on:TEXT:调拨日期|status:TEXT:completed或pending')
table('erp_supply','stock_transfer_items','调拨明细','一行一张调拨单中的一种物料','transfer_id:INTEGER:调拨单ID|item_id:INTEGER:物料ID|quantity:INTEGER:调拨数量|unit_cost_cents:INTEGER:单位成本，分|notes?:TEXT:备注')
table('erp_supply','stocktakes','盘点单','一行一张仓库盘点单','stocktake_no!:TEXT:盘点编号|warehouse_id:INTEGER:仓库ID|counted_on:TEXT:盘点日期|status:TEXT:completed或pending|counter_name:TEXT:盘点人员')
table('erp_supply','stocktake_items','盘点明细','一行一种物料的盘点记录','stocktake_id:INTEGER:盘点单ID|item_id:INTEGER:物料ID|book_quantity:INTEGER:账面数量|counted_quantity:INTEGER:实盘数量|variance_quantity:INTEGER:实盘减账面差异数量')
table('erp_supply','shipments','销售发货单','一行一张发货单；一个销售订单可拆分发货','shipment_no!:TEXT:发货单编号|sales_order_no:TEXT:销售订单业务编号，关联CRM订单号|warehouse_id:INTEGER:发货仓库ID|carrier_id:INTEGER:承运商ID|shipped_on:TEXT:发货日期|status:TEXT:delivered或in_transit')
table('erp_supply','shipment_items','发货明细','一行一条发货物料明细','shipment_id:INTEGER:发货单ID|item_id:INTEGER:物料ID|quantity:INTEGER:发货数量|lot_no:TEXT:批次号|notes?:TEXT:备注')
table('erp_supply','carriers','承运商','一行一个承运商','carrier_code!:TEXT:承运商编码|carrier_name:TEXT:承运商名称|service_type:TEXT:运输类型|phone?:TEXT:模拟电话|active:INTEGER:启用标志')
table('erp_supply','quality_inspections','采购质检记录','一行一种收货物料的质检记录','inspection_no!:TEXT:质检单号|receipt_id:INTEGER:收货单ID|item_id:INTEGER:物料ID|inspected_quantity:INTEGER:检测数量|defect_quantity:INTEGER:缺陷数量|inspected_on:TEXT:检测日期|result:TEXT:pass或fail')

# 20 tables: finance.
table('finance','customers','财务客户账户','一行一个客户财务账户；区别于CRM客户档案','customer_code!:TEXT:客户业务编码，关联CRM客户编码；本表ID不可直接关联CRM ID|account_name:TEXT:财务账户名称|tax_no!:TEXT:模拟纳税识别号|credit_limit_cents:INTEGER:财务授信额度，分|payment_terms_days:INTEGER:收款账期天数|status:TEXT:active或inactive', '客户账户,应收客户')
table('finance','vendors','财务供应商账户','一行一个供应商财务账户','supplier_code!:TEXT:供应商业务编码，关联ERP供应商编码|account_name:TEXT:供应商账户名称|tax_no!:TEXT:模拟税号|payment_terms_days:INTEGER:付款账期天数|status:TEXT:active或inactive')
table('finance','bank_accounts','企业银行账户','一行一个模拟银行账户','account_code!:TEXT:内部账户编码|bank_name:TEXT:银行名称|masked_account:TEXT:模拟脱敏账号|currency:TEXT:币种CNY|active:INTEGER:启用标志')
table('finance','invoices','销项发票','一行一张销售发票；可多张对应同一订单','invoice_no!:TEXT:发票编号|customer_id:INTEGER:财务客户账户ID，不是CRM客户ID|sales_order_no:TEXT:CRM销售订单号|issued_on:TEXT:开票日期|net_cents:INTEGER:未税金额，分|tax_cents:INTEGER:税额，分|gross_cents:INTEGER:含税金额，分|status:TEXT:issued或void', '开票,销项')
table('finance','invoice_lines','销项发票明细','一行一张发票的一条商品明细','invoice_id:INTEGER:发票ID|sku:TEXT:销售产品业务编码|quantity:INTEGER:开票数量|net_cents:INTEGER:该行未税金额，分|tax_cents:INTEGER:该行税额，分')
table('finance','receipts','客户收款','一行一笔实际收款；不等同于销售额','receipt_no!:TEXT:收款流水号|customer_id:INTEGER:财务客户ID|bank_account_id:INTEGER:收款银行账户ID|received_on:TEXT:到账日期|amount_cents:INTEGER:收款金额，分|status:TEXT:posted或reversed', '回款,到账')
table('finance','receipt_allocations','收款核销明细','一行一笔收款分配到一张发票的金额','receipt_id:INTEGER:收款ID|invoice_id:INTEGER:发票ID|allocated_cents:INTEGER:核销金额，分|allocated_on:TEXT:核销日期|notes?:TEXT:备注')
table('finance','receivables','应收余额','一行一张发票的余额快照','invoice_id!:INTEGER:发票ID，本表内唯一|customer_id:INTEGER:财务客户ID|due_on:TEXT:到期日期|original_cents:INTEGER:发票原始含税金额，分|outstanding_cents:INTEGER:未收余额，分|snapshot_on:TEXT:快照日期', '应收账款,欠款')
table('finance','vendor_invoices','进项发票','一行一张供应商发票','invoice_no!:TEXT:进项发票编号|vendor_id:INTEGER:财务供应商ID|purchase_order_no:TEXT:ERP采购订单号|issued_on:TEXT:开票日期|gross_cents:INTEGER:含税金额，分|status:TEXT:issued或void')
table('finance','payments','供应商付款','一行一笔实际付款','payment_no!:TEXT:付款流水号|vendor_id:INTEGER:财务供应商ID|bank_account_id:INTEGER:付款银行账户ID|paid_on:TEXT:付款日期|amount_cents:INTEGER:付款金额，分|status:TEXT:posted或reversed')
table('finance','payment_allocations','付款核销明细','一行一笔付款分配到一张进项发票的金额','payment_id:INTEGER:付款ID|vendor_invoice_id:INTEGER:进项发票ID|allocated_cents:INTEGER:核销金额，分|allocated_on:TEXT:核销日期|notes?:TEXT:备注')
table('finance','payables','应付余额','一行一张进项发票的余额快照','vendor_invoice_id!:INTEGER:进项发票ID，本表内唯一|vendor_id:INTEGER:财务供应商ID|due_on:TEXT:到期日期|outstanding_cents:INTEGER:未付余额，分|snapshot_on:TEXT:快照日期')
table('finance','cost_centers','成本中心','一行一个成本中心','center_code!:TEXT:成本中心编码|center_name:TEXT:成本中心名称|department:TEXT:所属部门|manager_name:TEXT:负责人|active:INTEGER:启用标志')
table('finance','expense_claims','费用报销单','一行一张报销单','claim_no!:TEXT:报销编号|employee_code:TEXT:报销员工编码|cost_center_id:INTEGER:成本中心ID|claimed_on:TEXT:报销日期|total_cents:INTEGER:报销明细合计，分|status:TEXT:approved或pending')
table('finance','expense_lines','报销明细','一行一个费用项目','claim_id:INTEGER:报销单ID|category:TEXT:费用类别|occurred_on:TEXT:费用发生日期|amount_cents:INTEGER:费用金额，分|description:TEXT:费用事由')
table('finance','gl_accounts','会计科目','一行一个会计科目','account_code!:TEXT:会计科目编码|account_name:TEXT:科目名称|account_type:TEXT:asset或liability或income或expense|normal_balance:TEXT:debit或credit|active:INTEGER:启用标志')
table('finance','journal_entries','会计凭证','一行一张会计凭证','entry_no!:TEXT:凭证编号|posting_on:TEXT:记账日期|period:TEXT:会计期间 YYYY-MM|source_no:TEXT:来源单号，仅描述，不保证可关联|status:TEXT:posted或draft|description:TEXT:凭证摘要')
table('finance','journal_lines','会计分录','一行一条借方或贷方分录；同凭证借贷平衡','entry_id:INTEGER:会计凭证ID|account_id:INTEGER:会计科目ID|cost_center_id:INTEGER:成本中心ID|debit_cents:INTEGER:借方金额，分|credit_cents:INTEGER:贷方金额，分|description:TEXT:分录摘要')
table('finance','budgets','预算','一行一个成本中心在某期间的预算','cost_center_id:INTEGER:成本中心ID|period:TEXT:预算期间 YYYY-MM|category:TEXT:预算类别|amount_cents:INTEGER:预算金额，分|version:TEXT:预算版本')
table('finance','exchange_rates','汇率参考','一行一个日期一个币种对的汇率；本样本交易仅CNY','rate_date:TEXT:汇率日期|from_currency:TEXT:原币CNY|to_currency:TEXT:目标币USD|rate:REAL:一单位原币可兑换的目标币数量|source:TEXT:模拟来源，非真实行情')

def local(database, child, field, parent, declared=False, parent_field='id'):
    rel(database,child,field,database,parent,parent_field,declared)

for args in [
 ('customers','region_id','regions',False),('customers','owner_id','sales_reps',False),('contacts','customer_id','customers',False),('sales_reps','region_id','regions',False),
 ('products','category_id','product_categories',False),('price_lists','product_id','products',False),('leads','owner_id','sales_reps',False),('opportunities','customer_id','customers',False),('opportunities','owner_id','sales_reps',False),
 ('quotes','customer_id','customers',False),('quotes','opportunity_id','opportunities',False),('quote_items','quote_id','quotes',False),('quote_items','product_id','products',False),
 ('orders','customer_id','customers',True),('orders','rep_id','sales_reps',False),('order_items','order_id','orders',True),('order_items','product_id','products',False),
 ('sales_returns','order_item_id','order_items',False),('contracts','customer_id','customers',False),('customer_addresses','customer_id','customers',False),('customer_tags','customer_id','customers',False),
 ('campaign_members','campaign_id','campaigns',False),('campaign_members','customer_id','customers',False),('support_tickets','customer_id','customers',False),('support_tickets','order_id','orders',False)]: local('crm_sales',*args)
for args in [
 ('supplier_contacts','supplier_id','suppliers',False),('warehouse_bins','warehouse_id','warehouses',False),('supplier_items','supplier_id','suppliers',False),('supplier_items','item_id','items',False),
 ('purchase_orders','supplier_id','suppliers',True),('purchase_order_items','purchase_order_id','purchase_orders',True),('purchase_order_items','item_id','items',False),
 ('goods_receipts','purchase_order_id','purchase_orders',False),('goods_receipts','warehouse_id','warehouses',False),('goods_receipt_items','receipt_id','goods_receipts',False),('goods_receipt_items','item_id','items',False),
 ('inventory_balances','warehouse_id','warehouses',False),('inventory_balances','item_id','items',False),('inventory_movements','warehouse_id','warehouses',False),('inventory_movements','item_id','items',False),
 ('stock_transfers','from_warehouse_id','warehouses',False),('stock_transfers','to_warehouse_id','warehouses',False),('stock_transfer_items','transfer_id','stock_transfers',False),('stock_transfer_items','item_id','items',False),
 ('stocktakes','warehouse_id','warehouses',False),('stocktake_items','stocktake_id','stocktakes',False),('stocktake_items','item_id','items',False),('shipments','warehouse_id','warehouses',False),('shipments','carrier_id','carriers',False),
 ('shipment_items','shipment_id','shipments',False),('shipment_items','item_id','items',False),('quality_inspections','receipt_id','goods_receipts',False),('quality_inspections','item_id','items',False)]: local('erp_supply',*args)
for args in [
 ('invoices','customer_id','customers',True),('invoice_lines','invoice_id','invoices',True),('receipts','customer_id','customers',False),('receipts','bank_account_id','bank_accounts',False),
 ('receipt_allocations','receipt_id','receipts',False),('receipt_allocations','invoice_id','invoices',False),('receivables','customer_id','customers',False),('vendor_invoices','vendor_id','vendors',False),
 ('payments','vendor_id','vendors',False),('payments','bank_account_id','bank_accounts',False),('payment_allocations','payment_id','payments',False),('payment_allocations','vendor_invoice_id','vendor_invoices',False),
 ('payables','vendor_id','vendors',False),('expense_claims','cost_center_id','cost_centers',False),('expense_lines','claim_id','expense_claims',False),('journal_lines','entry_id','journal_entries',False),
 ('journal_lines','account_id','gl_accounts',False),('journal_lines','cost_center_id','cost_centers',False),('budgets','cost_center_id','cost_centers',False)]: local('finance',*args)
# These are one-to-one at child side because the reference field is UNIQUE.
local('finance','receivables','invoice_id','invoices')
local('finance','payables','vendor_invoice_id','vendor_invoices')
for r in RELS:
    col=next(c for t in TABLES if t['database']==r['child_database'] and t['name']==r['child_table'] for c in t['columns'] if c['name']==r['child_field'])
    if col['unique']: r.update(cardinality='one-to-one',child_unique=True)
rel('finance','customers','customer_code','crm_sales','customers','customer_code',description='跨库客户业务编码映射；两库客户ID刻意不同')
RELS[-1].update(cardinality='one-to-one',child_unique=True)
rel('finance','vendors','supplier_code','erp_supply','suppliers','supplier_code',description='跨库供应商业务编码映射')
RELS[-1].update(cardinality='one-to-one',child_unique=True)
rel('erp_supply','items','item_code','crm_sales','products','sku',description='跨库物料与销售产品编码映射')
RELS[-1].update(cardinality='one-to-one',child_unique=True)
rel('finance','invoices','sales_order_no','crm_sales','orders','order_no',description='订单可分多张发票；不能直接汇总重复订单金额')
rel('erp_supply','shipments','sales_order_no','crm_sales','orders','order_no',description='订单可拆分发货')
rel('finance','vendor_invoices','purchase_order_no','erp_supply','purchase_orders','po_no')
rel('finance','invoice_lines','sku','crm_sales','products','sku')

TINDEX={(t['database'],t['name']):t for t in TABLES}
DATA={}
def date(i): return f'2026-{8+(i-1)%3:02d}-{1+(i-1)%20:02d}'
def pk(t,i): return i+1000 if t['database']=='finance' and t['name']=='customers' else i
def parent_index(t,r,i):
    parent=TINDEX[r['parent_database'],r['parent_table']]
    if r['child_unique']: return i
    if t['name']=='order_items' and r['child_field']=='order_id': return (i+1)//2  # 2 lines for first 30 orders; other 30 have no lines
    if t['name']=='invoice_lines' and r['child_field']=='invoice_id': return (i+1)//2
    if t['name']=='journal_lines' and r['child_field']=='entry_id': return (i+1)//2
    if t['name']=='stock_transfers' and r['child_field']=='to_warehouse_id': return i%parent['row_count']+1
    return (i-1)%min(15,parent['row_count'])+1

def base_value(t,c,i):
    n=c['name']; typ=c['type']; name=t['name']
    if n=='id': return pk(t,i)
    if c['nullable'] and i%7==0: return None
    if n in ('created_at','updated_at'): return date(i)+'T09:00:00+08:00'
    if n=='customer_code': return f'C{i:03d}'
    if n=='supplier_code': return f'S{i:03d}'
    if n in ('sku','item_code'): return f'SKU{i:03d}'
    if n=='tax_no': return f'TAX-{t["database"]}-{i:05d}'
    if n=='status':
        if name=='orders': return 'cancelled' if i%5==0 else 'paid'
        if name in ('invoices','vendor_invoices'): return 'void' if i%5==0 else 'issued'
        if name in ('receipts','payments','journal_entries'): return 'reversed' if name!='journal_entries' and i%5==0 else 'posted'
        return {'quotes':'accepted','leads':'qualified','contracts':'active','support_tickets':'closed','purchase_orders':'received','goods_receipts':'accepted','shipments':'delivered','expense_claims':'approved','stock_transfers':'completed','stocktakes':'completed'}.get(name,'active')
    if n in ('active','is_primary'): return 1
    if n in ('is_deleted','discount_cents'): return 0
    if n=='converted': return i%2
    if n=='region_name': return ['华南','华东','华北','西南'][min(i,4)-1] if i<=4 else f'区域{i:02d}'
    if n=='industry': return ['制造','零售','服务'][i%3]
    if n=='tier': return 'ABC'[i%3]
    if n=='currency' or n=='from_currency': return 'CNY'
    if n=='to_currency': return 'USD'
    if n=='rate': return 0.14
    if n=='source': return 'synthetic'
    if n=='unit': return '件'
    if n in ('channel','source_channel'): return ['直销','线上','经销'][i%3]
    if n=='period': return date(i)[:7]
    if n=='movement_type': return 'out' if i%2==0 else 'in'
    if n=='quantity': return (-i if i%2==0 else i) if name=='inventory_movements' else 1+i%4
    if n=='reserved_quantity': return i%10
    if n=='on_hand_quantity': return 50+i
    if n=='received_quantity' or n=='inspected_quantity': return 10+i
    if n=='accepted_quantity': return 9+i
    if n in ('rejected_quantity','defect_quantity'): return 1
    if n=='book_quantity': return 50+i
    if n=='counted_quantity': return 49+i
    if n=='variance_quantity': return -1
    if n=='debit_cents': return ((i+1)//2)*1000 if i%2 else 0
    if n=='credit_cents': return (i//2)*1000 if i%2==0 else 0
    if n=='result': return 'pass'
    if n=='account_type': return ['asset','liability','income','expense'][i%4]
    if n=='normal_balance': return 'debit' if i%2 else 'credit'
    if n=='address_type': return 'shipping'
    if n=='stage': return 'negotiation'
    if n=='priority': return 'normal'
    if n=='response': return 'registered'
    if n=='version': return 'v1'
    if n.endswith('_on') or n.endswith('_date') or n in ('valid_from','valid_to','start_on','end_on'):
        if n in ('snapshot_on',): return '2026-10-20'
        if n in ('expires_on','valid_to'): return '2027-12-31'
        if n=='due_on': return f'2026-{9+i%2:02d}-15'
        return date(i)
    if 'email' in n: return f'{name}{i}@example.invalid'
    if 'phone' in n: return f'SYNTH-{i:05d}'
    if n=='masked_account': return f'SYNTH-****-{i:04d}'
    if typ=='INTEGER': return 1000+i*100 if n.endswith('_cents') else i
    if typ=='REAL': return float(i)
    if n=='order_no': return f'SO{i:04d}'
    if n=='po_no': return f'PO{i:04d}'
    if n.endswith('_no') or n.endswith('_code'): return f'{name.upper()}-{i:04d}'
    if n=='notes': return '合成测试备注'
    if n=='description': return f'{t["title"]}合成记录{i}'
    return f'{t["title"]}-{n}-{i:02d}'

def generate():
    for t in TABLES:
        DATA[t['database'],t['name']]=[{c['name']:base_value(t,c,i) for c in t['columns']} for i in range(1,t['row_count']+1)]
    # Values of business-code references must be filled after all parent tables exist.
    for r in RELS:
        t=TINDEX[r['child_database'],r['child_table']]; p=TINDEX[r['parent_database'],r['parent_table']]
        for i,row in enumerate(DATA[t['database'],t['name']],1):
            if row[r['child_field']] is None: continue
            row[r['child_field']]=DATA[p['database'],p['name']][parent_index(t,r,i)-1][r['parent_field']]
    def rows(d,n): return DATA[d,n]
    # Sales documents: coherent line amounts and consistent product prices.
    for row in rows('crm_sales','order_items'):
        row['line_total_cents']=row['quantity']*row['unit_price_cents']
    for o in rows('crm_sales','orders'):
        o['total_cents']=sum(x['line_total_cents'] for x in rows('crm_sales','order_items') if x['order_id']==o['id'])
    for row in rows('crm_sales','quote_items'): row['line_total_cents']=row['quantity']*row['unit_price_cents']
    for o in rows('crm_sales','quotes'): o['total_cents']=sum(x['line_total_cents'] for x in rows('crm_sales','quote_items') if x['quote_id']==o['id'])
    for row in rows('erp_supply','purchase_order_items'): row['line_total_cents']=row['quantity']*row['unit_cost_cents']
    for o in rows('erp_supply','purchase_orders'): o['total_cents']=sum(x['line_total_cents'] for x in rows('erp_supply','purchase_order_items') if x['purchase_order_id']==o['id'])
    # Match customer on ticket to its selected order.
    for x in rows('crm_sales','support_tickets'):
        if x['order_id'] is not None: x['customer_id']=rows('crm_sales','orders')[x['order_id']-1]['customer_id']
    # Invoices can split orders: their customer must match the order through business code.
    for x in rows('finance','invoice_lines'): x['tax_cents']=x['net_cents']*13//100
    for x in rows('finance','invoices'):
        o=next(o for o in rows('crm_sales','orders') if o['order_no']==x['sales_order_no'])
        x['customer_id']=o['customer_id']+1000
        lines=[l for l in rows('finance','invoice_lines') if l['invoice_id']==x['id']]
        x['net_cents']=sum(l['net_cents'] for l in lines); x['tax_cents']=sum(l['tax_cents'] for l in lines); x['gross_cents']=x['net_cents']+x['tax_cents']
    for x in rows('finance','receipt_allocations'):
        inv=rows('finance','invoices')[x['invoice_id']-1]; rec=rows('finance','receipts')[x['receipt_id']-1]
        x['allocated_cents']=min(500,inv['gross_cents']//4) if inv['status']=='issued' and rec['status']=='posted' else 0
        rec['customer_id']=inv['customer_id']
    for rec in rows('finance','receipts'):
        rec['amount_cents']=sum(x['allocated_cents'] for x in rows('finance','receipt_allocations') if x['receipt_id']==rec['id'])
    for x in rows('finance','receivables'):
        inv=rows('finance','invoices')[x['invoice_id']-1]
        x['customer_id']=inv['customer_id']; x['original_cents']=inv['gross_cents']
        x['outstanding_cents']=inv['gross_cents']-sum(a['allocated_cents'] for a in rows('finance','receipt_allocations') if a['invoice_id']==inv['id']) if inv['status']=='issued' else 0
    for x in rows('finance','vendor_invoices'):
        po=next(o for o in rows('erp_supply','purchase_orders') if o['po_no']==x['purchase_order_no'])
        x['vendor_id']=po['supplier_id']
    for x in rows('finance','payment_allocations'):
        inv=rows('finance','vendor_invoices')[x['vendor_invoice_id']-1]; payment=rows('finance','payments')[x['payment_id']-1]
        x['allocated_cents']=min(300,inv['gross_cents']//4) if inv['status']=='issued' and payment['status']=='posted' else 0
        payment['vendor_id']=inv['vendor_id']
    for payment in rows('finance','payments'):
        payment['amount_cents']=sum(a['allocated_cents'] for a in rows('finance','payment_allocations') if a['payment_id']==payment['id'])
    for x in rows('finance','payables'):
        inv=rows('finance','vendor_invoices')[x['vendor_invoice_id']-1]; x['vendor_id']=inv['vendor_id']
        x['outstanding_cents']=inv['gross_cents']-sum(a['allocated_cents'] for a in rows('finance','payment_allocations') if a['vendor_invoice_id']==inv['id']) if inv['status']=='issued' else 0
    for claim in rows('finance','expense_claims'):
        claim['total_cents']=sum(x['amount_cents'] for x in rows('finance','expense_lines') if x['claim_id']==claim['id'])
    for x in rows('crm_sales','sales_returns'):
        item=rows('crm_sales','order_items')[x['order_item_id']-1]; x['quantity']=1; x['refund_cents']=item['unit_price_cents']

def create_databases():
    for database in DBS:
        name=database['name']; path=ROOT/(name+'.sqlite'); path.unlink(missing_ok=True)
        con=sqlite3.connect(path); con.execute('PRAGMA foreign_keys=ON')
        for t in [t for t in TABLES if t['database']==name]:
            parts=[]
            for c in t['columns']:
                definition=f'"{c["name"]}" {c["type"]}'
                if c['primary_key']: definition+=' PRIMARY KEY'
                elif c['unique']: definition+=' UNIQUE'
                if not c['nullable']: definition+=' NOT NULL'
                parts.append(definition)
            for r in RELS:
                if r['database_enforced'] and r['child_database']==name and r['child_table']==t['name']:
                    parts.append(f'FOREIGN KEY ("{r["child_field"]}") REFERENCES "{r["parent_table"]}" ("{r["parent_field"]}")')
            con.execute(f'CREATE TABLE "{t["name"]}" ('+', '.join(parts)+')')
        for t in [t for t in TABLES if t['database']==name]:
            cols=[c['name'] for c in t['columns']]
            con.executemany(f'INSERT INTO "{t["name"]}" VALUES ('+','.join('?' for c in cols)+')',[[r[c] for c in cols] for r in DATA[name,t['name']]])
        con.commit()
        assert con.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        assert not con.execute('PRAGMA foreign_key_check').fetchall()
        (ROOT/(name+'.sql')).write_text('-- Import into an empty database. FK enforcement is restored after loading.\nPRAGMA foreign_keys=OFF;\n'+'\n'.join(con.iterdump())+'\nPRAGMA foreign_keys=ON;\nPRAGMA foreign_key_check;\n',encoding='utf-8')
        con.close()

def write_json(name,obj): (ROOT/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

def metadata():
    write_json('database_catalog.json',DBS)
    write_json('table_catalog.json',[{k:t[k] for k in ('database','name','title','description','row_grain','aliases')} for t in TABLES])
    for t in TABLES:
        for c in t['columns']:
            c['sample_values']=list(dict.fromkeys(r[c['name']] for r in DATA[t['database'],t['name']]))[:3]
            c['references']=[r for r in RELS if r['child_database']==t['database'] and r['child_table']==t['name'] and r['child_field']==c['name']]
    write_json('full_schema.json',dict(schema_version='1.0',databases=DBS,tables=TABLES,relationships=RELS,
        conventions=dict(money='整数人民币分；展示元时除以100.0',dates='日期为YYYY-MM-DD；固定参考日2026-10-21',defaults='所有字段均无SQL DEFAULT，插入时显式赋值',
        joins='使用已标注关联；禁止按同名字段或同名id猜测',grain='表级粒度必须先确定；先汇总子表再与其他一对多子表关联')))
    write_json('relationships.json',RELS)
    lines=['# 企业数据库测试集：设计与数据字典','',
           '这是合成测试数据，不包含真实客户、联系方式或市场行情。引擎为 SQLite 3；Python 标准库即可运行，无需服务器。',
           '','## 元数据记录范围','',
           '| 层级 | 明确信息 |','|---|---|','| 数据库 | 名称、中文名称、业务说明、范围边界、引擎、编码、币种、时区、日期范围 |',
           '| 表 | 所属数据库、表名、中文名称、用途、行粒度、业务别名、样本行数 |',
           '| 字段 | 字段名、SQLite类型、业务说明、主键、唯一、可空、默认值、示例、关联目标 |',
           '| 关联 | 两端库/表/字段、基数、唯一性、显式外键或人工维护关系、是否由数据库约束 |',
           '', '金额全部为整数人民币分，展示元时除以100.0。日期为 YYYY-MM-DD；时间含 +08:00。SQL 默认值均为无。',
           'NULL 表示未提供；空值按相关字段说明处理。全数据仅 CNY；汇率表只用于路由干扰测试，不代表真实行情。',
           '', '## 业务口径与刻意设置的难点','',
           '- 销售额：未取消订单的订单明细成交额；不扣退货。净销售额需另外按退货日期或原订单日期明确口径。',
           '- 客户数：按客户主键去重；JOIN订单或订单明细后不能直接COUNT(*)当客户数。',
           '- 订单总额是订单级指标；与明细、发票或发货单关联后，直接SUM订单总额会重复。',
           '- CRM与财务都有customers，前者是客户档案，后者是财务账户。CRM客户ID为1–30，财务为1001–1030，必须按customer_code映射。',
           '- 60张表只有6张表声明外键，每库2条；其他关联由业务关系目录提供。仅查询数据库外键会遗漏大量可用关系。',
           '- 表名相似：orders与purchase_orders，products与items，customers与finance.customers；字段status的枚举也因表不同而不同。',
           '- 一部分客户没有订单，一部分订单没有商品行，部分工单没有关联订单；覆盖LEFT JOIN和缺失记录场景。',
           '- 库存余额是独立快照，流水只用于期间变动；未提供期初余额，不能假设流水合计等于库存余额。',
           '- 各模块是小型独立业务样本；订单、发票、出库数量不保证完整闭环对账。局部单据金额、核销余额和会计借贷保持一致。',
           '- 显式关系的父键均唯一；一对一关系单独标注。未声明关联的同名字段不能自动视作关联键。','',
           '## 文件与运行','',
           '- `crm_sales.sqlite`、`erp_supply.sqlite`、`finance.sqlite`：3个数据库文件。',
           '- 同名`.sql`：含DDL及INSERT的SQLite导入脚本；不可直接当MySQL/PostgreSQL脚本。',
           '- `database_catalog.json`：选库目录；`table_catalog.json`：选表目录，不含完整字段。',
           '- `full_schema.json`：完整字段字典；`relationships.json`：显式/业务/跨库关联。',
           '- `benchmark.json`：15个问题、参考SQL、表集合、结果和说明；只供评估，不要放入路由模型输入。',
           '- `build.py`：重建数据和文档；`validate.py`：验证结构、关联、金额一致性和参考结果。',
           '- 执行 `python build.py` 重建；执行 `python validate.py` 检查（仅使用Python标准库）。',
           '- 跨库查询通过 SQLite ATTACH，并使用数据库名限定表名；benchmark 使用固定日期，避免“上月”随时间漂移。',
           '', '## 数据库与表清单','']
    for d in DBS:
        lines += [f'### {d["name"]} — {d["title"]}', '',d['description'],'', '边界：'+d['excludes'],'', '| 表 | 中文名称 | 一行代表什么 | 字段数 | 行数 |','|---|---|---|---:|---:|']
        for t in TABLES:
            if t['database']==d['name']: lines.append(f'| {t["name"]} | {t["title"]} | {t["row_grain"]} | {len(t["columns"])} | {t["row_count"]} |')
        lines+=['']
    lines+=['## 完整字段字典','']
    for t in TABLES:
        lines += [f'### {t["database"]}.{t["name"]} — {t["title"]}', '',t['row_grain'],'', '| 字段 | 类型 | 说明 | 约束 | 关联 | 示例 |','|---|---|---|---|---|---|']
        for c in t['columns']:
            constraints=','.join(x for x,yes in [('PK',c['primary_key']),('UNIQUE',c['unique']),('NOT NULL',not c['nullable'])] if yes) or '可空'
            refs='；'.join(f'{r["parent_database"]}.{r["parent_table"]}.{r["parent_field"]}（'+('外键' if r['database_enforced'] else '业务关联')+'）' for r in c['references']) or '—'
            sample=json.dumps(c['sample_values'],ensure_ascii=False).replace('|','\\|')
            lines.append(f'| {c["name"]} | {c["type"]} | {c["description"]} | {constraints} | {refs} | {sample} |')
        lines+=['']
    lines+=['## 关联目录','','| 子表字段 | 父表字段 | 子→父基数 | 来源 |','|---|---|---|---|']
    for r in RELS: lines.append(f'| {r["child_database"]}.{r["child_table"]}.{r["child_field"]} | {r["parent_database"]}.{r["parent_table"]}.{r["parent_field"]} | {r["cardinality"]} | {r["source"]} |')
    (ROOT/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')

def benchmark():
    cases=[]
    def add(question, sql, tables, note): cases.append(dict(id=f'Q{len(cases)+1:02d}',question=question,sql=sql,required_tables=tables.split(),note=note))
    add('2026年9月各销售区域的销售额是多少（不扣退货）？',"SELECT r.region_name,SUM(i.line_total_cents) AS sales_cents FROM crm_sales.orders o JOIN crm_sales.order_items i ON i.order_id=o.id JOIN crm_sales.customers c ON c.id=o.customer_id JOIN crm_sales.regions r ON r.id=c.region_id WHERE o.status='paid' AND o.order_date>='2026-09-01' AND o.order_date<'2026-10-01' GROUP BY r.id,r.region_name ORDER BY r.id",'crm_sales.orders crm_sales.order_items crm_sales.customers crm_sales.regions','先选销售库，补齐客户到区域的业务关联；金额单位分')
    add('有未取消订单的客户一共有多少？',"SELECT COUNT(*) AS customer_count FROM crm_sales.customers c WHERE EXISTS(SELECT 1 FROM crm_sales.orders o WHERE o.customer_id=c.id AND o.status='paid')",'crm_sales.customers crm_sales.orders','一对多客户去重；EXISTS避免重复')
    add('列出没有任何订单的客户编码。',"SELECT c.customer_code FROM crm_sales.customers c WHERE NOT EXISTS(SELECT 1 FROM crm_sales.orders o WHERE o.customer_id=c.id) ORDER BY c.customer_code",'crm_sales.customers crm_sales.orders','保留无子记录客户')
    add('2026年9月各商品成交数量和销售额是多少？',"SELECT p.sku,SUM(i.quantity) AS quantity,SUM(i.line_total_cents) AS sales_cents FROM crm_sales.order_items i JOIN crm_sales.orders o ON o.id=i.order_id JOIN crm_sales.products p ON p.id=i.product_id WHERE o.status='paid' AND o.order_date>='2026-09-01' AND o.order_date<'2026-10-01' GROUP BY p.sku ORDER BY p.sku",'crm_sales.order_items crm_sales.orders crm_sales.products','区分商品主档与ERP物料')
    add('各供应商有多少采购订单、采购总额多少？',"SELECT s.supplier_code,COUNT(p.id) AS order_count,COALESCE(SUM(p.total_cents),0) AS total_cents FROM erp_supply.suppliers s LEFT JOIN erp_supply.purchase_orders p ON p.supplier_id=s.id GROUP BY s.id ORDER BY s.id",'erp_supply.suppliers erp_supply.purchase_orders','采购口径；不能选销售订单')
    add('各仓库当前可用库存总件数是多少？',"SELECT w.warehouse_code,SUM(b.on_hand_quantity-b.reserved_quantity) AS available_quantity FROM erp_supply.inventory_balances b JOIN erp_supply.warehouses w ON w.id=b.warehouse_id GROUP BY w.id ORDER BY w.id",'erp_supply.inventory_balances erp_supply.warehouses','用余额快照，不用流水累计')
    add('2026年9月各物料净出入库变动多少件？',"SELECT i.item_code,SUM(m.quantity) AS net_quantity FROM erp_supply.inventory_movements m JOIN erp_supply.items i ON i.id=m.item_id WHERE m.movement_on>='2026-09-01' AND m.movement_on<'2026-10-01' GROUP BY i.item_code ORDER BY i.item_code",'erp_supply.inventory_movements erp_supply.items','数量已有符号，不能再次取反')
    add('截至2026-10-20，各客户逾期未收款多少？',"SELECT c.customer_code,SUM(r.outstanding_cents) AS overdue_cents FROM finance.receivables r JOIN finance.customers c ON c.id=r.customer_id WHERE r.snapshot_on='2026-10-20' AND r.due_on<'2026-10-20' AND r.outstanding_cents>0 GROUP BY c.customer_code ORDER BY c.customer_code",'finance.receivables finance.customers','财务客户ID，不是CRM客户ID')
    add('2026年9月实际收款总额是多少？',"SELECT COALESCE(SUM(amount_cents),0) AS received_cents FROM finance.receipts WHERE status='posted' AND received_on>='2026-09-01' AND received_on<'2026-10-01'",'finance.receipts','收款不是销售额或开票额')
    add('列出有未取消订单的CRM客户名称及其未收款总额，没欠款显示0。',"WITH ar AS (SELECT customer_id,SUM(outstanding_cents) AS amount FROM finance.receivables WHERE snapshot_on='2026-10-20' GROUP BY customer_id) SELECT c.customer_code,c.customer_name,COALESCE(ar.amount,0) AS outstanding_cents FROM crm_sales.customers c LEFT JOIN finance.customers f ON f.customer_code=c.customer_code LEFT JOIN ar ON ar.customer_id=f.id WHERE EXISTS(SELECT 1 FROM crm_sales.orders o WHERE o.customer_id=c.id AND o.status='paid') ORDER BY c.customer_code",'crm_sales.customers crm_sales.orders finance.customers finance.receivables','跨库按customer_code映射，先汇总余额避免与订单交叉放大')
    add('各销售产品对应的库存可用量是多少，没库存显示0？',"WITH stock AS(SELECT item_id,SUM(on_hand_quantity-reserved_quantity) AS available FROM erp_supply.inventory_balances GROUP BY item_id) SELECT p.sku,p.product_name,COALESCE(s.available,0) AS available_quantity FROM crm_sales.products p LEFT JOIN erp_supply.items i ON i.item_code=p.sku LEFT JOIN stock s ON s.item_id=i.id ORDER BY p.sku",'crm_sales.products erp_supply.items erp_supply.inventory_balances','跨库SKU映射')
    add('列出调拨单号、调出仓库及调入仓库名称。',"SELECT t.transfer_no,a.warehouse_name AS from_warehouse,b.warehouse_name AS to_warehouse FROM erp_supply.stock_transfers t JOIN erp_supply.warehouses a ON a.id=t.from_warehouse_id JOIN erp_supply.warehouses b ON b.id=t.to_warehouse_id ORDER BY t.id",'erp_supply.stock_transfers erp_supply.warehouses','同一张父表两种角色，需使用别名')
    add('各会计凭证借方总额与贷方总额是否平衡？',"SELECT e.entry_no,COALESCE(SUM(l.debit_cents),0) AS debit_cents,COALESCE(SUM(l.credit_cents),0) AS credit_cents FROM finance.journal_entries e LEFT JOIN finance.journal_lines l ON l.entry_id=e.id GROUP BY e.id ORDER BY e.id",'finance.journal_entries finance.journal_lines','一对多分录聚合')
    add('列出每个客户的未取消订单总额及有效发票含税额，避免重复。',"WITH so AS(SELECT customer_id,SUM(total_cents) AS total FROM crm_sales.orders WHERE status='paid' GROUP BY customer_id), inv AS(SELECT customer_id,SUM(gross_cents) AS total FROM finance.invoices WHERE status='issued' GROUP BY customer_id) SELECT c.customer_code,COALESCE(so.total,0) AS order_cents,COALESCE(inv.total,0) AS invoiced_cents FROM crm_sales.customers c LEFT JOIN so ON so.customer_id=c.id LEFT JOIN finance.customers f ON f.customer_code=c.customer_code LEFT JOIN inv ON inv.customer_id=f.id ORDER BY c.customer_code",'crm_sales.customers crm_sales.orders finance.customers finance.invoices','两个一对多子表分别聚合，订单与发票不是相同口径')
    add('哪些售后工单没有关联订单？',"SELECT ticket_no,subject FROM crm_sales.support_tickets WHERE order_id IS NULL ORDER BY id",'crm_sales.support_tickets','可空关联字段')
    con=sqlite3.connect(':memory:')
    for d in DBS: con.execute(f'ATTACH DATABASE ? AS {d["name"]}',(str(ROOT/(d['name']+'.sqlite')),))
    for c in cases:
        cur=con.execute(c['sql']); c['expected_columns']=[x[0] for x in cur.description]; c['expected_rows']=[list(x) for x in cur.fetchall()]
        assert c['expected_rows'], c['id']
    con.close(); write_json('benchmark.json',cases)

if __name__=='__main__':
    generate(); create_databases(); metadata(); benchmark()
    print(json.dumps(dict(databases=len(DBS),tables=len(TABLES),columns=sum(len(t['columns']) for t in TABLES),rows=sum(t['row_count'] for t in TABLES),declared_foreign_keys=sum(r['database_enforced'] for r in RELS),relationships=len(RELS)),ensure_ascii=False))
