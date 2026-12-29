import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('probe', Path(__file__).with_name('flashblocks-probe.py'))
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)
ADDRESS = '0x' + '12' * 20
HASH = '0x' + 'ab' * 32


def fake(pending='0x694', canonical='0x694', reorg=False, pending_height='0x101', syncing=False):
    methods = []
    def rpc(method, params):
        methods.append(method)
        if method == 'eth_chainId': return '0x164ce'
        if method == 'web3_clientVersion': return 'op-reth/test'
        if method == 'eth_syncing': return syncing
        if method == 'eth_getTransactionCount': return pending if params[1] == 'pending' else canonical
        if method == 'eth_getBlockByNumber':
            if params[0] == 'pending': return {'number': pending_height, 'hash': None}
            return {'number': '0x100', 'hash': '0x' + 'cd' * 32 if reorg and params[0] == '0x100' else HASH}
        raise AssertionError(method)
    return rpc, methods


class ProbeTests(unittest.TestCase):
    def test_issue_69_stale_nonce_is_a_failure(self):
        rpc, methods = fake(pending='0x693')
        self.assertEqual(p.probe(rpc, ADDRESS)['outcome'], 'fail')
        self.assertTrue(all(m.startswith(('eth_get', 'web3_')) or m in ('eth_chainId', 'eth_syncing') for m in methods))

    def test_equal_or_ahead_pending_is_healthy(self):
        for nonce in ['0x694', '0x695']:
            rpc, _ = fake(pending=nonce)
            self.assertEqual(p.probe(rpc, ADDRESS)['outcome'], 'pass')

    def test_stale_pending_block_is_a_failure(self):
        rpc, _ = fake(pending_height='0xff')
        self.assertEqual(p.probe(rpc, ADDRESS)['outcome'], 'fail')

    def test_reorg_is_inconclusive(self):
        rpc, _ = fake(pending='0x693', reorg=True)
        self.assertEqual(p.probe(rpc, ADDRESS)['outcome'], 'inconclusive')

    def test_syncing_is_a_failure(self):
        rpc, _ = fake(syncing={'currentBlock': '0x1'})
        self.assertEqual(p.probe(rpc, ADDRESS)['outcome'], 'fail')

    def test_reference_compares_same_height(self):
        rpc, _ = fake()
        reference, _ = fake()
        self.assertEqual(p.probe(rpc, ADDRESS, reference=reference)['outcome'], 'pass')
        reference, _ = fake(canonical='0x695')
        self.assertEqual(p.probe(rpc, ADDRESS, reference=reference)['outcome'], 'fail')

    def test_wrong_chain_and_invalid_quantities_fail(self):
        rpc, _ = fake()
        self.assertEqual(p.probe(rpc, ADDRESS, chain_id=1)['outcome'], 'fail')
        for bad in [None, 'not hex', -1]:
            rpc, _ = fake(pending=bad)
            self.assertEqual(p.probe(rpc, ADDRESS)['outcome'], 'fail')

    def test_transport_errors_hide_credentials(self):
        rpc = p.Rpc('https://example.invalid/private-token')
        with patch.object(p.urllib.request, 'urlopen', side_effect=OSError('private-token')):
            result = p.probe(rpc, ADDRESS)
        self.assertEqual(result['outcome'], 'fail')
        self.assertNotIn('private-token', json.dumps(result))

    def test_response_ids_are_checked(self):
        class Response:
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def read(self, limit): return b'{"jsonrpc":"2.0","id":999,"result":"0x164ce"}'
        with patch.object(p.urllib.request, 'urlopen', return_value=Response()):
            self.assertEqual(p.probe(p.Rpc('http://localhost'), ADDRESS)['outcome'], 'fail')


if __name__ == '__main__':
    unittest.main()
