#!/usr/bin/env python3
"""Validate actual SQLite schema/data, business invariants and benchmark answers."""
import argparse
import json
import sqlite3
from pathlib import Path

ROOT=Path(__file__).resolve().parent
def load(name): return json.loads((ROOT/name).read_text(encoding='utf-8'))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--no-report',action='store_true',help='Validate without writing validation_report.json')
    args=parser.parse_args()
    schema=load('full_schema.json'); cases=load('benchmark.json')
    named=load('full_schema_by_name.json')
    assert named['relationships']==schema['relationships']==load('relationships.json')
    assert named['conventions']==schema['conventions']
    assert set(named['databases'])=={d['name'] for d in schema['databases']}
    for db in schema['databases']:
        actual=named['databases'][db['name']]
        assert {k:v for k,v in actual.items() if k!='tables'}==db
        tables=[t for t in schema['tables'] if t['database']==db['name']]
        assert set(actual['tables'])=={t['name'] for t in tables}
        for table in tables:
            expected=dict(table)
            expected['columns']={c['name']:c for c in table['columns']}
            assert actual['tables'][table['name']]==expected
    assert len(schema['databases'])==3 and len(schema['tables'])==60
    con=sqlite3.connect(':memory:'); con.row_factory=sqlite3.Row
    stats=[]
    for db in schema['databases']:
        name=db['name']; path=ROOT/(name+'.sqlite')
        con.execute(f'ATTACH DATABASE ? AS {name}',(path.resolve().as_uri()+'?mode=ro',))
        local=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True); local.execute('PRAGMA foreign_keys=ON')
        tables=[t for t in schema['tables'] if t['database']==name]
        actual_tables={r[0] for r in local.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert len(tables)==20 and actual_tables=={t['name'] for t in tables}
        assert local.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        assert not local.execute('PRAGMA foreign_key_check').fetchall()
        fk_count=0
        # SQL import is checked independently of the prebuilt files.
        imported=sqlite3.connect(':memory:'); imported.executescript((ROOT/(name+'.sql')).read_text(encoding='utf-8'))
        assert imported.execute('PRAGMA foreign_keys').fetchone()[0]==1
        assert not imported.execute('PRAGMA foreign_key_check').fetchall()
        for t in tables:
            cols=local.execute(f'PRAGMA table_info("{t["name"]}")').fetchall()
            assert 5<=len(cols)<=20 and len(cols)==len(t['columns'])
            for actual, expected in zip(cols,t['columns']):
                assert actual[1]==expected['name'] and actual[2]==expected['type']
                assert bool(actual[3])== (not expected['nullable'])
                assert bool(actual[5])==expected['primary_key']
                assert actual[4] is None
            actual=local.execute(f'SELECT * FROM "{t["name"]}" ORDER BY id').fetchall()
            assert len(actual)==t['row_count'] and actual==imported.execute(f'SELECT * FROM "{t["name"]}" ORDER BY id').fetchall()
            for c in t['columns']:
                assert c['description'] and c['type'] and c['sample_values']
                if c['unique']:
                    assert local.execute(f'SELECT COUNT(*)-COUNT(DISTINCT "{c["name"]}") FROM "{t["name"]}"').fetchone()[0]==0
            fks=local.execute(f'PRAGMA foreign_key_list("{t["name"]}")').fetchall(); fk_count+=len(fks)
            documented={(r['parent_table'],r['child_field'],r['parent_field']) for r in schema['relationships'] if r['child_database']==name and r['child_table']==t['name'] and r['database_enforced']}
            assert {(r[2],r[3],r[4]) for r in fks}==documented
        assert fk_count==2
        stats.append(dict(database=name,tables=len(tables),columns=sum(len(t['columns']) for t in tables),rows=sum(t['row_count'] for t in tables),declared_foreign_keys=fk_count))
        local.close(); imported.close()
    for r in schema['relationships']:
        child=f'{r["child_database"]}.{r["child_table"]}'; parent=f'{r["parent_database"]}.{r["parent_table"]}'
        assert con.execute(f'SELECT COUNT(*) FROM {child} c LEFT JOIN {parent} p ON c.{r["child_field"]}=p.{r["parent_field"]} WHERE c.{r["child_field"]} IS NOT NULL AND p.{r["parent_field"]} IS NULL').fetchone()[0]==0,r
        if r['child_unique']:
            assert con.execute(f'SELECT COUNT(*)-COUNT(DISTINCT {r["child_field"]}) FROM {child}').fetchone()[0]==0
    # Local business invariants: amounts, totals, snapshots, signed quantities.
    for d,head,detail,key,total,line in [
        ('crm_sales','orders','order_items','order_id','total_cents','line_total_cents'),
        ('crm_sales','quotes','quote_items','quote_id','total_cents','line_total_cents'),
        ('erp_supply','purchase_orders','purchase_order_items','purchase_order_id','total_cents','line_total_cents'),
        ('finance','expense_claims','expense_lines','claim_id','total_cents','amount_cents')]:
        assert con.execute(f'SELECT COUNT(*) FROM {d}.{head} h WHERE h.{total} != COALESCE((SELECT SUM(l.{line}) FROM {d}.{detail} l WHERE l.{key}=h.id),0)').fetchone()[0]==0
    assert con.execute('SELECT COUNT(*) FROM finance.invoices WHERE gross_cents != net_cents+tax_cents').fetchone()[0]==0
    assert con.execute('SELECT COUNT(*) FROM erp_supply.inventory_balances WHERE on_hand_quantity<reserved_quantity').fetchone()[0]==0
    assert con.execute("SELECT COUNT(*) FROM erp_supply.inventory_movements WHERE (movement_type='in' AND quantity<=0) OR (movement_type='out' AND quantity>=0)").fetchone()[0]==0
    for head, child, fk in [('receipts','receipt_allocations','receipt_id'),('payments','payment_allocations','payment_id')]:
        assert con.execute(f'SELECT COUNT(*) FROM finance.{head} h WHERE amount_cents != COALESCE((SELECT SUM(allocated_cents) FROM finance.{child} a WHERE a.{fk}=h.id),0)').fetchone()[0]==0
    for balance, invoice, alloc, ref, fk in [('receivables','invoices','receipt_allocations','invoice_id','invoice_id'),('payables','vendor_invoices','payment_allocations','vendor_invoice_id','vendor_invoice_id')]:
        assert con.execute(f"SELECT COUNT(*) FROM finance.{balance} b JOIN finance.{invoice} i ON i.id=b.{ref} WHERE b.outstanding_cents != CASE WHEN i.status='void' THEN 0 ELSE i.gross_cents-COALESCE((SELECT SUM(a.allocated_cents) FROM finance.{alloc} a WHERE a.{fk}=i.id),0) END").fetchone()[0]==0
    assert not con.execute('SELECT entry_id FROM finance.journal_lines GROUP BY entry_id HAVING SUM(debit_cents)!=SUM(credit_cents)').fetchall()
    assert con.execute('SELECT COUNT(*) FROM finance.invoices i JOIN finance.customers f ON f.id=i.customer_id JOIN crm_sales.orders o ON o.order_no=i.sales_order_no JOIN crm_sales.customers c ON c.id=o.customer_id WHERE f.customer_code!=c.customer_code').fetchone()[0]==0
    for case in cases:
        result=con.execute(case['sql'])
        assert [c[0] for c in result.description]==case['expected_columns']
        assert [list(r) for r in result.fetchall()]==case['expected_rows'],case['id']
    # Independently derive the regional sales answer in Python.
    orders={r['id']:dict(r) for r in con.execute('SELECT * FROM crm_sales.orders')}
    customers={r['id']:dict(r) for r in con.execute('SELECT * FROM crm_sales.customers')}
    regions={r['id']:dict(r) for r in con.execute('SELECT * FROM crm_sales.regions')}
    amounts={}
    for row in con.execute('SELECT * FROM crm_sales.order_items'):
        o=orders[row['order_id']]
        if o['status']=='paid' and '2026-09-01'<=o['order_date']<'2026-10-01':
            rid=customers[o['customer_id']]['region_id']; amounts[rid]=amounts.get(rid,0)+row['line_total_cents']
    assert cases[0]['expected_rows']==[[regions[r]['region_name'],amounts[r]] for r in sorted(amounts)]
    assert cases[1]['expected_rows']==[[len({o['customer_id'] for o in orders.values() if o['status']=='paid'})]]
    # Regression traps prove the fixture actually exposes wrong joins and double counting.
    correct=con.execute("SELECT SUM(total_cents) FROM crm_sales.orders WHERE status='paid'").fetchone()[0]
    wrong=con.execute("SELECT SUM(o.total_cents) FROM crm_sales.orders o JOIN crm_sales.order_items i ON i.order_id=o.id WHERE o.status='paid'").fetchone()[0]
    assert correct>0 and wrong==correct*2
    assert con.execute('SELECT COUNT(*) FROM crm_sales.customers c JOIN finance.customers f ON f.id=c.id').fetchone()[0]==0
    assert con.execute('SELECT COUNT(*) FROM crm_sales.customers c JOIN finance.customers f ON f.customer_code=c.customer_code').fetchone()[0]==30
    assert con.execute('SELECT COUNT(*) FROM crm_sales.support_tickets WHERE order_id IS NULL').fetchone()[0]>0
    report=dict(status='passed',databases=stats,relationship_checks=len(schema['relationships']),benchmark_queries=len(cases),regression_traps=['订单金额JOIN明细后翻倍','跨库客户ID误关联返回0行','客户业务编码正确关联30行','可空订单关系存在'])
    if not args.no_report:
        (ROOT/'validation_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False))

if __name__=='__main__': main()
