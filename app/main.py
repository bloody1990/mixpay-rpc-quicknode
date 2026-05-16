"""QuickNode-style RPC connector."""

import hashlib
import os
from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(title="MixPay RPC — QuickNode", version="0.1.0")
PROVIDER = "quicknode"
SERVICE_KEY = os.getenv("MIXPAY_SERVICE_KEY", "dev-rpc-internal")


def require_key(x_mixpay_service_key: Optional[str] = Header(None)):
    if x_mixpay_service_key != SERVICE_KEY:
        raise HTTPException(401, "invalid service key")


class JsonRpcRequest(BaseModel):
    jsonrpc: str = "2.0"
    id: int | str = 1
    method: str
    params: list[Any] = Field(default_factory=list)


class ScanCriteria(BaseModel):
    chain_id: int = 1
    network: str = "ethereum"
    from_address: Optional[str] = None
    to_address: Optional[str] = None
    amount: Optional[str] = None
    asset: Optional[str] = None
    tx_hash: Optional[str] = None
    not_before: Optional[datetime] = None
    not_after: Optional[datetime] = None


def _mock_tx_hash(seed: str) -> str:
    return "0x" + hashlib.sha256(f"{PROVIDER}:{seed}".encode()).hexdigest()[:64]


@app.get("/health")
def health():
    return {"status": "healthy", "service": "mixpay-rpc-quicknode", "provider": PROVIDER}


@app.post("/internal/v1/jsonrpc")
def jsonrpc_internal(body: JsonRpcRequest, _: None = Depends(require_key)):
    if body.method == "eth_chainId":
        return {"jsonrpc": "2.0", "id": body.id, "result": hex(1)}
    if body.method == "eth_blockNumber":
        return {"jsonrpc": "2.0", "id": body.id, "result": hex(19_000_002)}
    if body.method == "eth_getTransactionByHash" and body.params:
        h = body.params[0].lower()
        return {
            "jsonrpc": "2.0",
            "id": body.id,
            "result": {"hash": h, "from": "0x" + "e5" * 20, "to": "0x" + "f6" * 20, "value": hex(5 * 10**17), "blockNumber": hex(18_999_997)},
        }
    if body.method == "eth_getTransactionReceipt" and body.params:
        h = body.params[0]
        return {
            "jsonrpc": "2.0",
            "id": body.id,
            "result": {"transactionHash": h, "status": "0x1", "blockNumber": hex(18_999_997)},
        }
    return {"jsonrpc": "2.0", "id": body.id, "result": None}


@app.post("/internal/v1/scan/candidates")
def scan_candidates(body: ScanCriteria, _: None = Depends(require_key)):
    seed = "|".join([body.to_address or "", body.amount or "", body.asset or ""])
    if body.tx_hash:
        return {
            "provider": PROVIDER,
            "candidates": [
                {
                    "txHash": body.tx_hash,
                    "from": body.from_address or "0xqn1",
                    "to": body.to_address or "0xqn2",
                    "valueWei": str(int(10**18)),
                    "blockNumber": 18_999_903,
                    "confirmations": 96,
                    "matchedFields": ["tx_hash"],
                }
            ],
        }
    return {
        "provider": PROVIDER,
        "candidates": [
            {
                "txHash": _mock_tx_hash(seed),
                "from": (body.from_address or "0xqnfrom000000000000000000000000000001").lower(),
                "to": (body.to_address or "0xqnto00000000000000000000000000000001").lower(),
                "valueWei": str(int(float(body.amount or "1") * 10**18)),
                "blockNumber": 18_999_903,
                "confirmations": 96,
                "matchedFields": ["amount", "time_window"],
            }
        ],
    }
