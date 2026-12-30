import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from lsp_client import LSPClient, path_to_uri


def test_diagnostics_waits_past_the_first_empty_publish(tmp_path):
    """pyright publishes [] first and the real errors a moment later."""
    client = LSPClient(str(tmp_path))
    client._ensure_open = lambda file: None
    uri = path_to_uri(client._abs("bad.py"))

    def publish(items):
        client._handle_notification(
            {"method": "textDocument/publishDiagnostics", "params": {"uri": uri, "diagnostics": items}}
        )

    publish([])
    timer = threading.Timer(0.1, publish, [[{"message": "not int"}]])
    timer.start()
    assert client.diagnostics("bad.py") == [{"message": "not int"}]
    timer.join()
