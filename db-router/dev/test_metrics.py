import unittest
from metrics import model_metrics,sqwish_metrics
class MetricsTests(unittest.TestCase):
    def record(self,id,total,cached='missing',write='missing'):
        details={}
        if cached!='missing':details['cached_tokens']=cached
        if write!='missing':details['cache_write_tokens']=write
        return {'response_id':id,'usage':{'input_tokens':total,'cached_input_tokens':0},'raw_usage':{'input_tokens':total,'output_tokens':10,'input_tokens_details':details}}
    def test_unknown_zero_and_weighted_totals(self):
        records=[self.record('a',10000,8000),self.record('b',1000,0),self.record('c',500)]
        result=model_metrics(records+[records[0]])
        self.assertEqual(result['responses'],3);self.assertEqual(result['duplicate_records_ignored'],1)
        self.assertEqual(result['input_tokens'],11500);self.assertEqual(result['cache_usage_coverage'],2/3)
        self.assertEqual(result['weighted_cached_token_ratio'],8000/11000)
        self.assertFalse(result['per_response'][1]['cache_hit']);self.assertIsNone(result['per_response'][2]['cache_hit'])
    def test_zero_and_invalid_counts(self):
        result=model_metrics([self.record('a',0,0),self.record('b',2,3)])
        self.assertIsNone(result['weighted_cached_token_ratio']);self.assertEqual(result['invalid_cache_counts'],1)
    def test_incomplete_attempts_are_unknown(self):
        result=model_metrics([self.record('a',100,0)],1)
        self.assertEqual(result['observed_attempts'],2);self.assertEqual(result['cache_usage_coverage'],.5)
        self.assertEqual(result['input_tokens'],100);self.assertEqual(result['usage_unknown_attempt_notices'],1)
    def test_writes_are_not_charged_twice(self):
        record=model_metrics([self.record('a',12000,4000,7000)])['per_response'][0]
        self.assertEqual(record['ordinary_input_tokens'],1000)
    def test_exact_decimal_charge_and_operation_deduplication(self):
        event={'event':'database_context','status':'routed','sqwish':{'attempts':[{}],'response':{'id':'a','usage':{'input_tokens':100},'charge':{'operation_id':'op','amount_usd':'0.000000021'}}}}
        result=sqwish_metrics([event,event]);self.assertEqual(result['charge_usd'],'2.1E-8');self.assertEqual(result['responses'],1)
if __name__=='__main__':unittest.main()
