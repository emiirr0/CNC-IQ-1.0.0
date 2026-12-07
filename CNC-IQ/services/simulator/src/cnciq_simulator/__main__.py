"""Console and optional Modbus TCP runner."""

from __future__ import annotations

import argparse
import json
import sys
import time
import os
from urllib.request import Request, urlopen

from .model import MachineSimulator, Scenario
from .register_map import SPINDLE_RPM


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate CNC milling-machine sensor frames")
    parser.add_argument("--scenario", choices=[item.value for item in Scenario], default="normal")
    parser.add_argument("--count", type=int, default=10, help="number of samples; 0 runs until stopped")
    parser.add_argument("--interval", type=float, default=1.0, help="seconds between samples")
    parser.add_argument("--modbus", action="store_true", help="write holding registers to an OpenPLC server")
    parser.add_argument("--http", action="store_true", help="send simulation samples to the API in simulation mode")
    parser.add_argument("--api-url", default=os.getenv("API_URL", "http://api:8000"))
    parser.add_argument("--host", default="127.0.0.1", help="Modbus TCP host")
    parser.add_argument("--port", type=int, default=502, help="Modbus TCP port")
    parser.add_argument("--device-id", type=int, default=1, help="Modbus device ID")
    args = parser.parse_args()
    if args.count < 0:
        parser.error("--count must be zero or greater")
    if args.interval <= 0:
        parser.error("--interval must be greater than zero")
    return args


def main() -> int:
    args = parse_args()
    scenario = Scenario(args.scenario)
    simulator = MachineSimulator()
    client = None

    if args.modbus and args.http:
        parser.error("choose either --modbus PLC mode or --http simulation mode")

    if args.http and not args.modbus:
        token = os.getenv("SIMULATOR_TOKEN", "local-simulation-token")
        api_url = args.api_url.rstrip("/") + "/api/v1/internal/simulation-sample"
    else:
        token = ""
        api_url = ""

    if args.modbus:
        try:
            from pymodbus.client import ModbusTcpClient
        except ImportError:
            print("Install the optional dependency with: pip install -e '.[modbus]'", file=sys.stderr)
            return 2
        client = ModbusTcpClient(args.host, port=args.port, timeout=2)
        if not client.connect():
            print(f"Unable to connect to Modbus TCP server at {args.host}:{args.port}", file=sys.stderr)
            return 2

    tick = 0
    try:
        while args.count == 0 or tick < args.count:
            frame = simulator.sample(tick, scenario)
            if client is not None:
                response = client.write_registers(
                    address=SPINDLE_RPM,
                    values=frame.holding_registers(),
                    device_id=args.device_id,
                )
                if response.isError():
                    print(f"Modbus write failed at tick {tick}: {response}", file=sys.stderr)
                    return 1
            if args.http:
                request = Request(api_url, data=json.dumps(frame.to_dict()).encode(),
                                  headers={"Content-Type": "application/json", "X-Simulator-Token": token}, method="POST")
                try:
                    with urlopen(request, timeout=3) as response:
                        if response.status != 202:
                            print(f"Simulation sample rejected: HTTP {response.status}", file=sys.stderr)
                            return 1
                except Exception as exc:
                    print(f"Simulation API unavailable: {exc}", file=sys.stderr)
                    return 1
            print(json.dumps(frame.to_dict(), separators=(",", ":")), flush=True)
            tick += 1
            if args.count == 0 or tick < args.count:
                time.sleep(args.interval)
    except KeyboardInterrupt:
        return 130
    finally:
        if client is not None:
            client.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
