# 单次完整查询记录：Q12 / 路由组 / 第1次

这是一条既有实测记录，没有重新调用模型。所有时间均来自该次日志，不使用其他样本的中位数。

运行ID：`20261023T091533Z-46da8695`。模型：`gpt-6.1-sol`，reasoning：`medium`。总耗时：60.354891秒；结果与参考一致，已核对实际SQL工具输出。

问题：列出每张调拨单的调出和调入仓库名称。按顺序只返回调拨单号、调出仓库名称、调入仓库名称。

## 时间线

北京时间（UTC+8）。宿主总耗时起止只有单调计时；会话日志外残差0.927秒涵盖首条会话日志前启动与末条完成日志后退出，无法分别定位。

| 记录边界 | 北京时间 |
|---|---|
| 首条会话日志 | 2026-10-23T17:15:36.906+08:00 |
| 用户问题完成记录（含结构准备后） | 2026-10-23T17:15:49.634+08:00 |
| 首次模型响应完成 | 2026-10-23T17:16:03.354+08:00 |
| 工具结果完成记录 | 2026-10-23T17:16:03.380+08:00 |
| 第二次模型响应完成 | 2026-10-23T17:16:36.320+08:00 |
| 任务完成记录 | 2026-10-23T17:16:36.334+08:00 |

| 阶段 | 耗时 |
|---|---:|
| 会话日志外残差 | 0.926891秒 |
| 会话初始化（扣结构准备） | 9.053000秒 |
| 结构准备（含选表） | 3.675000秒 |
| 首次模型区间 | 13.720000秒 |
| 响应完成至工具结果记录 | 0.026000秒 |
| 工具结果后第二次模型区间 | 32.940000秒 |
| 任务收尾 | 0.014000秒 |

以上互斥边界区间合计60.354891秒。SQLite执行器2毫秒是独立内部观测，不再加到合计中；模型区间包含请求准备、网络、等待与生成，不是纯计算耗时。

## 本次选表记录

请求模型kettei-core，60个二元决策，严格P(yes)>0.8；单次HTTP请求200，无重试。客户端路由总耗时3670毫秒，单次HTTP尝试记录3668毫秒；服务端render=29.015344毫秒、score=379.392456毫秒。3670-render-score约3261.592毫秒是这些服务端字段未覆盖的客户端总等待，不能全部定性为网络传输。整个结构准备为3675毫秒。

初选表：

- `erp_supply.stock_transfers`
- `erp_supply.warehouses`

一层扩展后提供的9张表：

- `erp_supply.goods_receipts`
- `erp_supply.inventory_balances`
- `erp_supply.inventory_movements`
- `erp_supply.shipments`
- `erp_supply.stock_transfer_items`
- `erp_supply.stock_transfers`
- `erp_supply.stocktakes`
- `erp_supply.warehouse_bins`
- `erp_supply.warehouses`

## 实际执行的SQL

```sql
SELECT t.transfer_no AS "调拨单号", fw.warehouse_name AS "调出仓库名称", tw.warehouse_name AS "调入仓库名称"
FROM erp_supply.stock_transfers AS t
LEFT JOIN erp_supply.warehouses AS fw ON t.from_warehouse_id = fw.id
LEFT JOIN erp_supply.warehouses AS tw ON t.to_warehouse_id = tw.id
ORDER BY t.transfer_no;
```

## 查询结果（完整30行）

