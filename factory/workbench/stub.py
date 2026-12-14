"""Start the synthetic local MCP stub used by the integration tests."""
import argparse
from http.server import ThreadingHTTPServer
from test_integration import Stub

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=0)
    args = p.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Stub)
    print(f"http://127.0.0.1:{server.server_port}/mcp", flush=True)
    server.serve_forever()
