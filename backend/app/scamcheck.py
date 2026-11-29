"""Kiểm tra dấu hiệu lừa đảo trong tin nhắn người bán và đường link. Bộ luật xác định, không gọi LLM.

Nguyên tắc: chỉ nêu "dấu hiệu rủi ro" kèm bằng chứng trích từ chính nội dung, không kết luận ai đó là lừa đảo.
Không thấy dấu hiệu không có nghĩa là an toàn. Danh sách tên miền chính thức chỉ là mẫu, cần cập nhật khi dùng thật.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from urllib.parse import urlparse

MAX_TEXT = 4000


def fold(text: str) -> str:
    """Hạ chữ thường và bỏ dấu tiếng Việt nhưng GIỮ NGUYÊN ĐỘ DÀI, để vị trí khớp trỏ đúng về văn bản gốc."""
    out = []
    for ch in text:
        if ch in "đĐ":
            out.append("d")
            continue
        base = unicodedata.normalize("NFD", ch)[:1]
        out.append(base.lower() if base else ch.lower())
    return "".join(out)


# --- tín hiệu văn bản ---------------------------------------------------------------------------
@dataclass(frozen=True)
class TextRule:
    code: str
    label: str
    weight: int
    severity: str
    patterns: tuple[str, ...]
    negate: str | None = None  # nếu đoạn ngay trước chỗ khớp (đã fold) khớp mẫu này thì bỏ qua: lời nhắc/phủ định, không phải yêu cầu


NEGATION = r"(khong|dung|tuyet\s+doi|canh\s+giac|can\s+than|luu\s+y)\b[^.!?,;]{0,30}$"
NEGATION_IMPERSONATION = r"(ke\s+ca|khong|dung|canh\s+giac|gia\s+mao|can\s+than|luu\s+y)\b[^.!?,;]{0,50}$"

TEXT_RULES: tuple[TextRule, ...] = (
    TextRule("sensitive_info", "Đòi mã OTP, mật khẩu, số thẻ hoặc giấy tờ cá nhân", 50, "high", (
        # phải có động từ yêu cầu đi kèm: nhắc "mang CCCD" hay tin nhắn OTP thật của ngân hàng không bị báo
        r"\b(gui|doc|cung\s+cap|nhap|cho\s+(em|minh|toi|chung\s+toi|ben\s+em)|chup|xac\s+minh|bao\s+cho)\b.{0,30}"
        r"(\botp\b|ma\s+xac\s+(thuc|nhan|minh)|mat\s+khau|\bcvv\b|\bcvc\b|so\s+the\b|\bcccd\b|can\s+cuoc|\bma\s+pin\b|thong\s+tin\s+dang\s+nhap)",
        r"(\botp\b|ma\s+xac\s+(thuc|nhan|minh)|mat\s+khau|\bcvv\b|so\s+the\b|\bcccd\b)\b.{0,20}\b(de\s+(mo\s+khoa|xac\s+minh|nhan)|ngay\b)",
    ), negate=NEGATION),
    TextRule("remote_access", "Yêu cầu cài ứng dụng điều khiển từ xa hoặc tệp lạ", 50, "high", (
        r"anydesk", r"ultraviewer", r"teamviewer", r"\bapk\b", r"cai\s+(dat\s+)?(app|ung\s+dung)", r"tai\s+(app|ung\s+dung)\s+(ve|de)",
    )),
    TextRule("fee_to_receive", "Đòi nộp phí trước để nhận tiền, quà hoặc giải ngân", 45, "high", (
        r"phi\s+(nhan|rut|giai\s+ngan|kich\s+hoat|xac\s+minh|bao\s+hiem)", r"dong\s+phi\s+(de|truoc)",
    )),
    TextRule("off_platform_payment", "Yêu cầu chuyển khoản ngoài kênh thanh toán có bảo vệ", 30, "high", (
        r"chuyen\s+khoan\s+(coc\s+)?(truoc|ngay|vao)", r"chuyen\s+(tien|khoan)\b.{0,40}(tai\s+khoan|stk)\s+ca\s+nhan",
        r"chuyen\s+ngoai", r"khong\s+(qua|dung)\s+(san|app|ung\s+dung)", r"\bchuyen\s+(em|minh|anh|chi)\s+truoc\b",
        r"\bgui\s+tien\s+(qua|vao)\b",
        # trả trước / cọc vào tài khoản hoặc ví cá nhân (mọi nhóm hàng)
        r"chuyen\s+khoan\s+(coc|lien|de\s+giu)", r"\bchuyen\s+truoc\b", r"\bck\s+truoc\b", r"\bck\s+(roi|xong)\b",
        r"chuyen\s+\d[\d.,]*\s*(k|tr|trieu|nghin|d|dong)?\s+truoc", r"qua\s+(vi|tai\s+khoan|tk)\s+ca\s+nhan",
        r"\bck\s+truoc\s+ship\s+sau", r"coc\s+\d+\s*(%|k\b|tr\b|trieu)?.{0,25}(qua|vao)\s+(zalo|telegram|vi\s+ca\s+nhan)",
    )),
    TextRule("payment_details", "Nhắc đến đặt cọc hoặc số tài khoản, cần kiểm chứng người nhận", 12, "low", (
        r"dat\s+coc", r"coc\s+truoc", r"\bstk\b", r"so\s+tai\s+khoan",
    )),
    TextRule("urgent_sale_prepay", "Bán hoặc pass gấp kèm yêu cầu trả tiền trước", 25, "medium", (
        r"\b(pass|ban|nhuong|thanh\s+ly|xa)\b.{0,40}(?<!khong\s)(?<!de\s)(?<!hen\s)(?<!the\s)(?<!duoc\s)(?<!muon\s)\bgap\b(?!\s+(truc\s+tiep|mat\b|nhau|o\b|tai\b|ban\b|anh\b|chi\b|nguoi|cuoi|duoc|lai\b|khach|em\b|minh\b|va\b|lan\b)).{0,80}(\btruoc\b|\bcoc\b|\bck\b|chuyen\s+(khoan|tien))",
        r"(?<!khong\s)(?<!de\s)(?<!hen\s)(?<!the\s)(?<!duoc\s)(?<!muon\s)\bgap\b(?!\s+(truc\s+tiep|mat\b|nhau|o\b|tai\b|ban\b|anh\b|chi\b|nguoi|cuoi|duoc|lai\b|khach|em\b|minh\b|va\b|lan\b)).{0,40}(chuyen\s+khoan|\bck\b|\bcoc\b|chuyen\s+tien).{0,40}\btruoc\b",
        r"\b(pass|ban)\s+(lai\s+)?(?<!khong\s)(?<!de\s)(?<!hen\s)(?<!the\s)(?<!duoc\s)(?<!muon\s)\bgap\b(?!\s+(truc\s+tiep|mat\b|nhau|o\b|tai\b|ban\b|anh\b|chi\b|nguoi|cuoi|duoc|lai\b|khach|em\b|minh\b|va\b|lan\b)).{0,80}(\btruoc\b|\bcoc\b)",
    )),
    TextRule("transfer_only_no_meet", "Chỉ nhận chuyển khoản, từ chối gặp mặt hoặc kênh có bảo vệ", 35, "high", (
        r"\bchi\s+(nhan\s+)?(chuyen\s+khoan|ck)\b", r"khong\s+(gap|giao\s+dich\s+truc\s+tiep|giao\s+truc\s+tiep)\b",
        r"khong\s+(giao\s+)?(cod|ship\s+cod)\b", r"khong\s+(nhan\s+)?(cho\s+)?xem\s+(hang|vé|ve|truoc)", r"khong\s+(qua|dung|nhan)\s+(trung\s+gian|bao\s+dam|escrow)",
        r"tu\s+choi\s+(gap|trung\s+gian|cod|bao\s+dam)", r"khong\s+(the\s+)?gap\s+duoc",
    )),
    TextRule("screenshot_instead_of_ticket", "Gửi ảnh chụp màn hình thay cho mã vé thật", 25, "medium", (
        r"(gui|dua|cho)\b.{0,15}anh\s+chup\s+(man\s+hinh|ve|ma)", r"anh\s+chup\s+(man\s+hinh\s+)?(ve|ma\s+(ve|qr))",
        r"ma\s+(qr|ve)\s+(nam\s+)?(o\s+|trong\s+)anh", r"\bscreenshot\b", r"gui\s+bill\s+(la|roi)\s+co\s+ve",
    )),
    TextRule("link_refund_verify", "Link hoàn tiền, cập nhật hoặc xác minh tài khoản", 40, "high", (
        r"(hoan\s+tien|cap\s+nhat|xac\s+minh|xac\s+thuc)\b.{0,80}(https?://|www\.|bit\.ly|\b[a-z0-9-]+\.(com|vn|top|click|xyz|vip|icu|cc|site|online|link)\b)",
        r"(https?://|www\.|bit\.ly|\b[a-z0-9-]+\.(com|vn|top|click|xyz|vip|icu|cc|site|online|link)\b)\S*.{0,80}(hoan\s+tien|cap\s+nhat\s+(thong\s+tin|tai\s+khoan)|xac\s+minh\s+tai\s+khoan)",
    )),
    TextRule("impersonation", "Tự nhận là nhân viên, ngân hàng, cơ quan chức năng", 25, "medium", (
        r"nhan\s+vien\s+(momo|ngan\s+hang|ho\s+tro|bao\s+mat)", r"\bcong\s+an\b", r"\btoa\s+an\b", r"\bbuu\s+dien\b",
        r"bo\s+phan\s+(bao\s+mat|xac\s+minh|cham\s+soc)", r"\bcskh\b", r"tai\s+khoan\s+(cua\s+ban\s+)?(bi\s+)?(khoa|han\s+che)",
    ), negate=NEGATION_IMPERSONATION),
    TextRule("urgency", "Tạo áp lực phải làm ngay", 20, "medium", (
        r"(?<!khong\s)(?<!de\s)(?<!hen\s)(?<!the\s)(?<!duoc\s)(?<!muon\s)\bgap\b(?!\s+(truc\s+tiep|mat\b|nhau|o\b|tai\b|ban\b|anh\b|chi\b|nguoi|cuoi|duoc|lai\b|khach|em\b|minh\b|va\b|lan\b))", r"ngay\s+bay\s+gio", r"nhanh\s+(tay|keo)", r"\bcon\s+\d+\s+(ve|suat|phong|slot)\s+(cuoi|duy\s+nhat)",
        r"chi\s+con\s+\d+\s+(ve|cho|suat|phong|slot)", r"het\s+han", r"keo\s+het", r"trong\s+vong\s+\d+\s*(phut|gio|p\b)",
        r"\d+\s+(tieng|phut)\s+nua", r"cuoi\s+cung", r"chi\s+con\s+\d+\s+(may|chiec|cai|bo|doi|size)", r"sale\s+cuoi", r"xa\s+kho",
        r"chi\s+(trong\s+)?hom\s+nay", r"ai\s+nhanh", r"het\s+gio", r"quyet\s+nhanh",
    )),
    TextRule("too_good_price", "Giá hoặc ưu đãi bất thường", 20, "medium", (
        r"giam\s+(den\s+|sau\s+)?[5-9]\d\s*%", r"gia\s+soc", r"re\s+vo\s+dich", r"\b0\s*d\b", r"tang\s+ve", r"(tang|trung)\s+.{0,20}mien\s+phi",
        r"\bgia\s+chi\s+\d", r"\bcon\s+\d{2,3}\s*k\b", r"re\s+hon\s+.{0,10}\d+\s*%", r"sieu\s+re", r"gia\s+hoi\b", r"gia\s+(re\s+)?bat\s+ngo",
        r"trung\s+thuong", r"qua\s+tang", r"nhan\s+thuong",
    )),
    TextRule("move_off_app", "Kéo sang kênh chat riêng khó kiểm chứng", 15, "low", (
        r"\bzalo\b", r"telegram", r"whatsapp", r"\bviber\b", r"nhan\s+tin\s+rieng", r"lien\s+he\s+qua", r"\binbox\b",
    )),
)

# --- link ----------------------------------------------------------------------------------------
OFFICIAL_DOMAINS = {  # tên miền chính thức (danh sách mẫu, thương hiệu hư cấu trên tên miền .example) -> tên hiển thị
    "momo.vn": "MoMo",  # Brand_Allowlist_Item duy nhất: tên nhà tổ chức cuộc thi
    "skyvela.example": "Skyvela Air", "cloudharbor.example": "Cloudharbor Airways", "lotusjet.example": "Lotusjet",
    "stayorbit.example": "Stayorbit", "tripnimbus.example": "Tripnimbus", "ticketmeadow.example": "Ticketmeadow",
    "cinebloom.example": "Cinebloom", "starreel.example": "Starreel Cinema", "busquill.example": "Busquill",
    "greenrail.example": "Greenrail Lines",
}
BRAND_KEYWORDS = {  # từ khóa thương hiệu -> tên miền chính thức
    "momo": "momo.vn", "skyvela": "skyvela.example", "cloudharbor": "cloudharbor.example", "lotusjet": "lotusjet.example",
    "stayorbit": "stayorbit.example", "tripnimbus": "tripnimbus.example", "ticketmeadow": "ticketmeadow.example",
    "cinebloom": "cinebloom.example", "starreel": "starreel.example", "busquill": "busquill.example",
    "greenrail": "greenrail.example",
}
SHORTENERS = {"bit.ly", "tinyurl.com", "cutt.ly", "t.ly", "rebrand.ly", "is.gd", "s.id", "shorturl.at", "ow.ly", "tiny.cc", "goo.gl"}
SUSPICIOUS_TLDS = {"xyz", "top", "click", "icu", "vip", "cc", "buzz", "cfd", "sbs", "rest", "fun", "live", "site", "online", "link"}
SECOND_LEVEL = {"com", "net", "org", "edu", "gov", "co"}  # dạng .com.vn, .net.vn, .co.uk
URL_RE = re.compile(
    r"(?i)(?:https?://|www\.)[^\s<>\"'()]+|\b[a-z0-9][a-z0-9-]*(?:\.[a-z0-9-]+)*\.(?:com|vn|net|org|xyz|top|click|icu|vip|cc|site|online|shop|info|link|me|ly|app|buzz|cfd|sbs|id)\b(?:/[^\s<>\"'()]*)?")


def registered_domain(host: str) -> str:
    labels = host.split(".")
    if len(labels) >= 3 and labels[-2] in SECOND_LEVEL and len(labels[-1]) == 2:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:]) if len(labels) >= 2 else host


def _lookalike(host: str) -> str:
    """Quy các ký tự hay bị tráo (0→o, 1→l, rn→m) và bỏ gạch ngang để bắt tên miền nhái thương hiệu."""
    h = host.replace("0", "o").replace("1", "l").replace("rn", "m").replace("-", "").replace(".", "")
    return h


def analyze_url(raw: str) -> dict:
    url = raw.rstrip(".,;:!?)")
    parsed = urlparse(url if "://" in url else "http://" + url if not url.lower().startswith("www.") else "http://" + url)
    issues: list[dict] = []
    score = 0

    def add(code: str, label: str, weight: int) -> None:
        nonlocal score
        issues.append({"code": code, "label": label})
        score += weight

    netloc = parsed.netloc
    host = (parsed.hostname or "").lower()
    if "@" in netloc:
        add("userinfo_trick", "Địa chỉ chứa ký tự @ để đánh lừa phần tên miền thật", 45)
    if url.lower().startswith("http://"):
        add("no_https", "Không dùng HTTPS", 15)
    if re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", host):
        add("ip_host", "Dùng địa chỉ IP thay vì tên miền", 40)
    if "xn--" in host or any(ord(c) > 127 for c in host):
        add("punycode", "Tên miền chứa ký tự lạ có thể nhái chữ quen thuộc", 35)
    reg = registered_domain(host)
    tld = host.rsplit(".", 1)[-1] if "." in host else ""
    if reg in SHORTENERS:
        add("shortener", "Link rút gọn che giấu địa chỉ đích", 25)
    if tld in SUSPICIOUS_TLDS:
        add("suspicious_tld", f"Đuôi tên miền .{tld} hay bị lạm dụng", 15)
    if host.count(".") >= 4:
        add("many_subdomains", "Quá nhiều tên miền con", 10)
    if host.count("-") >= 3:
        add("many_hyphens", "Tên miền chứa nhiều dấu gạch ngang", 10)

    official = OFFICIAL_DOMAINS.get(reg)
    if not official:
        flat = _lookalike(host)
        for keyword, real in BRAND_KEYWORDS.items():
            if keyword in flat and reg != real:
                add("brand_impersonation", f"Tên miền có chữ \"{keyword}\" nhưng không phải trang chính thức ({real})", 50)
                break
    return {"url": url[:200], "host": host, "registered_domain": reg, "official_for": official,
            "issues": issues, "score": min(score, 80)}


HOLDER_RE = re.compile(r"(chu\s+(tai\s+khoan|tk)|\bctk\b|ten\s+tai\s+khoan|mang\s+ten|tai\s+khoan\s+ten)\s*:?\s*")
SHOP_RE = re.compile(r"((ten\s+)?(shop|cua\s+hang|tiem)(\s+la)?|ben)\s*:?\s*")
GENERIC_NAME_WORDS = {"shop", "store", "travel", "tour", "tours", "cong", "ty", "tnhh", "cua", "hang", "ten", "la", "va"}


def _capitalized_run(text: str, start: int, limit: int = 4) -> tuple[int, int] | None:
    """Chuỗi tối đa `limit` từ viết hoa liên tiếp bắt đầu từ vị trí `start` của văn bản gốc, trả (đầu, cuối) hoặc None."""
    pos, first, end = start, None, start
    for m in re.finditer(r"[^\W\d_]+", text[start:start + 80]):
        if m.start() - (end - start) > 2 and first is not None:
            break
        if not m.group(0)[0].isupper():
            if first is None and m.group(0).lower() in ("cong", "ty", "tnhh"):
                end = start + m.end()
                continue
            break
        first = start + m.start() if first is None else first
        end = start + m.end()
        if len(text[first:end].split()) >= limit:
            break
    return (first, end) if first is not None else None


def _account_name_mismatch(text: str, folded: str) -> str | None:
    """Tên chủ tài khoản (viết hoa) không chung từ nào với tên shop/người bán nêu trong cùng văn bản -> trả đoạn trích."""
    holder = HOLDER_RE.search(folded)
    if not holder:
        return None
    h_run = _capitalized_run(text, holder.end())
    if not h_run:
        return None
    shops = [s for s in SHOP_RE.finditer(folded) if not (holder.start() <= s.start() < h_run[1])]
    for s in shops:
        s_run = _capitalized_run(text, s.end())
        if not s_run:
            continue
        h_tokens = {t for t in fold(text[h_run[0]:h_run[1]]).split() if t not in GENERIC_NAME_WORDS}
        s_tokens = {t for t in fold(text[s_run[0]:s_run[1]]).split() if t not in GENERIC_NAME_WORDS}
        if h_tokens and s_tokens and not (h_tokens & s_tokens):
            return text[holder.start():h_run[1]].strip()[:60]
    return None


# --- tổng hợp --------------------------------------------------------------------------------
LEVELS = ((70, "critical", "Rất nhiều dấu hiệu rủi ro"), (45, "high", "Nhiều dấu hiệu rủi ro"),
          (20, "medium", "Có một số dấu hiệu rủi ro"), (0, "low", "Ít dấu hiệu rủi ro"))

ADVICE = {
    "critical": ["Không chuyển tiền, không cung cấp OTP, mật khẩu, số thẻ hay giấy tờ cho người này.",
                 "Tự mở trang hoặc ứng dụng chính thức (gõ địa chỉ thủ công, không bấm link trong tin nhắn) để kiểm tra lại.",
                 "Nếu đã chuyển tiền hoặc lộ thông tin: liên hệ ngân hàng ngay để khóa hoặc đổi thông tin, và trình báo cơ quan chức năng."],
    "high": ["Tạm dừng, không chuyển tiền hay gửi thông tin nhạy cảm.",
             "Đối chiếu với trang chính thức của đơn vị hoặc đặt vé qua kênh có bảo vệ người mua.",
             "Yêu cầu người bán chứng minh danh tính và giấy phép trước khi thanh toán."],
    "medium": ["Cẩn trọng, kiểm tra thêm trước khi thanh toán.",
               "Ưu tiên thanh toán qua kênh có bảo vệ thay vì chuyển khoản trực tiếp cho cá nhân."],
    "low": ["Không thấy dấu hiệu rõ ràng, nhưng điều này không có nghĩa là an toàn.",
            "Vẫn nên đặt vé qua kênh chính thức và giữ lại bằng chứng giao dịch."],
}


def check(text: str) -> dict:
    text = (text or "")[:MAX_TEXT]
    if not text.strip():
        raise ValueError("Cần dán nội dung tin nhắn hoặc link để kiểm tra")
    folded = fold(text)
    signals: list[dict] = []
    score = 0
    for rule in TEXT_RULES:
        for pat in rule.patterns:
            m = next((x for x in re.finditer(pat, folded)
                      if not (rule.negate and re.search(rule.negate, folded[max(0, x.start() - 40):x.start()]))), None)
            if m:
                evidence = text[m.start():m.end()].strip()[:60]
                signals.append({"code": rule.code, "label": rule.label, "severity": rule.severity, "evidence": evidence})
                score += rule.weight
                break
    mismatch = _account_name_mismatch(text, folded)
    if mismatch:
        signals.append({"code": "account_name_mismatch", "label": "Tên chủ tài khoản nhận tiền khác tên shop hoặc người bán",
                        "severity": "high", "evidence": mismatch})
        score += 40
    urls = [analyze_url(m.group(0)) for m in URL_RE.finditer(text)][:5]
    for u in urls:
        score += u["score"]
        for issue in u["issues"]:
            if issue["code"] in ("brand_impersonation", "userinfo_trick", "ip_host", "punycode"):
                signals.append({"code": issue["code"], "label": issue["label"], "severity": "high", "evidence": u["host"][:60], "from_url": True})
    # Kết hợp nguy hiểm: ép chuyển khoản ngoài kênh cộng với áp lực thời gian hoặc giá quá rẻ
    codes = {s["code"] for s in signals}
    if "off_platform_payment" in codes and codes & {"urgency", "too_good_price"}:
        score += 10
    score = min(score, 100)
    level, headline = next((lv, hd) for threshold, lv, hd in LEVELS if score >= threshold)
    return {"score": score, "level": level, "headline": headline, "signals": signals, "urls": urls, "advice": ADVICE[level],
            "disclaimer": "Đây là phân tích dấu hiệu bằng luật tự động, không phải kết luận ai đó lừa đảo."}


def risk_block(report: dict) -> dict:
    block = {
        "kind": "risk_report", "level": report["level"], "score": report["score"], "headline": report["headline"],
        "signals": [{"label": s["label"], "severity": s["severity"], "source": s.get("source") or "rule",
                     **({"evidence": s["evidence"]} if s.get("evidence") else {}),
                     **({"price_detail": s["price_detail"]} if s.get("price_detail") else {})}
                    for s in report["signals"] if not s.get("from_url")],  # lỗi của link đã hiện ở mục link
        "urls": [{"host": u["host"], "verdict": "official" if u["official_for"] and not u["issues"] else "risky" if u["issues"] else "unknown",
                  "issues": [i["label"] for i in u["issues"]]} for u in report["urls"]],
        "advice": report["advice"],
    }
    if report.get("ai_note"):
        block["ai_note"] = report["ai_note"]
    if report.get("references"):
        block["references"] = report["references"]
    return block