| 调拨单号 | 调出仓库名称 | 调入仓库名称 |
|---|---|---|
| STOCK_TRANSFERS-0001 | 仓库-warehouse_name-01 | 仓库-warehouse_name-02 |
| STOCK_TRANSFERS-0002 | 仓库-warehouse_name-02 | 仓库-warehouse_name-03 |
| STOCK_TRANSFERS-0003 | 仓库-warehouse_name-03 | 仓库-warehouse_name-04 |
| STOCK_TRANSFERS-0004 | 仓库-warehouse_name-04 | 仓库-warehouse_name-05 |
| STOCK_TRANSFERS-0005 | 仓库-warehouse_name-05 | 仓库-warehouse_name-06 |
| STOCK_TRANSFERS-0006 | 仓库-warehouse_name-06 | 仓库-warehouse_name-07 |
| STOCK_TRANSFERS-0007 | 仓库-warehouse_name-07 | 仓库-warehouse_name-08 |
| STOCK_TRANSFERS-0008 | 仓库-warehouse_name-08 | 仓库-warehouse_name-09 |
| STOCK_TRANSFERS-0009 | 仓库-warehouse_name-09 | 仓库-warehouse_name-10 |
| STOCK_TRANSFERS-0010 | 仓库-warehouse_name-10 | 仓库-warehouse_name-11 |
| STOCK_TRANSFERS-0011 | 仓库-warehouse_name-11 | 仓库-warehouse_name-12 |
| STOCK_TRANSFERS-0012 | 仓库-warehouse_name-12 | 仓库-warehouse_name-13 |
| STOCK_TRANSFERS-0013 | 仓库-warehouse_name-13 | 仓库-warehouse_name-14 |
| STOCK_TRANSFERS-0014 | 仓库-warehouse_name-14 | 仓库-warehouse_name-15 |
| STOCK_TRANSFERS-0015 | 仓库-warehouse_name-15 | 仓库-warehouse_name-16 |
| STOCK_TRANSFERS-0016 | 仓库-warehouse_name-01 | 仓库-warehouse_name-17 |
| STOCK_TRANSFERS-0017 | 仓库-warehouse_name-02 | 仓库-warehouse_name-18 |
| STOCK_TRANSFERS-0018 | 仓库-warehouse_name-03 | 仓库-warehouse_name-19 |
| STOCK_TRANSFERS-0019 | 仓库-warehouse_name-04 | 仓库-warehouse_name-20 |
| STOCK_TRANSFERS-0020 | 仓库-warehouse_name-05 | 仓库-warehouse_name-21 |
| STOCK_TRANSFERS-0021 | 仓库-warehouse_name-06 | 仓库-warehouse_name-22 |
| STOCK_TRANSFERS-0022 | 仓库-warehouse_name-07 | 仓库-warehouse_name-23 |
| STOCK_TRANSFERS-0023 | 仓库-warehouse_name-08 | 仓库-warehouse_name-24 |
| STOCK_TRANSFERS-0024 | 仓库-warehouse_name-09 | 仓库-warehouse_name-25 |
| STOCK_TRANSFERS-0025 | 仓库-warehouse_name-10 | 仓库-warehouse_name-26 |
| STOCK_TRANSFERS-0026 | 仓库-warehouse_name-11 | 仓库-warehouse_name-27 |
| STOCK_TRANSFERS-0027 | 仓库-warehouse_name-12 | 仓库-warehouse_name-28 |
| STOCK_TRANSFERS-0028 | 仓库-warehouse_name-13 | 仓库-warehouse_name-29 |
| STOCK_TRANSFERS-0029 | 仓库-warehouse_name-14 | 仓库-warehouse_name-30 |
| STOCK_TRANSFERS-0030 | 仓库-warehouse_name-15 | 仓库-warehouse_name-01 |

未截断；SQL执行器耗时2毫秒。模型最终解释：共查询到30张调拨单，已按调拨单号升序列出调拨单号、调出仓库名称、调入仓库名称。

## 两次主模型用量

第1次：

```json
{
  "input_tokens": 13729,
  "cached_input_tokens": 0,
  "cache_write_input_tokens": 0,
  "output_tokens": 146,
  "reasoning_output_tokens": 0,
  "total_tokens": 13875
}
```

第2次：

```json
{
  "input_tokens": 14717,
  "cached_input_tokens": 13696,
  "cache_write_input_tokens": 0,
  "output_tokens": 947,
  "reasoning_output_tokens": 0,
  "total_tokens": 15664
}
```

## 原始选表上下文与响应（完整）

包含60张表的概率、HTTP尝试、服务端timing、usage与charge。

