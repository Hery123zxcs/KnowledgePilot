"""Query synonym expansion for BM25 retrieval.

Users ask in colloquial terms ("全网最低价", "抄袭搬运") while platform
rules use formal terminology ("虚假宣传、价格欺诈", "知识产权"). BM25 is
exact-match, so those questions miss the right clause entirely (the main
failure class in the 2026-12-28 real-rules evaluation). This table maps
common colloquial triggers to the rule-book terms; expansion is appended
to the BM25 query only, the vector branch keeps the original question.

Keep entries generic (domain vocabulary, not per-question patches) and
re-run eval_1228/run_eval_v2.py after changing the table.
"""

SYNONYMS = {
    # 虚假宣传类：用户说价格/效果话术，条文说虚假宣传
    "最低价": ("虚假宣传", "价格欺诈"),
    "全网最低": ("虚假宣传", "价格欺诈"),
    "极限词": ("虚假宣传", "绝对化"),
    "夸大": ("虚假宣传",),
    "赚钱": ("虚假宣传", "欺诈"),
    "兼职": ("虚假宣传", "欺诈"),
    "种草": ("无真实体验", "虚假宣传"),
    "软广": ("营销倾向", "虚假宣传"),
    "假货": ("售卖假货", "假冒伪劣"),
    # 导流类：用户说联系方式/站外平台，条文说导流
    "联系方式": ("微信号", "手机号", "导流"),
    "微信": ("微信号", "导流"),
    "引流": ("导流",),
    "淘宝": ("网址链接", "营销倾向", "导流"),
    "拼多多": ("网址链接", "营销倾向", "导流"),
    "京东": ("网址链接", "营销倾向", "导流"),
    # 侵权类：用户说抄袭搬运，条文说知识产权
    "抄袭": ("知识产权", "著作权"),
    "搬运": ("知识产权", "著作权"),
    "盗图": ("知识产权", "著作权"),
    # 作弊类：用户说买粉刷量，条文说作弊
    "买粉": ("作弊", "刷量"),
    "买播放量": ("作弊", "刷量"),
    "刷量": ("作弊",),
    "刷赞": ("作弊",),
    "刷收藏": ("作弊",),
    "刷评论": ("作弊",),
    "涨粉": ("作弊",),
    # 处罚类：用户说限流封号，条文说限制展示/封禁
    "限流": ("限制展示",),
    "封号": ("封禁", "限制展示"),
}


def expand_query(question):
    """Append rule-book synonyms for colloquial triggers in the question."""
    extra = []
    for trigger, terms in SYNONYMS.items():
        if trigger in question:
            extra.extend(terms)
    if not extra:
        return question
    return question + " " + " ".join(dict.fromkeys(extra))
