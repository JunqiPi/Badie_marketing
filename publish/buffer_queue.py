"""只读：列出 Buffer 里排着的帖子（时间、文字、素材），用来核对。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import buffer

for c in buffer.channels():
    d = buffer.gql("query($input: PostsInput!) { posts(first: 20, input: $input) { edges { node { id text status dueAt assets { mimeType source } } } } }",
                   {"input": {"organizationId": c["organizationId"], "filter": {"channelIds": [c["id"]], "status": ["scheduled", "sending"]}}})["posts"]["edges"]
    for e in d:
        n = e["node"]
        print(f"::notice title={c['service']} {n['status']} {n['dueAt']}::" + repr(n["text"]) + " | " + str(n["assets"]))
    if not d:
        print(f"::notice title={c['service']}::没有排着的")
