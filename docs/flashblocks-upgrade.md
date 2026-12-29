# Flashblocks upgrade validation

Issue [#69](https://github.com/giwa-io/node/issues/69) reports that an interrupted
Flashblocks feed on op-reth v2.8.2 can leave `pending` nonces behind canonical
state. The upstream v2.10.0 release is reported to include the fallback fix.
This contribution provides a regression probe and a repeatable acceptance plan;
it does not establish that a candidate release is GIWA-compatible.

## Read-only probe

Python 3's standard library is sufficient. Use an account with known activity;
an unused account with nonce zero cannot expose the nonce regression.

```bash
export GIWA_PROBE_RPC=http://127.0.0.1:8545
export GIWA_PROBE_REFERENCE_RPC=https://sepolia-rpc.giwa.io
python3 tests/flashblocks-probe.py --address <active-account-address>
```

Use environment variables for credential-bearing URLs. The probe emits JSON
without endpoint URLs or raw transport errors. Every request has an eight-second
timeout and a one-MiB response limit. It performs no signing or writes.

Exit codes: 0 passes the sampled checks, 1 fails, 2 is inconclusive (reorg or
reference disagreement). A pass is one observation, not proof of a release fix.
The canonical nonce is read at the sealed block captured before the pending read;
the block hash is checked again afterward to avoid a false stale-state verdict
during a reorg. A reference comparison uses that same height.

## Acceptance matrix before changing the pinned version

Run the current and proposed releases against GIWA Sepolia in separate disposable
node environments. Record exact image digests, source commits, configuration,
client versions and probe JSON with timestamps for each combination:

| Mode | Normal feed | Feed interrupted | Feed restored | Restart |
|---|---|---|---|---|
| Full, Flashblocks on | Required | Required | Required | Required |
| Archive, Flashblocks on | Required | Required | Required | Required |
| Full, Flashblocks off | Required | Not applicable | Not applicable | Required |
| Archive, Flashblocks off | Required | Not applicable | Not applicable | Required |

Interrupt only the test node's outbound Flashblocks feed. Keep canonical sync
running while known accounts transact on the network; do not disrupt shared
infrastructure. Require pending nonces and pending height to remain at least the
captured canonical values after the chain catches up. Repeat through recovery.

Check the v2.9+ RPC changes against existing applications: block and receipt
decoding, fee estimation, `eth_call`, filters/subscriptions, transaction pool
queries and any production `debug` methods. Compare representative responses
at identical sealed hashes. The probe covers only its listed RPC methods.

Keep a snapshot and rollback plan. Candidate sync, data migration and rollback
must also be validated before proposing a version bump. Do not close #69 on
the basis of mock tests or a single healthy public-RPC sample.

## Offline regression suite

```bash
python3 -B tests/flashblocks-probe-test.py
```

The fixtures reproduce pending 1683 versus canonical 1684 from #69, and cover
healthy pending state, reorgs, syncing, stale pending height, reference divergence,
malformed replies and sanitized transport failures. No node or live RPC is needed.
