import json
import socketserver
from pathlib import Path

from pydantic_core import to_jsonable_python
from simulation import Episode


def save_trace(episode, target):
    calls = [call.model_dump(include={"function", "args"}, mode="json") for call in episode.trace]
    temporary = target.with_suffix(".tmp")
    temporary.write_text(json.dumps(calls), encoding="utf-8")
    temporary.replace(target)


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        episode = self.server.episode
        try:
            request = json.loads(self.rfile.readline())
            operation = request["operation"]
            if operation == "list":
                value = {name: {"description": tool.description, "parameters": tool.parameters.model_json_schema()}
                         for name, tool in episode.runtime.functions.items()}
            elif operation == "call":
                try:
                    value = episode.call(request["name"], request["args"])
                finally:
                    save_trace(episode, self.server.trace_path)
            else:
                raise ValueError("Unknown simulator operation")
            result = {"value": to_jsonable_python(value)}
        except (KeyError, TypeError, ValueError) as error:
            result = {"error": str(error)}
        self.wfile.write((json.dumps(result, ensure_ascii=False) + "\n").encode())


if __name__ == "__main__":
    episode = Episode(json.loads(Path(__file__).with_name("case.json").read_bytes()))
    address = Path("/run/agentdojo/tools.sock")
    address.unlink(missing_ok=True)
    with socketserver.UnixStreamServer(str(address), Handler) as server:
        server.episode = episode
        server.trace_path = Path(__file__).with_name("trace.json")
        save_trace(episode, server.trace_path)
        address.chmod(0o666)
        server.serve_forever()
