import pathlib

P = pathlib.Path(
    r"C:\Users\Administrator\.dsh\profiles\desktop\node_modules\@local\dsh-self-boot\index.js"
)
with open(P, "r", encoding="utf-8", newline="") as f:
    s = f.read()
nl = "\r\n" if "\r\n" in s else "\n"

anchor1 = "if (event?.type !== 'user/message') return" + nl
anchor2 = "function userText(event) {"
assert s.count(anchor1) == 1, ("anchor1", s.count(anchor1))
assert s.count(anchor2) == 1, ("anchor2", s.count(anchor2))

s = s.replace(
    anchor1,
    anchor1 + "          if (isSnapshotEvent(event)) return" + nl,
    1,
)

helper = (
    "/** 时间/运行时快照也走 user/message，但不是人说的话；影子召回跳过。 */" + nl
    + "const SNAPSHOT_SOURCE_KINDS = new Set(['runtime-context', 'time-context'])" + nl
    + "function isSnapshotEvent(event) {" + nl
    + "  return SNAPSHOT_SOURCE_KINDS.has(event?.data?.source?.kind)" + nl
    + "}" + nl + nl
)
s = s.replace(anchor2, helper + anchor2, 1)

with open(P, "w", encoding="utf-8", newline="") as f:
    f.write(s)
print("patched:", P)
print("bytes:", P.stat().st_size)