```json
{
  "event": "database_context",
  "turn_id": "01a1680b-5a44-7be1-8921-50cbb4c5582a",
  "metadata_version": "8128530a88e2ca6cc6b04fc6079e9fe3129e2c296f4c150b6745b77b06f8dc0c",
  "status": "routed",
  "fallback_reason": null,
  "threshold": 0.8,
  "temperature": 1.0,
  "selected_tables": [
    "erp_supply.stock_transfers",
    "erp_supply.warehouses"
  ],
  "expanded_tables": [
    "erp_supply.goods_receipts",
    "erp_supply.inventory_balances",
    "erp_supply.inventory_movements",
    "erp_supply.shipments",
    "erp_supply.stock_transfer_items",
    "erp_supply.stock_transfers",
    "erp_supply.stocktakes",
    "erp_supply.warehouse_bins",
    "erp_supply.warehouses"
  ],
  "per_table_p_yes": {
    "crm_sales.campaign_members": 0.029892004233778597,
    "crm_sales.campaigns": 0.027581960000651797,
    "crm_sales.contacts": 0.026596537495990582,
    "crm_sales.contracts": 0.03423348687471049,
    "crm_sales.customer_addresses": 0.027674292411141038,
    "crm_sales.customer_tags": 0.031430212322524444,
    "crm_sales.customers": 0.03652006185981141,
    "crm_sales.leads": 0.033139228744608035,
    "crm_sales.opportunities": 0.03181088214568172,
    "crm_sales.order_items": 0.0272023250128243,
    "crm_sales.orders": 0.030245733045534125,
    "crm_sales.price_lists": 0.03145356058262314,
    "crm_sales.product_categories": 0.03206416080951425,
    "crm_sales.products": 0.04127143657607779,
    "crm_sales.quote_items": 0.025335585785493827,
    "crm_sales.quotes": 0.03221426608860033,
    "crm_sales.regions": 0.03643887946864952,
    "crm_sales.sales_reps": 0.03275812193580859,
    "crm_sales.sales_returns": 0.030265876541398277,
    "crm_sales.support_tickets": 0.03082936185299454,
    "erp_supply.carriers": 0.043173529531040304,
    "erp_supply.goods_receipt_items": 0.02804695690382791,
    "erp_supply.goods_receipts": 0.02865734118844154,
    "erp_supply.inventory_balances": 0.05035187505615474,
    "erp_supply.inventory_movements": 0.06848393663038953,
    "erp_supply.items": 0.1470757600146882,
    "erp_supply.purchase_order_items": 0.03151690068136534,
    "erp_supply.purchase_orders": 0.03842487572157982,
    "erp_supply.quality_inspections": 0.03260147333140845,
    "erp_supply.shipment_items": 0.029881494440829957,
    "erp_supply.shipments": 0.03846132696588634,
    "erp_supply.stock_transfer_items": 0.7550155533741618,
    "erp_supply.stock_transfers": 0.973339634311168,
    "erp_supply.stocktake_items": 0.033012775336289275,
    "erp_supply.stocktakes": 0.04248149801688661,
    "erp_supply.supplier_contacts": 0.03455190330435669,
    "erp_supply.supplier_items": 0.03578034490726411,
    "erp_supply.suppliers": 0.044080818676420504,
    "erp_supply.warehouse_bins": 0.056957879539471054,
    "erp_supply.warehouses": 0.9531033889083989,
    "finance.bank_accounts": 0.03413021314047554,
    "finance.budgets": 0.041314704146783676,
    "finance.cost_centers": 0.03862360753958388,
    "finance.customers": 0.035004832307888874,
    "finance.exchange_rates": 0.03622544874617116,
    "finance.expense_claims": 0.03071893732288657,
    "finance.expense_lines": 0.0381082989428863,
    "finance.gl_accounts": 0.040774487347318776,
    "finance.invoice_lines": 0.036295904500838014,
    "finance.invoices": 0.04247374702392042,
    "finance.journal_entries": 0.029330251268905042,
    "finance.journal_lines": 0.0349438025505802,
    "finance.payables": 0.04155849787162948,
    "finance.payment_allocations": 0.03858510029546142,
    "finance.payments": 0.03779242111232866,
    "finance.receipt_allocations": 0.03697606083070324,
    "finance.receipts": 0.03187680326705841,
    "finance.receivables": 0.030637601929663524,
    "finance.vendor_invoices": 0.03314992692728709,
    "finance.vendors": 0.03646232315472336
  },
  "context_bytes": 24522,
  "context_upper_bound_tokens": 24522,
  "context_error": null,
  "elapsed_ms": 3675,
  "sqwish": {
    "request_fingerprint": "20d7a91a27a25c105a8cd3e723d2989b000bd823422f59ef981cfcb989465537",
    "request_bytes": 29201,
    "idempotency_key": "1586fe2ddd81236e6aa31fb9f4d2106b2b3afa80f736b32cd07a3dac70b6b6a1",
    "attempts": [
      {
        "attempt": 1,
        "http_status": 200,
        "elapsed_ms": 3668
      }
    ],
    "elapsed_ms": 3670,
    "response": {
      "id": "dec_8c9f068b9b2d465f97ed5460",
      "model": "kettei-core",
      "decisions": {
        "table_001": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.029892004233778597,
            "no": 0.9701079957662213
          },
          "top": "no",
          "p_top": 0.9701079957662213
        },
        "table_002": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.027581960000651797,
            "no": 0.9724180399993483
          },
          "top": "no",
          "p_top": 0.9724180399993483
        },
        "table_003": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.026596537495990582,
            "no": 0.9734034625040093
          },
          "top": "no",
          "p_top": 0.9734034625040093
        },
        "table_004": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.03423348687471049,
            "no": 0.9657665131252896
          },
          "top": "no",
          "p_top": 0.9657665131252896
        },
        "table_005": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.027674292411141038,
            "no": 0.972325707588859
          },
          "top": "no",
          "p_top": 0.972325707588859
        },
        "table_006": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.031430212322524444,
            "no": 0.9685697876774755
          },
          "top": "no",
          "p_top": 0.9685697876774755
        },
        "table_007": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.03652006185981141,
            "no": 0.9634799381401887
          },
          "top": "no",
          "p_top": 0.9634799381401887
        },
        "table_008": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.033139228744608035,
            "no": 0.9668607712553919
          },
          "top": "no",
          "p_top": 0.9668607712553919
        },
        "table_009": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.03181088214568172,
            "no": 0.9681891178543184
          },
          "top": "no",
          "p_top": 0.9681891178543184
        },
        "table_010": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.0272023250128243,
            "no": 0.9727976749871756
          },
          "top": "no",
          "p_top": 0.9727976749871756
        },
        "table_011": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.030245733045534125,
            "no": 0.9697542669544659
          },
          "top": "no",
          "p_top": 0.9697542669544659
        },
        "table_012": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.03145356058262314,
            "no": 0.9685464394173767
          },
          "top": "no",
          "p_top": 0.9685464394173767
        },
        "table_013": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.03206416080951425,
            "no": 0.9679358391904859
          },
          "top": "no",
          "p_top": 0.9679358391904859
        },
        "table_014": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.04127143657607779,
            "no": 0.9587285634239221
          },
          "top": "no",
          "p_top": 0.9587285634239221
        },
        "table_015": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.025335585785493827,
            "no": 0.9746644142145062
          },
          "top": "no",
          "p_top": 0.9746644142145062
        },
        "table_016": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.03221426608860033,
            "no": 0.9677857339113998
          },
          "top": "no",
          "p_top": 0.9677857339113998
        },
        "table_017": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.03643887946864952,
            "no": 0.9635611205313506
          },
          "top": "no",
          "p_top": 0.9635611205313506
        },
        "table_018": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.03275812193580859,
            "no": 0.9672418780641913
          },
          "top": "no",
          "p_top": 0.9672418780641913
        },
        "table_019": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.030265876541398277,
            "no": 0.9697341234586018
          },
          "top": "no",
          "p_top": 0.9697341234586018
        },
        "table_020": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.03082936185299454,
            "no": 0.9691706381470055
          },
          "top": "no",
          "p_top": 0.9691706381470055
        },
        "table_021": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.043173529531040304,
            "no": 0.9568264704689597
          },
          "top": "no",
          "p_top": 0.9568264704689597
        },
        "table_022": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.02804695690382791,
            "no": 0.971953043096172
          },
          "top": "no",
          "p_top": 0.971953043096172
        },
        "table_023": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.02865734118844154,
            "no": 0.9713426588115585
          },
          "top": "no",
          "p_top": 0.9713426588115585
        },
        "table_024": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.05035187505615474,
            "no": 0.9496481249438453
          },
          "top": "no",
          "p_top": 0.9496481249438453
        },
        "table_025": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.06848393663038953,
            "no": 0.9315160633696105
          },
          "top": "no",
          "p_top": 0.9315160633696105
        },
        "table_026": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.1470757600146882,
            "no": 0.8529242399853119
          },
          "top": "no",
          "p_top": 0.8529242399853119
        },
        "table_027": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.03151690068136534,
            "no": 0.9684830993186347
          },
          "top": "no",
          "p_top": 0.9684830993186347
        },
        "table_028": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.03842487572157982,
            "no": 0.9615751242784202
          },
          "top": "no",
          "p_top": 0.9615751242784202
        },
        "table_029": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.03260147333140845,
            "no": 0.9673985266685916
          },
          "top": "no",
          "p_top": 0.9673985266685916
        },
        "table_030": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.029881494440829957,
            "no": 0.9701185055591701
          },
          "top": "no",
          "p_top": 0.9701185055591701
        },
        "table_031": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.03846132696588634,
            "no": 0.9615386730341138
          },
          "top": "no",
          "p_top": 0.9615386730341138
        },
        "table_032": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.7550155533741618,
            "no": 0.24498444662583826
          },
          "top": "yes",
          "p_top": 0.7550155533741618
        },
        "table_033": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.973339634311168,
            "no": 0.026660365688831934
          },
          "top": "yes",
          "p_top": 0.973339634311168
        },
        "table_034": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.033012775336289275,
            "no": 0.9669872246637108
          },
          "top": "no",
          "p_top": 0.9669872246637108
        },
        "table_035": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.04248149801688661,
            "no": 0.9575185019831134
          },
          "top": "no",
          "p_top": 0.9575185019831134
        },
        "table_036": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.03455190330435669,
            "no": 0.9654480966956434
          },
          "top": "no",
          "p_top": 0.9654480966956434
        },
        "table_037": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.03578034490726411,
            "no": 0.964219655092736
          },
          "top": "no",
          "p_top": 0.964219655092736
        },
        "table_038": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.044080818676420504,
            "no": 0.9559191813235796
          },
          "top": "no",
          "p_top": 0.9559191813235796
        },
        "table_039": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.056957879539471054,
            "no": 0.9430421204605289
          },
          "top": "no",
          "p_top": 0.9430421204605289
        },
        "table_040": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.9531033889083989,
            "no": 0.04689661109160125
          },
          "top": "yes",
          "p_top": 0.9531033889083989
        },
        "table_041": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.03413021314047554,
            "no": 0.9658697868595245
          },
          "top": "no",
          "p_top": 0.9658697868595245
        },
        "table_042": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.041314704146783676,
            "no": 0.9586852958532164
          },
          "top": "no",
          "p_top": 0.9586852958532164
        },
        "table_043": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.03862360753958388,
            "no": 0.9613763924604162
          },
          "top": "no",
          "p_top": 0.9613763924604162
        },
        "table_044": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.035004832307888874,
            "no": 0.9649951676921112
          },
          "top": "no",
          "p_top": 0.9649951676921112
        },
        "table_045": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.03622544874617116,
            "no": 0.9637745512538288
          },
          "top": "no",
          "p_top": 0.9637745512538288
        },
        "table_046": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.03071893732288657,
            "no": 0.9692810626771133
          },
          "top": "no",
          "p_top": 0.9692810626771133
        },
        "table_047": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.0381082989428863,
            "no": 0.9618917010571137
          },
          "top": "no",
          "p_top": 0.9618917010571137
        },
        "table_048": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.040774487347318776,
            "no": 0.9592255126526812
          },
          "top": "no",
          "p_top": 0.9592255126526812
        },
        "table_049": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.036295904500838014,
            "no": 0.963704095499162
          },
          "top": "no",
          "p_top": 0.963704095499162
        },
        "table_050": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.04247374702392042,
            "no": 0.9575262529760796
          },
          "top": "no",
          "p_top": 0.9575262529760796
        },
        "table_051": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.029330251268905042,
            "no": 0.9706697487310949
          },
          "top": "no",
          "p_top": 0.9706697487310949
        },
        "table_052": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.0349438025505802,
            "no": 0.9650561974494197
          },
          "top": "no",
          "p_top": 0.9650561974494197
        },
        "table_053": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.04155849787162948,
            "no": 0.9584415021283705
          },
          "top": "no",
          "p_top": 0.9584415021283705
        },
        "table_054": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.03858510029546142,
            "no": 0.9614148997045385
          },
          "top": "no",
          "p_top": 0.9614148997045385
        },
        "table_055": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.03779242111232866,
            "no": 0.9622075788876713
          },
          "top": "no",
          "p_top": 0.9622075788876713
        },
        "table_056": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.03697606083070324,
            "no": 0.9630239391692967
          },
          "top": "no",
          "p_top": 0.9630239391692967
        },
        "table_057": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.03187680326705841,
            "no": 0.9681231967329416
          },
          "top": "no",
          "p_top": 0.9681231967329416
        },
        "table_058": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.030637601929663524,
            "no": 0.9693623980703365
          },
          "top": "no",
          "p_top": 0.9693623980703365
        },
        "table_059": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.03314992692728709,
            "no": 0.9668500730727129
          },
          "top": "no",
          "p_top": 0.9668500730727129
        },
        "table_060": {
          "kind": "binary",
          "probabilities": {
            "yes": 0.03646232315472336,
            "no": 0.9635376768452766
          },
          "top": "no",
          "p_top": 0.9635376768452766
        }
      },
      "usage": {
        "input_tokens": 5487,
        "decisions": 60,
        "tokenizer": {
          "name": "nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16",
          "revision": "a9904d24bcc1d289a1950fa9d2b978c47cf903b9"
        }
      },
      "timing_ms": {
        "render": 29.015343985520303,
        "score": 379.3924560304731
      },
      "charge": {
        "currency": "USD",
        "amount_usd": "0.000109740",
        "reserved_usd": "0.000109740",
        "operation_id": "dec_8c9f068b9b2d465f97ed5460"
      }
    },
    "error": null
  }
}
```

