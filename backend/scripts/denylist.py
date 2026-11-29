"""Danh sách Real_Entity bị cấm xuất hiện trong sản phẩm (dữ liệu thuần, không I/O).

Khớp không phân biệt hoa thường và dấu tiếng Việt. Module này bị rule_check bỏ qua khi quét.
"""

from __future__ import annotations

# Hãng hàng không, nhà vé, rạp chiếu phim, nền tảng đặt chỗ thật.
_COMMERCIAL = (
    "vietjet", "vietjetair", "vietjetair.com", "vietnam airlines", "vietnamairlines", "vietnamairlines.com",
    "bamboo airways", "bambooairways", "bambooairways.com", "traveloka", "traveloka.com", "agoda", "agoda.com",
    "booking.com", "ticketbox", "ticketbox.vn", "cgv", "cgv.vn", "galaxy cinema", "galaxycine", "galaxycine.vn",
    "vexere", "vexere.com", "futa bus", "futabus", "futabus.vn", "duong sat viet nam", "dsvn.vn",
    # Biến thể host URL của nền tảng đặt chỗ thương mại (Task 4.1).
    "ivivu", "ivivu.com", "mytour", "mytour.vn", "vntrip", "vntrip.vn", "expedia", "expedia.com",
    "tripadvisor", "tripadvisor.com", "klook", "klook.com", "kkday", "kkday.com", "12go", "12go.asia",
    "baolau", "baolau.vn", "tiket.com", "airasia", "airasia.com", "jetstar", "jetstar.com",
    "vietravelairlines", "vietravelairlines.com", "pacificairlines", "lottecinema", "lottecinemavn.com",
    "bhdstar", "bhdstar.vn", "skyscanner", "skyscanner.com", "kayak.com", "trivago", "trivago.com",
    "vetaure", "vetaure.com", "tickets.vn", "vemaybay.vn", "abay.vn",
)

# Địa danh, điểm tham quan thật từng dùng trong seed.py (TOUR_TEMPLATES) làm nội dung bán.
_LANDMARKS = (
    "ha long", "trang an", "hang mua", "cai rang", "cu chi", "ba na", "cau vang", "ban cat cat",
    "dinh doc lap", "cho ben thanh", "my khe", "pho co hoi an", "ngu hanh son", "son tra", "cu lao cham",
    "datanla", "ho xuan huong", "langbiang", "van phong", "thap ba", "bai sao", "bai dai", "dinh cau",
    "dai noi", "chua thien mu", "deo hai van", "lan ha", "u minh", "mui ca mau", "cat ba", "do son", "sapa", "ninh binh", "ca mau",
)

REAL_ENTITY_DENYLIST: tuple[str, ...] = _COMMERCIAL + _LANDMARKS

# Real_Entity được phép nhắc tới, kèm lý do.
ALLOWLIST: dict[str, str] = {
    "momo": "Contest organizer brand; Product is a MoMo TechDay 2026 submission.",
}

for _term in REAL_ENTITY_DENYLIST:
    if not _term or not _term.strip():
        raise ValueError("REAL_ENTITY_DENYLIST contains an empty term")
for _term, _why in ALLOWLIST.items():
    if not _term or not _term.strip():
        raise ValueError("ALLOWLIST contains an empty term")
    if not _why or not _why.strip():
        raise ValueError(f"ALLOWLIST term {_term!r} needs a justification")
