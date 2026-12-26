import base64
import hashlib
import hmac
from datetime import datetime, timezone
from urllib.parse import urlencode
import requests

class OKXAPIError(RuntimeError):
    pass

class OKXClient:
    def __init__(self, api_key, secret_key, passphrase, base_url, demo=True):
        self.api_key = api_key
        self.secret_key = secret_key
        self.passphrase = passphrase
        self.base_url = base_url.rstrip("/")
        self.demo = demo
        self.session = requests.Session()

    @staticmethod
    def _timestamp():
        return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")

    def _signature(self, timestamp, method, request_path, body=""):
        message = f"{timestamp}{method.upper()}{request_path}{body}"
        digest = hmac.new(self.secret_key.encode(), message.encode(), hashlib.sha256).digest()
        return base64.b64encode(digest).decode()

    def _request(self, method, path, params=None, private=False):
        params = params or {}
        query = urlencode(params)
        request_path = f"{path}?{query}" if query else path
        headers = {"Content-Type": "application/json"}
        if self.demo:
            headers["x-simulated-trading"] = "1"
        if private:
            timestamp = self._timestamp()
            headers.update({
                "OK-ACCESS-KEY": self.api_key,
                "OK-ACCESS-SIGN": self._signature(timestamp, method, request_path),
                "OK-ACCESS-TIMESTAMP": timestamp,
                "OK-ACCESS-PASSPHRASE": self.passphrase,
            })
        response = self.session.request(method, self.base_url + request_path,
                                        headers=headers, timeout=20)
        try:
            payload = response.json()
        except ValueError:
            raise OKXAPIError(f"Non-JSON response (HTTP {response.status_code}): {response.text[:300]}")
        if response.status_code >= 400:
            raise OKXAPIError(f"HTTP {response.status_code}: {payload}")
        if payload.get("code") != "0":
            raise OKXAPIError(f"OKX code {payload.get('code')}: {payload.get('msg','Unknown error')}")
        return payload.get("data", [])

    def get_ticker(self, instrument_id):
        return self._request("GET", "/api/v5/market/ticker",
                             {"instId": instrument_id}, private=False)

    def get_balance(self, currencies="BTC,ETH,USDT"):
        return self._request("GET", "/api/v5/account/balance",
                             {"ccy": currencies}, private=True)
