![GIWA](resources/logo.png)


# GIWA Node


**GIWA** is an Ethereum Layer 2 network built on Optimism's [OP Stack](https://stack.optimism.io/).  
This repository provides everything you need to run your own node on the GIWA network.

## 💡 Supported Networks

| Network           | Status |
|-------------------|--------|
| Mainnet           | 🚧     |
| Testnet (Sepolia) | ✅      |


## 🚀 Quick Start

1. Ensure you have an Ethereum L1 full node RPC available
2. Choose your network
    - For **mainnet**: *Coming soon – mainnet is currently under development.*
    - For **Testnet (Sepolia)**: Use `.env.sepolia`
3. Configure your L1 endpoints in the env file. You can also customize other runtime parameters (e.g. network, cache, logging, metrics) directly in the env file.
   ```bash
   OP_NODE_L1_ETH_RPC=<your-preferred-l1-eth-rpc>
   OP_NODE_L1_BEACON=<your-preferred-l1-beacon>
   ```
4. Build and run
   ```bash
   docker compose build --parallel
   NETWORK_ENV=.env.sepolia docker compose up -d
   ```

5. Stop
    ```bash
    docker compose down
    ```

6. Cleanup
    ```bash
    docker compose down -v && rm -rf ./reth_data
    ```


## 🛠️ Configuration

### Required Configuration

| Variable             | Description                        |
|----------------------|------------------------------------|
| `OP_NODE_L1_ETH_RPC` | Your Ethereum L1 node RPC endpoint |
| `OP_NODE_L1_BEACON`  | Your L1 beacon node endpoint       |

### Execution Client
GIWA nodes run [op-reth](https://github.com/ethereum-optimism/optimism/tree/develop/rust/op-reth) as the execution client.

Additional arguments supplied to the execution container are appended to `op-reth node`. For example, to see the available options:
```bash
NETWORK_ENV=.env.sepolia docker compose run --rm execution --help
```

> [!NOTE]
> op-geth is no longer supported. It cannot follow GIWA once the Karst hardfork is active. See the [op-geth sunset notice](https://docs.giwa.io/notices/giwa-chain/op-geth-sunset).

#### RPC API namespaces

The HTTP and WebSocket RPC namespaces are set with `RETH_HTTP_API` and `RETH_WS_API` in your `.env.{network}` file.
If these variables are omitted, the defaults are:

```bash
RETH_HTTP_API=web3,debug,eth,net,txpool
RETH_WS_API=web3,debug,eth,net,txpool
```

For a smaller RPC surface, keep only the standard namespaces:

```bash
RETH_HTTP_API=eth,net,web3
RETH_WS_API=eth,net,web3
```

Reth also supports `all` and `none`. Namespaces such as `debug`, `txpool`, or `miner` expose extra node functionality, so only enable them when you need them.

> [!IMPORTANT]
> `miner` is no longer enabled on HTTP by default. If you rely on it, add it to `RETH_HTTP_API`.

### Sync Configuration

Choose one of the following sync strategies depending on your preference.
> Enable the corresponding **OPTION** block in your `.env.{network}` (only one at a time).

#### 1) Snap Sync — Fast & Practical
- **What it does:** Downloads a recent state snapshot and syncs to the current head without executing every historical block.
- **Use when:** You want to bring up a production/full node quickly (RPC nodes, followers).
- **Trade‑offs:** Fastest to get online; not suitable for deep historical state queries.

#### 2) Archive Sync — Full History
- **What it does:** Executes every block from genesis and **retains all historical state** (archive).
- **Use when:** You run an indexer, do research/debugging, or need historical state at arbitrary blocks.
- **Trade‑offs:** Significantly slower and requires much more disk; most operators don’t need this for day‑to‑day operations.

#### 3) Consensus‑Driven Sync — Trust‑Minimized
- **What it does:** The consensus client **drives** the execution client by inserting unsafe blocks; no L2 peer discovery required for the execution client.
- **Use when:** You prefer replay‑based syncing and tighter control (e.g. L2 verifier).
- **Trade‑offs:** Slower than snap; operationally simpler for controlled environments.

### Flashblocks (Optional)
To enable Flashblocks:

1. In `.env.sepolia`, uncomment the existing Flashblocks URL:
   ```bash
   FLASHBLOCKS_WEBSOCKET_URL=wss://sepolia-flashblocks.giwa.io/ws
   ```
   Leaving this value empty keeps Flashblocks disabled.

2. Run your node:
   ```bash
   NETWORK_ENV=.env.sepolia docker compose up -d
   ```

## 💽 Persisting Data

By default, execution data is mounted to `{PROJECT_ROOT}/reth_data`.  
To customize the mount path, set the `$DATA_DIR` environment variable.  
op-node's p2p identity and peer/discovery databases are kept in the `consensus` Docker volume.


## 🔌 Ports

Host port mappings are defined in `docker-compose.yaml`.  
If you change a client port in your `.env.{network}` file (e.g. `RETH_HTTP_PORT`), update the matching mapping in `docker-compose.yaml` as well.


## ⚙️ Hardware Requirements

### Testnet

| Resource | Minimum       | Recommended |
|----------|---------------|-------------|
| CPU      | 4 cores       | 8+ cores    |
| RAM      | 8 GB          | 16+ GB      |
| Disk     | 500 GB (NVMe) | 1+ TB       |


## 🚀 Snapshot

For the fastest sync experience, you can restore from a snapshot instead of syncing from genesis.  
👉 **[Snapshot Guide](https://docs.giwa.io/node-operators/snapshots)** — Follow the step-by-step instructions to download and restore a snapshot.


## 🙋 Troubleshooting

### Local configuration checks

These checks require Bash, Python 3, and Docker Compose. They capture client
arguments and exercise the JWT generator with synthetic output; no containers,
node clients, or network connections are started.

```bash
bash tests/reth-entrypoint.sh
python3 tests/jwt-generator.py
docker compose config --quiet
```

The JWT generator must exit unsuccessfully when OpenSSL fails, even if OpenSSL
printed partial output. This keeps the dependent clients from starting against
an incomplete secret.

- To check logs:
```bash
docker compose logs -f execution
docker compose logs -f consensus
```


## 🛑 Disclaimer

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND.  
By running this node, you are responsible for your infrastructure, security, and compliance.


## 🌐 Join the GIWA Community

- [📖 Documentation](https://docs.giwa.io)
- [🆇 X](https://x.com/giwachain)
- 💬 Discord: *Coming Soon*