## 原始SQL工具记录（完整）

```json
{
  "event": "query_tool",
  "turn_id": "01a1680b-5a44-7be1-8921-50cbb4c5582a",
  "success": true,
  "arguments": {
    "sql": "SELECT t.transfer_no AS \"调拨单号\", fw.warehouse_name AS \"调出仓库名称\", tw.warehouse_name AS \"调入仓库名称\"\nFROM erp_supply.stock_transfers AS t\nLEFT JOIN erp_supply.warehouses AS fw ON t.from_warehouse_id = fw.id\nLEFT JOIN erp_supply.warehouses AS tw ON t.to_warehouse_id = tw.id\nORDER BY t.transfer_no"
  },
  "result": {
    "columns": [
      "调拨单号",
      "调出仓库名称",
      "调入仓库名称"
    ],
    "rows": [
      [
        "STOCK_TRANSFERS-0001",
        "仓库-warehouse_name-01",
        "仓库-warehouse_name-02"
      ],
      [
        "STOCK_TRANSFERS-0002",
        "仓库-warehouse_name-02",
        "仓库-warehouse_name-03"
      ],
      [
        "STOCK_TRANSFERS-0003",
        "仓库-warehouse_name-03",
        "仓库-warehouse_name-04"
      ],
      [
        "STOCK_TRANSFERS-0004",
        "仓库-warehouse_name-04",
        "仓库-warehouse_name-05"
      ],
      [
        "STOCK_TRANSFERS-0005",
        "仓库-warehouse_name-05",
        "仓库-warehouse_name-06"
      ],
      [
        "STOCK_TRANSFERS-0006",
        "仓库-warehouse_name-06",
        "仓库-warehouse_name-07"
      ],
      [
        "STOCK_TRANSFERS-0007",
        "仓库-warehouse_name-07",
        "仓库-warehouse_name-08"
      ],
      [
        "STOCK_TRANSFERS-0008",
        "仓库-warehouse_name-08",
        "仓库-warehouse_name-09"
      ],
      [
        "STOCK_TRANSFERS-0009",
        "仓库-warehouse_name-09",
        "仓库-warehouse_name-10"
      ],
      [
        "STOCK_TRANSFERS-0010",
        "仓库-warehouse_name-10",
        "仓库-warehouse_name-11"
      ],
      [
        "STOCK_TRANSFERS-0011",
        "仓库-warehouse_name-11",
        "仓库-warehouse_name-12"
      ],
      [
        "STOCK_TRANSFERS-0012",
        "仓库-warehouse_name-12",
        "仓库-warehouse_name-13"
      ],
      [
        "STOCK_TRANSFERS-0013",
        "仓库-warehouse_name-13",
        "仓库-warehouse_name-14"
      ],
      [
        "STOCK_TRANSFERS-0014",
        "仓库-warehouse_name-14",
        "仓库-warehouse_name-15"
      ],
      [
        "STOCK_TRANSFERS-0015",
        "仓库-warehouse_name-15",
        "仓库-warehouse_name-16"
      ],
      [
        "STOCK_TRANSFERS-0016",
        "仓库-warehouse_name-01",
        "仓库-warehouse_name-17"
      ],
      [
        "STOCK_TRANSFERS-0017",
        "仓库-warehouse_name-02",
        "仓库-warehouse_name-18"
      ],
      [
        "STOCK_TRANSFERS-0018",
        "仓库-warehouse_name-03",
        "仓库-warehouse_name-19"
      ],
      [
        "STOCK_TRANSFERS-0019",
        "仓库-warehouse_name-04",
        "仓库-warehouse_name-20"
      ],
      [
        "STOCK_TRANSFERS-0020",
        "仓库-warehouse_name-05",
        "仓库-warehouse_name-21"
      ],
      [
        "STOCK_TRANSFERS-0021",
        "仓库-warehouse_name-06",
        "仓库-warehouse_name-22"
      ],
      [
        "STOCK_TRANSFERS-0022",
        "仓库-warehouse_name-07",
        "仓库-warehouse_name-23"
      ],
      [
        "STOCK_TRANSFERS-0023",
        "仓库-warehouse_name-08",
        "仓库-warehouse_name-24"
      ],
      [
        "STOCK_TRANSFERS-0024",
        "仓库-warehouse_name-09",
        "仓库-warehouse_name-25"
      ],
      [
        "STOCK_TRANSFERS-0025",
        "仓库-warehouse_name-10",
        "仓库-warehouse_name-26"
      ],
      [
        "STOCK_TRANSFERS-0026",
        "仓库-warehouse_name-11",
        "仓库-warehouse_name-27"
      ],
      [
        "STOCK_TRANSFERS-0027",
        "仓库-warehouse_name-12",
        "仓库-warehouse_name-28"
      ],
      [
        "STOCK_TRANSFERS-0028",
        "仓库-warehouse_name-13",
        "仓库-warehouse_name-29"
      ],
      [
        "STOCK_TRANSFERS-0029",
        "仓库-warehouse_name-14",
        "仓库-warehouse_name-30"
      ],
      [
        "STOCK_TRANSFERS-0030",
        "仓库-warehouse_name-15",
        "仓库-warehouse_name-01"
      ]
    ],
    "row_count": 30,
    "truncated": false,
    "elapsed_ms": 2
  },
  "error": null
}
```

