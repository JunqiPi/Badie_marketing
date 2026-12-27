"""把一条大片子排进 Buffer：Instagram、YouTube 英文频道、Threads 同一分钟发。内容在 content/film.json。

- 只有 "approved": true 才排（用户回“发”之后才改成 true）。
- 成片在本仓库的 Release 里（公开网址，Buffer 从那里取）。
- 已经排过的平台（film.json 里有 "scheduled"，或 Buffer 里有同样文字）会跳过，可以重跑。
- 改时间：把旧编号从 "scheduled" 移到 "replace"，会先删旧排期再排新的。
- Instagram 第一条评论：Buffer 免费版不能带，发出后用浏览器补（commentByHand）。
"""
import json
import os
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import buffer

F = json.loads((Path(__file__).resolve().parent.parent / "content/film.json").read_text(encoding="utf-8"))


def meta(service, e, assets):
    if service == "instagram":
        return {"instagram": {"type": "reel", "shouldShareToFeed": True, "isAiGenerated": True}}
    if service == "youtube":
        return {"youtube": {"type": "short", "title": e["title"], "categoryId": "17", "madeForKids": False, "isAiGenerated": True}}
    if not e.get("reply"):  # 只有一条，不做串文
        return {"threads": {"topic": e["topic"]}}
    return {"threads": {"topic": e["topic"], "thread": [{"text": e["text"], "assets": assets}, {"text": e["reply"], "assets": []}]}}


def main():
    if F.get("cancel"):  # 撤回还没发出去的排期：只删列出来的编号，删完再查一遍
        left = []
        for c in buffer.channels():
            for node in list(buffer.existing_texts(c).values()):
                if node["id"] in F["cancel"] and node["status"] == "scheduled":
                    buffer.delete_post(node["id"])
                    print(f"::notice title=撤掉了::{c['service']} {node['id']}")
            left += [n["id"] for n in buffer.existing_texts(c).values() if n["id"] in F["cancel"]]
        print(f"::notice title=撤完::还剩 {len(left)} 条 {left}")
        if left:
            raise SystemExit(1)
        return
    if F.get("approved") is not True:
        print("::notice title=没排::还没确认")
        return
    failed = False
    for c in buffer.channels():
        e = F.get(c["service"])
        if not e:
            continue
        if e.get("scheduled"):
            print(f"::notice title={c['service']}::已经排过了（{e['scheduled']}），跳过")
            continue
        url = f"https://github.com/{os.environ['GITHUB_REPOSITORY']}/releases/download/{F['tag']}/{e['file']}"
        try:
            urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=60).close()
            node = buffer.existing_texts(c).get(e["text"])
            if node and node["id"] == e.get("replace") and node["status"] == "scheduled":  # 改时间：先删旧的，确认没了再排
                buffer.delete_post(node["id"])
                node = buffer.existing_texts(c).get(e["text"])
            if node:
                print(f"::notice title={c['service']}::已经排过了，跳过（{node['id']} {node['status']}）")
                continue
            video = {"url": url}
            if "thumbnailOffset" in e:
                video["metadata"] = {"thumbnailOffset": e["thumbnailOffset"]}
            assets = [{"video": video}]
            r = buffer.gql(
                """mutation($input: CreatePostInput!) { createPost(input: $input) {
                     ... on PostActionSuccess { post { id dueAt status } }
                     ... on MutationError { message } } }""",
                {"input": {"text": e["text"], "channelId": c["id"], "schedulingType": "automatic", "mode": "customScheduled",
                           "dueAt": F["due"], "assets": assets, "metadata": meta(c["service"], e, assets)}},
            )["createPost"]
            if "message" in r:
                raise RuntimeError(r["message"])
            print(f"::notice title=排好了::{c['service']} {r['post']['dueAt']} status={r['post']['status']} id={r['post']['id']}")
        except (Exception, SystemExit) as x:  # 一个平台失败不影响其他平台
            failed = True
            print(f"::error title=没排成::{c['service']}: {x}")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
