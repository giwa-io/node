#!/usr/bin/env python3
"""Bounded, read-only GIWA RPC compatibility probe for issue #69."""
import argparse
import json
import os
import re
import urllib.request
from urllib.parse import urlsplit

HEX = re.compile(r'^0x[0-9a-fA-F]+$')
HASH = re.compile(r'^0x[0-9a-fA-F]{64}$')


class RpcError(Exception):
    pass


class Rpc:
    def __init__(self, endpoint, timeout=8):
        parsed = urlsplit(endpoint)
        if parsed.scheme not in ('http', 'https') or not parsed.hostname:
            raise RpcError('Expected an HTTP(S) RPC endpoint')
        self.endpoint, self.timeout, self.counter = endpoint, timeout, 0

    def __call__(self, method, params):
        self.counter += 1
        body = json.dumps({'jsonrpc': '2.0', 'id': self.counter, 'method': method, 'params': params}).encode()
        request = urllib.request.Request(self.endpoint, body, {'Content-Type': 'application/json'})
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                data = response.read(1024 * 1024 + 1)
            if len(data) > 1024 * 1024:
                raise ValueError('oversized response')
            value = json.loads(data)
            if not isinstance(value, dict) or value.get('jsonrpc') != '2.0' or value.get('id') != self.counter \
                    or 'error' in value or 'result' not in value:
                raise ValueError('invalid JSON-RPC response')
            return value['result']
        except Exception:
            # Endpoints may contain access credentials; never expose raw errors.
            raise RpcError('RPC request failed or returned an invalid response') from None


def quantity(value):
    if not isinstance(value, str) or not HEX.fullmatch(value):
        raise RpcError('RPC returned an invalid hex quantity')
    return int(value, 16)


def block(value, pending=False):
    if not isinstance(value, dict):
        raise RpcError('RPC returned no block')
    quantity(value.get('number'))
    if not pending and (not isinstance(value.get('hash'), str) or not HASH.fullmatch(value['hash'])):
        raise RpcError('RPC returned an invalid sealed block hash')
    return value


def probe(rpc, address, chain_id=91342, reference=None):
    checks = []
    def add(name, status, detail):
        checks.append({'name': name, 'status': status, 'detail': detail})
    try:
        if quantity(rpc('eth_chainId', [])) != chain_id:
            raise RpcError('RPC serves a different chain')
        add('chain', 'pass', 'Expected chain ID')
        version = rpc('web3_clientVersion', [])
        if not isinstance(version, str) or not version:
            raise RpcError('Invalid client version')
        add('client-version', 'pass', version)
        syncing = rpc('eth_syncing', [])
        if syncing is not False:
            add('sync', 'fail', 'Node is syncing or returned an invalid sync status')
        else:
            add('sync', 'pass', 'Node reports not syncing')
        anchor = block(rpc('eth_getBlockByNumber', ['latest', False]))
        height = anchor['number']
        # Anchor predates the pending read. A new canonical block arriving later
        # cannot make a healthy pending nonce older than this fixed state.
        pending_nonce = quantity(rpc('eth_getTransactionCount', [address, 'pending']))
        sealed_nonce = quantity(rpc('eth_getTransactionCount', [address, height]))
        pending_block = block(rpc('eth_getBlockByNumber', ['pending', False]), pending=True)
        after = block(rpc('eth_getBlockByNumber', [height, False]))
        if after['hash'].lower() != anchor['hash'].lower():
            add('pending-state', 'inconclusive', 'Anchor block changed during the sample; repeat after the reorg')
        else:
            stale = pending_nonce < sealed_nonce or quantity(pending_block['number']) < quantity(height)
            add('pending-state', 'fail' if stale else 'pass',
                {'sealedNonce': sealed_nonce, 'pendingNonce': pending_nonce,
                 'anchorHeight': quantity(height), 'pendingHeight': quantity(pending_block['number'])})
        if reference:
            if quantity(reference('eth_chainId', [])) != chain_id:
                raise RpcError('Reference RPC serves a different chain')
            other = block(reference('eth_getBlockByNumber', [height, False]))
            same = other['hash'].lower() == anchor['hash'].lower()
            add('reference-block', 'pass' if same else 'inconclusive',
                'Reference agrees at the sampled height' if same else 'Endpoints disagree; check lag or reorgs')
            if same:
                nonce = quantity(reference('eth_getTransactionCount', [address, height]))
                add('reference-nonce', 'pass' if nonce == sealed_nonce else 'fail', 'Nonce comparison at the same sealed block')
    except RpcError as error:
        add('rpc-compatibility', 'fail', str(error))
    statuses = {item['status'] for item in checks}
    outcome = 'fail' if 'fail' in statuses else 'inconclusive' if 'inconclusive' in statuses else 'pass'
    return {'outcome': outcome, 'checks': checks}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rpc', default=os.environ.get('GIWA_PROBE_RPC'), help='Candidate RPC; prefer GIWA_PROBE_RPC for credential-bearing URLs')
    parser.add_argument('--reference-rpc', default=os.environ.get('GIWA_PROBE_REFERENCE_RPC'))
    parser.add_argument('--address', required=True, help='An account with known activity; no signing required')
    parser.add_argument('--chain-id', type=int, default=91342)
    args = parser.parse_args()
    if not args.rpc:
        parser.error('Set GIWA_PROBE_RPC or pass --rpc')
    if not re.fullmatch(r'0x[0-9a-fA-F]{40}', args.address):
        parser.error('Expected an Ethereum account address')
    try:
        result = probe(Rpc(args.rpc), args.address, args.chain_id,
                       Rpc(args.reference_rpc) if args.reference_rpc else None)
    except RpcError as error:
        result = {'outcome': 'fail', 'checks': [{'name': 'configuration', 'status': 'fail', 'detail': str(error)}]}
    print(json.dumps(result))
    return {'pass': 0, 'fail': 1, 'inconclusive': 2}[result['outcome']]


if __name__ == '__main__':
    raise SystemExit(main())