## 最终模型JSON（完整）

```json
{
  "sql": "SELECT t.transfer_no AS \"调拨单号\", fw.warehouse_name AS \"调出仓库名称\", tw.warehouse_name AS \"调入仓库名称\"\nFROM erp_supply.stock_transfers AS t\nLEFT JOIN erp_supply.warehouses AS fw ON t.from_warehouse_id = fw.id\nLEFT JOIN erp_supply.warehouses AS tw ON t.to_warehouse_id = tw.id\nORDER BY t.transfer_no",
  "columns": [
    "调拨单号",
    "调出仓库名称",
    "调入仓库名称"
  ],
  "rows": [
    [
      "STOCK_TRANSFERS-0001",
      "仓库-warehouse_name-01",
      "仓库-warehouse_name-02"
    ],
    [
      "STOCK_TRANSFERS-0002",
      "仓库-warehouse_name-02",
      "仓库-warehouse_name-03"
    ],
    [
      "STOCK_TRANSFERS-0003",
      "仓库-warehouse_name-03",
      "仓库-warehouse_name-04"
    ],
    [
      "STOCK_TRANSFERS-0004",
      "仓库-warehouse_name-04",
      "仓库-warehouse_name-05"
    ],
    [
      "STOCK_TRANSFERS-0005",
      "仓库-warehouse_name-05",
      "仓库-warehouse_name-06"
    ],
    [
      "STOCK_TRANSFERS-0006",
      "仓库-warehouse_name-06",
      "仓库-warehouse_name-07"
    ],
    [
      "STOCK_TRANSFERS-0007",
      "仓库-warehouse_name-07",
      "仓库-warehouse_name-08"
    ],
    [
      "STOCK_TRANSFERS-0008",
      "仓库-warehouse_name-08",
      "仓库-warehouse_name-09"
    ],
    [
      "STOCK_TRANSFERS-0009",
      "仓库-warehouse_name-09",
      "仓库-warehouse_name-10"
    ],
    [
      "STOCK_TRANSFERS-0010",
      "仓库-warehouse_name-10",
      "仓库-warehouse_name-11"
    ],
    [
      "STOCK_TRANSFERS-0011",
      "仓库-warehouse_name-11",
      "仓库-warehouse_name-12"
    ],
    [
      "STOCK_TRANSFERS-0012",
      "仓库-warehouse_name-12",
      "仓库-warehouse_name-13"
    ],
    [
      "STOCK_TRANSFERS-0013",
      "仓库-warehouse_name-13",
      "仓库-warehouse_name-14"
    ],
    [
      "STOCK_TRANSFERS-0014",
      "仓库-warehouse_name-14",
      "仓库-warehouse_name-15"
    ],
    [
      "STOCK_TRANSFERS-0015",
      "仓库-warehouse_name-15",
      "仓库-warehouse_name-16"
    ],
    [
      "STOCK_TRANSFERS-0016",
      "仓库-warehouse_name-01",
      "仓库-warehouse_name-17"
    ],
    [
      "STOCK_TRANSFERS-0017",
      "仓库-warehouse_name-02",
      "仓库-warehouse_name-18"
    ],
    [
      "STOCK_TRANSFERS-0018",
      "仓库-warehouse_name-03",
      "仓库-warehouse_name-19"
    ],
    [
      "STOCK_TRANSFERS-0019",
      "仓库-warehouse_name-04",
      "仓库-warehouse_name-20"
    ],
    [
      "STOCK_TRANSFERS-0020",
      "仓库-warehouse_name-05",
      "仓库-warehouse_name-21"
    ],
    [
      "STOCK_TRANSFERS-0021",
      "仓库-warehouse_name-06",
      "仓库-warehouse_name-22"
    ],
    [
      "STOCK_TRANSFERS-0022",
      "仓库-warehouse_name-07",
      "仓库-warehouse_name-23"
    ],
    [
      "STOCK_TRANSFERS-0023",
      "仓库-warehouse_name-08",
      "仓库-warehouse_name-24"
    ],
    [
      "STOCK_TRANSFERS-0024",
      "仓库-warehouse_name-09",
      "仓库-warehouse_name-25"
    ],
    [
      "STOCK_TRANSFERS-0025",
      "仓库-warehouse_name-10",
      "仓库-warehouse_name-26"
    ],
    [
      "STOCK_TRANSFERS-0026",
      "仓库-warehouse_name-11",
      "仓库-warehouse_name-27"
    ],
    [
      "STOCK_TRANSFERS-0027",
      "仓库-warehouse_name-12",
      "仓库-warehouse_name-28"
    ],
    [
      "STOCK_TRANSFERS-0028",
      "仓库-warehouse_name-13",
      "仓库-warehouse_name-29"
    ],
    [
      "STOCK_TRANSFERS-0029",
      "仓库-warehouse_name-14",
      "仓库-warehouse_name-30"
    ],
    [
      "STOCK_TRANSFERS-0030",
      "仓库-warehouse_name-15",
      "仓库-warehouse_name-01"
    ]
  ],
  "answer": "共查询到30张调拨单，已按调拨单号升序列出调拨单号、调出仓库名称、调入仓库名称。"
}
```
