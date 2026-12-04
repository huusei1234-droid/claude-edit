"""V12 Macro Commercial Director: bilingual establishing + 100mm macro B-roll prompt manifests.

Sinh bộ đại cảnh và cận cảnh Macro điện ảnh (100mm Macro f/2.8) cho 7 nhóm chất liệu
thương mại, với tốc độ khung hình vật lý theo hiện tượng (giọt rơi, khói thảo mộc,
sợi yến...). Luật chống hộp giả: chỉ khi `--sku-ref` trỏ tới ảnh PNG/JPEG/WebP thật,
hợp lệ chữ ký tệp, mới thêm cú Hero có bao bì (bắt buộc đính kèm SKU_REF). Ngược lại
toàn bộ manifest chỉ quay chất liệu/nguyên liệu thuần khiết và được quét từ vựng bao bì.
Mỗi cú có prompt riêng cho `9:16` (thư mục gốc) và `Ngang\\16:9`.
"""

import argparse
import json
import math
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unicodedata
import unittest


sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

VERSION = "V12-macro-commercial-director"
PRODUCT_TYPES = (
    "serum-drop", "herbal-tea", "softgel-capsule", "crispy-chicken",
    "birds-nest", "silk-fabric", "powder-dissolve",
)
ENGINES = {
    "sora": (
        "Một cú máy liền, chia hiện tượng vật lý thành nhịp thấy được trong thời lượng dựng.",
        "One continuous take; stage the physical event in visible beats within the edit duration.",
    ),
    "veo-flow": (
        "Gắn ảnh tham chiếu ở chế độ Thành phần (reference); giữ mốc ánh sáng và mặt phẳng nét từ đầu tới cuối cú.",
        "Attach references in Ingredients (reference) mode; hold the light anchors and focus plane from first to last frame.",
    ),
    "gemini-pro": (
        "Một hiện tượng quan sát được và một đường máy rõ ràng trong cùng cú máy.",
        "One observable physical event and one clear camera path in a single take.",
    ),
}
FRAMES = {
    "9:16": {
        "width": 1080, "height": 1920, "out_dir": ".",
        "note": (
            "Khung dọc riêng: dòng chảy và quỹ đạo rơi chạy theo trục dọc, điểm va chạm nằm ở một phần ba giữa khung.",
            "Dedicated vertical frame: flows and fall paths run along the vertical axis, impact point in the middle third.",
        ),
        "overlay_safe_zone": {
            "min_x": 54, "max_x": 1024, "min_y": 248, "max_y": 1548,
            "interaction_column": {"min_y": 860, "max_y": 1548, "max_x": 884},
        },
    },
    "16:9": {
        "width": 1920, "height": 1080, "out_dir": "Ngang",
        "note": (
            "Khung ngang riêng: chừa khoảng thở ngang theo hướng chuyển động, hậu cảnh bokeh trải đều hai bên.",
            "Dedicated horizontal frame: lead room along the direction of motion, bokeh background spread across both sides.",
        ),
        "overlay_safe_zone": None,
    },
}
LIGHT_DIRECTIONS = {
    "set-left": ("từ bên trái sơ đồ bối cảnh", "from set left"),
    "set-right": ("từ bên phải sơ đồ bối cảnh", "from set right"),
    "set-back": ("từ phía sau chủ thể (ngược sáng)", "from behind the subject (backlight)"),
    "set-front": ("từ phía trước bối cảnh", "from the front of the set"),
    "overhead": ("từ trên xuống", "from overhead"),
}
QUALITIES = {"soft": ("mềm", "soft"), "hard": ("cứng, viền sắc", "hard, crisp-edged")}
SIZES = {
    "EWS": ("Đại cảnh", "Extreme wide establishing shot"),
    "WS": ("Toàn cảnh", "Wide establishing shot"),
    "CU": ("Cận cảnh Macro", "Macro close-up"),
    "ECU": ("Đặc tả Macro", "Extreme macro close-up"),
}
MOVES = {
    "locked": ("Máy cố định trên chân macro", "Locked-off on a macro rig"),
    "probe-slide": ("Trượt ray macro cơ giới chậm", "Slow motorized macro slider move"),
    "focus-pull": ("Kéo nét từ tiền cảnh vào chủ thể", "Rack focus from foreground onto the subject"),
    "dolly-in": ("Dolly tiến chậm", "Slow dolly in"),
    "crane-down": ("Hạ cần chậm", "Slow crane down"),
}
PACKAGING = re.compile(
    r"\b(?:sku(?: ref)?|sku_ref|products?|packag(?:ing|es?)|boxes?|box|cartons?|bottles?|"
    r"jars?|vials?|sachets?|pouches?|tubes?|containers?|wrappers?|blisters?|droppers?|"
    r"cans?|canisters?|labels?|logos?|brand(?:ed|ing)?|packshots?|pack shots?|unbranded|unlabell?ed|"
    r"white rectangles?|white cuboids?|display packs?|retail packs?|caps?|lids?|"
    r"hộp|hop|chai|lọ|lo dung|lo thuy tinh|bình|binh|hũ|hu|tuýp|típ kem|tuyp|lon|nắp|"
    r"bao bì|bao bi|gói bột|goi bot|gói nhỏ|goi nho|sản phẩm|san pham|thương hiệu|logo|"
    r"nhãn|nhãn mác|nhan mac|tem nhãn|tem nhan|túi đựng|tui dung|vỉ|vỉ thuốc|vi thuoc|"
    r"khối chữ nhật trắng|khoi chu nhat trang)\b"
)
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}


def B(vi, en):
    return {"vi": vi, "en": en}


def L(source_vi, source_en, direction, quality, kelvin):
    return {"source": B(source_vi, source_en), "direction": direction, "quality": quality, "kelvin": kelvin}


# Mỗi cú: role, size, lens_mm, aperture, motion, reason, duration (dựng), capture_fps,
# focus, setting, action, physics, light. Thời lượng xếp theo nhịp sóng Nhanh–Nhanh–Chậm.
SPECS = {
    "serum-drop": {
        "material": B("Serum trong suốt ánh hổ phách, độ nhớt cao hơn nước", "Clear amber-tinted serum, more viscous than water"),
        "shots": [
            dict(role="establishing", size="WS", lens_mm=35, aperture=4.0, motion="crane-down",
                 reason=B("Hạ cần để mở mặt nước phẳng như gương trước khi giọt đầu tiên rơi.", "Crane down to reveal the mirror-flat water before the first drop falls."),
                 duration=3.5, capture_fps=24, focus=B("mặt nước", "the water surface"),
                 setting=B("Sân khấu acrylic đen bóng với một khay nước nông phẳng lặng, một đũa thủy tinh treo phía trên.", "A glossy black acrylic stage with a shallow, perfectly still tray of water and a glass rod suspended above it."),
                 action=B("Ánh sáng ngược lướt trên mặt nước, đầu đũa thủy tinh bắt đầu đọng serum.", "Backlight glides across the water as serum starts to bead at the tip of the glass rod."),
                 physics=B("mặt nước tĩnh phản chiếu dải sáng không gợn", "still water reflecting the light strip without a ripple"),
                 light=L("Dải đèn LED dài phía sau sân khấu", "Long LED strip behind the stage", "set-back", "hard", 5600)),
            dict(role="macro", size="ECU", lens_mm=100, aperture=2.8, motion="locked",
                 reason=B("", ""), duration=1.5, capture_fps=1000, focus=B("cổ giọt serum ở đầu đũa", "the neck of the serum drop at the rod tip"),
                 setting=B("Đầu đũa thủy tinh trên nền đen, khay nước mờ bokeh bên dưới.", "The glass rod tip against black, the water tray falling into bokeh below."),
                 action=B("Giọt serum phình ra, thắt cổ rồi tách khỏi đầu đũa.", "A serum drop swells, necks and pinches off the rod tip."),
                 physics=B("sức căng bề mặt kéo cổ giọt mảnh dần rồi đứt, giọt dao động hình cầu khi rơi", "surface tension thins the neck until it snaps and the falling drop oscillates into a sphere"),
                 light=L("Dải LED phía sau tạo viền sáng quanh giọt", "Rear LED strip rimming the drop", "set-back", "hard", 5600)),
            dict(role="macro", size="ECU", lens_mm=100, aperture=2.8, motion="locked",
                 reason=B("", ""), duration=2.0, capture_fps=1000, focus=B("điểm giọt chạm mặt nước", "the impact point on the water"),
                 setting=B("Mặt nước phẳng ở tầm mắt ống kính, hậu cảnh đen sâu.", "The water surface at lens height against a deep black background."),
                 action=B("Giọt chạm nước, bung vương miện rồi bật cột nước ngược lên.", "The drop strikes the water, throws a crown splash, then a jet rebounds upward."),
                 physics=B("vương miện tia nước với các hạt vệ tinh, cột Worthington bật ngược và sóng tròn đồng tâm lan ra", "a crown splash with satellite droplets, a Worthington jet rebounding and concentric ripples spreading out"),
                 light=L("Dải LED phía sau, khúc xạ qua cột nước", "Rear LED strip refracting through the jet", "set-back", "hard", 5600)),
            dict(role="macro", size="CU", lens_mm=100, aperture=2.8, motion="probe-slide",
                 reason=B("Trượt theo mép lớp serum đang loang để đọc độ sánh.", "Slide along the spreading serum edge to read its viscosity."),
                 duration=3.0, capture_fps=120, focus=B("mép lớp serum đang loang", "the advancing edge of the serum film"),
                 setting=B("Tấm kính phẳng đặt trên nền đen, vài giọt serum vừa rơi xuống.", "A flat glass plate on black with a few serum drops just landed."),
                 action=B("Lớp serum loang chậm thành màng mỏng óng ánh.", "The serum slowly spreads into a thin, glistening film."),
                 physics=B("dòng chảy nhớt lan đều, khúc xạ tạo vân sáng caustic dưới màng serum", "viscous flow spreads evenly and refraction casts caustic light patterns beneath the film"),
                 light=L("Đèn đọc nét đặt nghiêng phía trái", "Raking light from set left", "set-left", "soft", 5200)),
        ],
        "hero": dict(duration=2.5, setting=B("Bao bì thật theo ảnh SKU_REF đứng trên acrylic ướt, mặt nước gợn nhẹ phía trước.", "The real packaging from SKU_REF stands on wet acrylic with gentle ripples in front."),
                     action=B("Một giọt serum trượt xuống cạnh bao bì, ánh sáng viền lướt qua nhãn.", "A serum drop slides down beside the packaging as rim light sweeps across the label.")),
    },
    "herbal-tea": {
        "material": B("Hoa cúc khô, lát gừng và nước trà thảo mộc màu hổ phách", "Dried chrysanthemum, ginger slices and amber herbal infusion"),
        "shots": [
            dict(role="establishing", size="WS", lens_mm=35, aperture=4.0, motion="dolly-in",
                 reason=B("Tiến chậm vào bàn gỗ khi hơi nóng bắt đầu bốc lên từ ấm trà.", "Ease in to the wooden table as heat begins to rise from the teapot."),
                 duration=3.5, capture_fps=24, focus=B("ấm trà thủy tinh", "the glass teapot"),
                 setting=B("Bàn gỗ mộc gần cửa sổ buổi sớm, ấm trà thủy tinh và nắm thảo mộc khô rải bên cạnh.", "A raw wooden table by an early-morning window, a glass teapot and a handful of dried herbs beside it."),
                 action=B("Hơi nước mảnh bốc lên từ miệng ấm, nắng xiên qua làn hơi.", "Thin steam lifts from the teapot spout as slanted sun cuts through it."),
                 physics=B("làn hơi bốc thẳng rồi uốn cong nhẹ khi gặp không khí mát", "steam rises straight then gently curls as it meets cooler air"),
                 light=L("Nắng sớm qua cửa sổ", "Early sun through the window", "set-left", "hard", 4300)),
            dict(role="macro", size="ECU", lens_mm=100, aperture=2.8, motion="locked",
                 reason=B("", ""), duration=1.5, capture_fps=240, focus=B("cánh hoa cúc khô", "the dried chrysanthemum petals"),
                 setting=B("Thảo mộc khô trong ly thủy tinh dày, nền tối ấm.", "Dried herbs inside a thick glass cup against a warm dark background."),
                 action=B("Dòng nước nóng rót xuống, cánh hoa bung nở và xoay tròn.", "Hot water pours in and the petals bloom open and swirl."),
                 physics=B("dòng nước nóng cuộn bọt khí li ti, cánh hoa ngậm nước nở dần theo dòng đối lưu", "the hot stream entrains tiny air bubbles and petals unfurl as they hydrate in the convection current"),
                 light=L("Đèn ngược sáng ấm phía sau ly", "Warm backlight behind the cup", "set-back", "soft", 3200)),
            dict(role="macro", size="CU", lens_mm=100, aperture=2.8, motion="focus-pull",
                 reason=B("Kéo nét từ mép ly lên làn khói để dẫn mắt theo hơi nóng.", "Rack focus from the cup rim up into the steam to lead the eye with the heat."),
                 duration=3.0, capture_fps=60, focus=B("làn khói thảo mộc ngay trên mặt trà", "the herbal steam just above the tea surface"),
                 setting=B("Mặt trà hổ phách trên nền đen tuyền.", "The amber tea surface against pure black."),
                 action=B("Khói thảo mộc bốc lên, xoắn thành những lọn mềm.", "Herbal steam rises and twists into soft curls."),
                 physics=B("dòng hơi chuyển từ chảy tầng sang xoáy rối, lọn khói tách lớp dưới ánh ngược sáng", "the vapour transitions from laminar to turbulent flow, curls separating in the backlight"),
                 light=L("Đèn ngược sáng cứng phía sau, nền đen", "Hard backlight behind, black background", "set-back", "hard", 3400)),
            dict(role="macro", size="ECU", lens_mm=100, aperture=2.8, motion="locked",
                 reason=B("", ""), duration=2.0, capture_fps=120, focus=B("vệt màu trà đang lan", "the spreading plumes of tea colour"),
                 setting=B("Ly nước trong vừa thả lát gừng và hoa cúc, nền sáng ấm.", "A clear cup with ginger and chrysanthemum just dropped in, warm bright background."),
                 action=B("Màu trà hổ phách loang từ thảo mộc thành từng dải xuống đáy ly.", "Amber colour bleeds from the herbs in ribbons down to the bottom of the cup."),
                 physics=B("tinh chất khuếch tán thành dải màu đặc hơn nước, chìm và cuộn theo dòng đối lưu nhiệt", "the extract diffuses in plumes denser than water, sinking and rolling with thermal convection"),
                 light=L("Tấm tản sáng phía sau ly", "Diffusion panel behind the cup", "set-back", "soft", 4000)),
        ],
        "hero": dict(duration=2.5, setting=B("Bao bì thật theo ảnh SKU_REF đặt cạnh ly trà đang bốc khói trên bàn gỗ.", "The real packaging from SKU_REF stands beside a steaming cup on the wooden table."),
                     action=B("Làn khói trà bay ngang qua phía trước nhãn, nắng sớm chiếu nghiêng.", "Tea steam drifts across in front of the label under slanted morning sun.")),
    },
    "softgel-capsule": {
        "material": B("Viên nang mềm vàng hổ phách trơn, không in chữ, dầu bên trong trong suốt", "Plain amber softgels with no printing, clear oil inside"),
        "shots": [
            dict(role="establishing", size="WS", lens_mm=35, aperture=4.0, motion="probe-slide",
                 reason=B("Trượt ngang để mở dải viên nang rải trên phiến đá ướt.", "Slide laterally to reveal softgels scattered across wet slate."),
                 duration=3.5, capture_fps=24, focus=B("cụm viên nang ở trung tâm", "the central cluster of softgels"),
                 setting=B("Phiến đá đen ướt lấm tấm giọt nước, viên nang mềm rải tự nhiên.", "Wet black slate dotted with water beads, softgels scattered naturally."),
                 action=B("Ánh sáng lướt qua, từng viên nang lóe sáng hổ phách.", "Light sweeps across and each softgel glows amber in turn."),
                 physics=B("ánh sáng xuyên qua lớp vỏ gelatin, phát sáng từ bên trong", "light passes through the gelatin shell and glows from within"),
                 light=L("Đèn ngược sáng thấp phía sau", "Low backlight from behind", "set-back", "soft", 4800)),
            dict(role="macro", size="ECU", lens_mm=100, aperture=2.8, motion="locked",
                 reason=B("", ""), duration=1.5, capture_fps=500, focus=B("viên nang lúc chạm mặt nước", "the softgel at the moment it meets the water"),
                 setting=B("Bể nước trong suốt, nền xanh lam đậm.", "A clear water tank against a deep blue background."),
                 action=B("Một viên nang rơi xuống nước, kéo theo vệt bọt khí.", "A softgel drops into the water trailing a stream of air bubbles."),
                 physics=B("khoang khí bị kéo theo rồi vỡ thành chuỗi bọt nhỏ bám quanh vỏ viên", "an air cavity is dragged down then breaks into a chain of small bubbles clinging to the shell"),
                 light=L("Đèn ngược sáng xuyên qua bể nước", "Backlight through the tank", "set-back", "hard", 6000)),
            dict(role="macro", size="CU", lens_mm=100, aperture=2.8, motion="probe-slide",
                 reason=B("Bám theo viên nang đang lăn cho tới khi nó dừng.", "Follow the rolling softgel until it settles."),
                 duration=3.0, capture_fps=120, focus=B("điểm phản chiếu trên vỏ viên nang", "the specular highlight on the softgel shell"),
                 setting=B("Mặt kính đen bóng phản chiếu.", "A glossy black reflective glass surface."),
                 action=B("Viên nang lăn chậm rồi dừng, điểm sáng bò dọc vỏ viên.", "The softgel rolls slowly then settles as a highlight crawls along its shell."),
                 physics=B("quán tính giảm dần, viên nang lắc nhẹ trước khi đứng yên, phản chiếu đối xứng trên mặt kính", "momentum fades, the softgel rocks slightly before resting, mirrored on the glass"),
                 light=L("Tấm tản sáng dài phía trên", "Long diffusion panel overhead", "overhead", "soft", 5000)),
            dict(role="macro", size="ECU", lens_mm=100, aperture=2.8, motion="focus-pull",
                 reason=B("Kéo nét từ bề mặt vỏ vào lớp dầu bên trong.", "Rack focus from the shell surface into the oil inside."),
                 duration=2.0, capture_fps=60, focus=B("lớp dầu trong lòng viên nang", "the oil within the softgel"),
                 setting=B("Một viên nang đứng trước nguồn sáng, nền mờ ấm.", "A single softgel in front of a light source, warm soft background."),
                 action=B("Ánh sáng xuyên qua viên nang, vân sáng khúc xạ chuyển động trong lớp dầu.", "Light passes through the softgel and refracted patterns move within the oil."),
                 physics=B("vỏ cong hoạt động như thấu kính, hội tụ vân sáng caustic lên mặt phẳng phía sau", "the curved shell acts as a lens, focusing caustic patterns onto the surface behind"),
                 light=L("Đèn điểm ngược sáng phía sau", "Point backlight behind", "set-back", "hard", 4500)),
        ],
        "hero": dict(duration=2.5, setting=B("Bao bì thật theo ảnh SKU_REF trên phiến đá ướt, vài viên nang trơn phía trước.", "The real packaging from SKU_REF on wet slate with a few plain softgels in front."),
                     action=B("Ánh sáng ngược lướt qua các viên nang rồi dừng lại trên nhãn.", "Backlight sweeps across the softgels and settles on the label.")),
    },
    "crispy-chicken": {
        "material": B("Gà rán lớp vỏ bột vàng giòn, dầu nóng và hơi nước", "Golden crispy fried chicken, hot oil and steam"),
        "shots": [
            dict(role="establishing", size="WS", lens_mm=35, aperture=4.0, motion="dolly-in",
                 reason=B("Tiến vào giá lưới khi hơi nóng bốc lên từ mẻ gà vừa ra lò.", "Push in to the wire rack as heat rises from the fresh batch."),
                 duration=3.5, capture_fps=24, focus=B("mẻ gà trên giá lưới", "the batch on the wire rack"),
                 setting=B("Bếp ấm ánh vàng, những miếng gà vừa rán đặt trên giá lưới thép.", "A warm amber-lit kitchen, freshly fried chicken resting on a steel wire rack."),
                 action=B("Hơi nóng bốc lên, dầu óng ánh trên lớp vỏ.", "Heat shimmers upward and oil glistens on the crust."),
                 physics=B("không khí nóng làm hậu cảnh gợn sóng nhẹ", "rising hot air makes the background shimmer slightly"),
                 light=L("Đèn bếp ấm phía trên bên phải", "Warm kitchen key from upper right", "set-right", "soft", 3200)),
            dict(role="macro", size="ECU", lens_mm=100, aperture=2.8, motion="locked",
                 reason=B("", ""), duration=1.5, capture_fps=240, focus=B("lớp vỏ lúc rời mặt dầu", "the crust as it leaves the oil"),
                 setting=B("Chảo dầu nóng 175°C sủi bọt, nền tối.", "A pan of 175°C oil bubbling against a dark background."),
                 action=B("Miếng gà được nhấc khỏi dầu, dầu chảy thành màng rồi nhỏ giọt.", "A piece is lifted out of the oil, oil sheeting off then dripping."),
                 physics=B("bọt hơi nước sôi lăn tăn quanh lớp vỏ, dầu tách thành giọt dưới trọng lực", "steam bubbles fizz around the crust and oil breaks into drops under gravity"),
                 light=L("Đèn ngược sáng ấm phía sau chảo", "Warm backlight behind the pan", "set-back", "hard", 3000)),
            dict(role="macro", size="CU", lens_mm=100, aperture=2.8, motion="locked",
                 reason=B("", ""), duration=3.0, capture_fps=500, focus=B("đường gãy của lớp vỏ", "the fracture line of the crust"),
                 setting=B("Hai bàn tay cầm miếng gà trên nền gỗ mờ.", "Two hands hold a piece over a softly blurred wooden background."),
                 action=B("Miếng gà được bẻ đôi, vụn vỏ giòn bắn ra và thịt trắng mọng lộ ra.", "The piece is torn in half, crisp crumbs burst out and juicy white meat is revealed."),
                 physics=B("lớp vỏ giòn nứt gãy giòn tan, vụn bay theo quỹ đạo parabol rồi rơi", "the brittle crust fractures and crumbs fly on parabolic arcs before falling"),
                 light=L("Đèn chính ấm bên phải, viền sáng phía sau", "Warm key from set right, rim behind", "set-right", "soft", 3400)),
            dict(role="macro", size="ECU", lens_mm=100, aperture=2.8, motion="focus-pull",
                 reason=B("Kéo nét từ thớ thịt lên làn hơi nước.", "Rack focus from the meat fibres up into the steam."),
                 duration=2.0, capture_fps=60, focus=B("làn hơi bốc lên từ thớ thịt", "the steam rising from the meat fibres"),
                 setting=B("Nửa miếng gà vừa bẻ, nền đen.", "A freshly torn half against black."),
                 action=B("Hơi nước bốc lên từ thớ thịt mọng nước.", "Steam rises from the juicy meat fibres."),
                 physics=B("hơi nóng bốc thành lọn mềm, ánh sáng ngược làm lộ từng sợi khói", "heat lifts in soft curls and the backlight reveals each wisp"),
                 light=L("Đèn ngược sáng cứng phía sau", "Hard backlight behind", "set-back", "hard", 3200)),
        ],
        "hero": dict(duration=2.5, setting=B("Bao bì thật theo ảnh SKU_REF đặt cạnh khay gà rán vàng giòn.", "The real packaging from SKU_REF stands beside a tray of golden fried chicken."),
                     action=B("Hơi nóng bốc lên từ khay gà, ánh sáng ấm lướt qua nhãn.", "Heat rises from the tray as warm light sweeps across the label.")),
    },
    "birds-nest": {
        "material": B("Tổ yến sạch sợi trắng ngà, nước và đường phèn", "Cleaned ivory edible bird's nest strands, water and rock sugar"),
        "shots": [
            dict(role="establishing", size="WS", lens_mm=35, aperture=4.0, motion="crane-down",
                 reason=B("Hạ cần từ ô cửa sáng xuống đĩa sứ để đặt tổ yến vào không gian.", "Crane down from the bright window to the porcelain plate to place the nests in the space."),
                 duration=3.5, capture_fps=24, focus=B("những tổ yến trên đĩa sứ", "the nests on the porcelain plate"),
                 setting=B("Gian bếp sáng ấm, đĩa sứ trắng đặt các tổ yến khô cạnh bát nước trong.", "A warm bright kitchen, dried nests on a white porcelain plate beside a bowl of clear water."),
                 action=B("Nắng chiếu xiên làm sợi yến ánh lên màu ngà.", "Slanted sun makes the strands glow ivory."),
                 physics=B("ánh sáng xuyên mờ qua các sợi yến mảnh", "light passes softly through the thin strands"),
                 light=L("Nắng qua cửa sổ phía trái", "Sun through the window at set left", "set-left", "soft", 4500)),
            dict(role="macro", size="ECU", lens_mm=100, aperture=2.8, motion="locked",
                 reason=B("", ""), duration=2.5, capture_fps=0.5, focus=B("bó sợi yến đang ngậm nước", "the strand bundle as it hydrates"),
                 setting=B("Sợi yến khô ngâm trong bát nước trong, nền sáng tản.", "Dried strands soaking in clear water against a diffused bright background."),
                 action=B("Sợi yến ngậm nước, nở bung và trở nên trong mờ.", "The strands absorb water, swell apart and turn translucent."),
                 physics=B("sợi yến hút nước nở dần, tách lớp thành mạng sợi trong như thạch", "the strands hydrate and swell, loosening into a jelly-clear web of fibres"),
                 light=L("Tấm tản sáng phía sau bát", "Diffusion panel behind the bowl", "set-back", "soft", 5000)),
            dict(role="macro", size="CU", lens_mm=100, aperture=2.8, motion="probe-slide",
                 reason=B("Trượt lên theo sợi yến đang được nhấc khỏi mặt nước.", "Slide upward with the strands as they are lifted from the water."),
                 duration=1.5, capture_fps=120, focus=B("sợi yến trên thìa sứ", "the strands on the porcelain spoon"),
                 setting=B("Thìa sứ trắng trên bát yến chưng, nền mờ ấm.", "A white porcelain spoon over a bowl of stewed nest, warm blurred background."),
                 action=B("Thìa sứ nhấc sợi yến lên, giọt nước sánh nhỏ xuống.", "The porcelain spoon lifts the strands as glossy drops fall back down."),
                 physics=B("sợi yến dai mềm kéo giãn nhẹ, giọt nước đường phèn sánh rơi thành chuỗi", "the soft, springy strands stretch slightly and syrupy drops fall in a chain"),
                 light=L("Đèn chính mềm phía trái, viền ngược sáng", "Soft key from set left with a backlight rim", "set-left", "soft", 4200)),
            dict(role="macro", size="ECU", lens_mm=100, aperture=2.8, motion="focus-pull",
                 reason=B("Kéo nét từ mặt bát yến lên làn hơi ấm.", "Rack focus from the nest soup surface up into the warm steam."),
                 duration=2.0, capture_fps=60, focus=B("làn hơi trên bát yến chưng", "the steam above the stewed nest"),
                 setting=B("Bát yến chưng đường phèn trên nền tối ấm.", "A bowl of nest stewed with rock sugar against a warm dark background."),
                 action=B("Hơi ấm bốc lên mềm mại từ bát yến.", "Warm steam drifts gently up from the bowl."),
                 physics=B("hơi nước bốc chậm thành lọn mỏng, phản chiếu sợi yến lấp lánh dưới mặt nước", "vapour lifts slowly in thin curls over strands glinting beneath the surface"),
                 light=L("Đèn ngược sáng ấm phía sau", "Warm backlight behind", "set-back", "hard", 3600)),
        ],
        "hero": dict(duration=3.0, setting=B("Bao bì thật theo ảnh SKU_REF đặt cạnh bát yến chưng trên khay gỗ.", "The real packaging from SKU_REF stands beside a bowl of stewed nest on a wooden tray."),
                     action=B("Hơi ấm từ bát yến bay ngang phía trước nhãn, nắng chiếu xiên.", "Warm steam drifts across in front of the label under slanted sun.")),
    },
    "silk-fabric": {
        "material": B("Lụa tơ tằm trắng ngà, bề mặt óng ánh dị hướng", "Ivory mulberry silk with an anisotropic sheen"),
        "shots": [
            dict(role="establishing", size="WS", lens_mm=35, aperture=4.0, motion="dolly-in",
                 reason=B("Tiến chậm khi tấm lụa bắt đầu phồng lên trong gió.", "Ease in as the silk drape begins to billow in the breeze."),
                 duration=3.5, capture_fps=24, focus=B("tấm lụa treo giữa trường quay", "the silk drape hanging mid-studio"),
                 setting=B("Trường quay sáng, một tấm lụa ngà dài treo từ xà cao.", "A bright studio with a long ivory silk drape hanging from a high beam."),
                 action=B("Gió nhẹ thổi, tấm lụa phồng và uốn lượn.", "A light breeze blows and the drape billows and flows."),
                 physics=B("tấm lụa nhẹ đón gió tạo sóng chạy dọc chiều dài", "the light silk catches the air and waves travel down its length"),
                 light=L("Đèn chính mềm lớn phía phải", "Large soft key from set right", "set-right", "soft", 5000)),
            dict(role="macro", size="ECU", lens_mm=100, aperture=2.8, motion="probe-slide",
                 reason=B("Trượt theo con sóng chạy ngang mặt lụa.", "Slide with the wave crossing the silk surface."),
                 duration=1.5, capture_fps=240, focus=B("đỉnh sóng trên mặt lụa", "the wave crest on the silk"),
                 setting=B("Mặt lụa trải phẳng, nền mờ ngà.", "A flat silk surface fading into ivory blur."),
                 action=B("Một con sóng gợn chạy ngang qua mặt lụa.", "A ripple wave runs across the silk."),
                 physics=B("luồng khí đẩy sóng lan truyền, ánh óng ánh dị hướng chạy theo từng nếp", "airflow drives a travelling wave and the anisotropic sheen runs along each fold"),
                 light=L("Đèn đọc nét nghiêng thấp phía trái", "Low raking light from set left", "set-left", "hard", 5200)),
            dict(role="macro", size="ECU", lens_mm=100, aperture=2.8, motion="focus-pull",
                 reason=B("Kéo nét từ nếp gấp vào thớ dệt.", "Rack focus from the fold into the weave."),
                 duration=2.0, capture_fps=60, focus=B("thớ dệt sợi tơ", "the silk weave threads"),
                 setting=B("Nếp gấp lụa cận sát, nền tối mềm.", "A tight silk fold against a soft dark background."),
                 action=B("Ánh sáng lướt qua thớ dệt, từng sợi tơ ánh lên.", "Light glides across the weave and each filament gleams."),
                 physics=B("sợi tơ tiết diện tam giác phản xạ ánh sáng như lăng kính nhỏ", "triangular-section silk filaments reflect light like tiny prisms"),
                 light=L("Đèn điểm di chuyển chậm phía phải", "Slowly moving point light from set right", "set-right", "hard", 5000)),
            dict(role="macro", size="CU", lens_mm=100, aperture=2.8, motion="locked",
                 reason=B("", ""), duration=3.0, capture_fps=120, focus=B("mép lụa lúc chạm mặt phẳng", "the silk edge as it lands"),
                 setting=B("Mặt gỗ sáng, tấm lụa buông từ trên xuống.", "A pale wooden surface with silk falling from above."),
                 action=B("Tấm lụa rơi chậm, xếp thành nếp mềm rồi nằm yên.", "The silk falls slowly, folds softly and comes to rest."),
                 physics=B("lực cản không khí làm lụa rơi bồng bềnh, nếp gấp lan tỏa khi chạm mặt", "air drag makes the silk float down and folds cascade outward on contact"),
                 light=L("Tấm tản sáng phía trên", "Diffusion overhead", "overhead", "soft", 5000)),
        ],
        "hero": dict(duration=2.5, setting=B("Bao bì thật theo ảnh SKU_REF đặt trên lớp lụa ngà xếp nếp.", "The real packaging from SKU_REF rests on folded ivory silk."),
                     action=B("Lụa trượt nhẹ quanh bao bì, ánh óng chạy qua nhãn.", "The silk slides gently around the packaging as the sheen passes over the label.")),
    },
    "powder-dissolve": {
        "material": B("Bột mịn màu kem tan trong nước trong", "Fine cream-coloured powder dissolving in clear water"),
        "shots": [
            dict(role="establishing", size="WS", lens_mm=35, aperture=4.0, motion="probe-slide",
                 reason=B("Trượt ngang mở mặt bếp sáng với ly nước trong ở trung tâm.", "Slide laterally to reveal the bright counter with a clear glass of water at centre."),
                 duration=3.5, capture_fps=24, focus=B("ly nước trong", "the clear glass of water"),
                 setting=B("Mặt bếp đá sáng buổi sáng, ly thủy tinh nước trong và đĩa bột mịn bên cạnh.", "A bright stone counter in the morning, a clear glass of water and a small dish of fine powder beside it."),
                 action=B("Nắng chiếu qua ly nước, vân sáng in lên mặt đá.", "Sun passes through the glass casting light patterns on the stone."),
                 physics=B("ly nước hội tụ ánh sáng thành vân caustic trên mặt đá", "the water glass focuses light into caustics on the stone"),
                 light=L("Nắng qua cửa sổ phía trái", "Sun through the window at set left", "set-left", "hard", 5000)),
            dict(role="macro", size="ECU", lens_mm=100, aperture=2.8, motion="locked",
                 reason=B("", ""), duration=1.5, capture_fps=240, focus=B("điểm dòng bột chạm mặt nước", "where the powder stream meets the water"),
                 setting=B("Mặt nước trong ly ở tầm ống kính, nền trắng tản.", "The water surface at lens height against diffused white."),
                 action=B("Dòng bột mịn rơi xuống mặt nước rồi chìm thành mây.", "A fine powder stream falls onto the water and sinks into clouds."),
                 physics=B("hạt bột thấm ướt, phá sức căng bề mặt rồi chìm thành chùm mây cuộn", "particles wet through, break the surface tension and sink in rolling plumes"),
                 light=L("Tấm tản sáng phía sau ly", "Diffusion panel behind the glass", "set-back", "soft", 5600)),
            dict(role="macro", size="CU", lens_mm=100, aperture=2.8, motion="locked",
                 reason=B("", ""), duration=2.0, capture_fps=120, focus=B("tâm xoáy nước", "the centre of the vortex"),
                 setting=B("Ly nước đục mây bột, đũa thủy tinh khuấy, nền trắng.", "A glass clouded with powder, a glass rod stirring, white background."),
                 action=B("Đũa thủy tinh khuấy, mây bột cuộn thành xoáy và tan dần.", "The glass rod stirs and the powder cloud spirals into a vortex and dissolves."),
                 physics=B("xoáy nước kéo mây bột thành dải xoắn ốc, hạt tan dần làm nước trong trở lại", "the vortex stretches the cloud into spiral ribbons and dissolving particles let the water clear"),
                 light=L("Tấm tản sáng phía sau, đèn viền phải", "Diffusion behind, rim from set right", "set-back", "soft", 5600)),
            dict(role="macro", size="ECU", lens_mm=100, aperture=2.8, motion="focus-pull",
                 reason=B("Kéo nét từ thành ly vào lòng nước đang trong dần.", "Rack focus from the glass wall into the clearing water."),
                 duration=3.0, capture_fps=4, focus=B("lòng nước đang trong dần", "the clearing water"),
                 setting=B("Ly nước sau khi khuấy, nền sáng tản.", "The stirred glass against a diffused bright background."),
                 action=B("Nước chuyển từ đục mờ sang trong veo.", "The water turns from cloudy to crystal clear."),
                 physics=B("hạt bột tan hoàn toàn, độ đục giảm dần đều cho tới khi trong suốt", "particles fully dissolve and turbidity fades evenly to full clarity"),
                 light=L("Tấm tản sáng phía sau", "Diffusion behind", "set-back", "soft", 5600)),
        ],
        "hero": dict(duration=2.5, setting=B("Bao bì thật theo ảnh SKU_REF đặt cạnh ly nước vừa tan bột trên mặt đá.", "The real packaging from SKU_REF stands beside the freshly dissolved glass on the stone counter."),
                     action=B("Vân sáng từ ly nước lay động trên mặt đá cạnh bao bì.", "Caustic light from the glass dances on the stone beside the packaging.")),
    },
}
NEGATIVE = B(
    "không chữ tự sinh, không bao bì, hộp, chai, lọ, nhãn hay logo tự sinh, không méo hình, không nhấp nháy khung hình",
    "no generated text, no generated packaging, boxes, bottles, jars, labels or logos, no warping, no frame flicker",
)
NEGATIVE_HERO = B(
    "không thêm chữ ngoài ảnh SKU_REF, không đổi màu, hình dáng hay số lượng bao bì, không méo hình, không nhấp nháy khung hình",
    "no text beyond the SKU_REF image, no change to packaging colour, shape or count, no warping, no frame flicker",
)


def normalize(text):
    text = unicodedata.normalize("NFKC", text.casefold())
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Cf")
    return " ".join(re.findall(r"[^\W_]+", text))


def packaging_hits(text):
    return sorted({m.group(0) for m in PACKAGING.finditer(normalize(text))})


def sku_gate(value):
    """Return gate dict. Packaging is allowed only for an existing, signature-valid local image."""
    if value is None or not str(value).strip():
        return {"status": "absent", "path": None, "reason": "Không truyền --sku-ref: chỉ quay chất liệu thuần khiết.", "packaging_allowed": False}
    path = Path(value).expanduser().resolve()
    suffix = path.suffix.lower()
    if suffix not in IMAGE_SUFFIXES:
        return {"status": "rejected", "path": str(path), "reason": "SKU_REF phải là PNG, JPEG hoặc WebP.", "packaging_allowed": False}
    if not path.is_file():
        return {"status": "rejected", "path": str(path), "reason": "Không tìm thấy tệp SKU_REF.", "packaging_allowed": False}
    data = path.read_bytes()
    ok = {
        ".png": data.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR") and data.endswith(b"IEND\xaeB`\x82"),
        ".jpg": data.startswith(b"\xff\xd8\xff") and data.endswith(b"\xff\xd9"),
        ".webp": len(data) >= 20 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"
        and int.from_bytes(data[4:8], "little") + 8 == len(data) and data[12:16] in (b"VP8 ", b"VP8L", b"VP8X"),
    }[".jpg" if suffix == ".jpeg" else suffix]
    if not ok:
        return {"status": "rejected", "path": str(path), "reason": "Chữ ký tệp ảnh SKU_REF không hợp lệ.", "packaging_allowed": False}
    return {"status": "accepted", "path": str(path), "reason": "SKU_REF hợp lệ: cho phép một cú Hero có bao bì thật, bắt buộc đính kèm ảnh.", "packaging_allowed": True}


def capture_line(fps, deliver):
    if fps > deliver:
        factor = round(fps / deliver, 2)
        return (f"Quay tốc độ cao {fps:g} khung/giây, phát {deliver} khung/giây (chậm {factor:g}×)",
                f"Shot at {fps:g} fps high-speed, played back at {deliver} fps ({factor:g}× slow motion)")
    if fps < deliver:
        factor = round(deliver / fps, 2)
        return (f"Quay tua nhanh {fps:g} khung/giây, phát {deliver} khung/giây (nhanh {factor:g}×)",
                f"Time-lapse captured at {fps:g} fps, played back at {deliver} fps ({factor:g}× faster)")
    return (f"Quay tốc độ thực {deliver} khung/giây", f"Real-time capture at {deliver} fps")


def compose(shot, aspect, lang, engine, deliver, material, gate_line):
    i = 0 if lang == "vi" else 1
    size = SIZES[shot["size"]][i]
    if shot["lens_mm"] == 100:
        lens = (f"Ống kính 100mm Macro f/{shot['aperture']:g}, phóng đại gần 1:1, mặt phẳng nét mỏng vài milimét đặt đúng vào {shot['focus']['vi']}",
                f"100mm macro lens at f/{shot['aperture']:g}, near 1:1 magnification, a focus plane only millimetres deep placed exactly on {shot['focus']['en']}")[i]
    else:
        lens = (f"Ống kính {shot['lens_mm']}mm f/{shot['aperture']:g}, nét đặt vào {shot['focus']['vi']}",
                f"{shot['lens_mm']}mm lens at f/{shot['aperture']:g}, focus on {shot['focus']['en']}")[i]
    move = MOVES[shot["motion"]][i]
    reason = shot["reason"][lang]
    light = shot["light"]
    light_text = (f"Ánh sáng: {light['source']['vi']} {LIGHT_DIRECTIONS[light['direction']][0]}, chất sáng {QUALITIES[light['quality']][0]}, {light['kelvin']}K",
                  f"Lighting: {light['source']['en']} {LIGHT_DIRECTIONS[light['direction']][1]}, {QUALITIES[light['quality']][1]} light, {light['kelvin']}K")[i]
    physics_label = ("Vật lý", "Physics")[i]
    parts = [
        ("Quảng cáo Macro điện ảnh V12", "V12 cinematic commercial macro")[i] + f" · {aspect} · {size}.",
        lens + ".",
        move + (f": {reason}" if reason else "") + ".",
        ("Chất liệu", "Material")[i] + f": {material[lang]}.",
        shot["setting"][lang],
        shot["action"][lang],
        f"{physics_label}: {shot['physics'][lang]}.",
        capture_line(shot["capture_fps"], deliver)[i] + ".",
        light_text + ".",
        FRAMES[aspect]["note"][i],
        gate_line[lang],
        ENGINES[engine][i],
    ]
    return " ".join(p.strip() for p in parts if p and p.strip())


def generate_seconds(duration):
    return int(min(8, max(3, math.ceil(duration))))


def wave_pacing_ok(durations, limit=3):
    run = 1
    for a, b in zip(durations, durations[1:]):
        run = run + 1 if a == b else 1
        if run > limit:
            return False
    return True


def build(product_type, sku_ref=None, aspect="both", engine="veo-flow", deliver_fps=24):
    if product_type not in SPECS:
        raise ValueError(f"--product-type: chọn {' / '.join(PRODUCT_TYPES)}")
    spec = SPECS[product_type]
    gate = sku_gate(sku_ref)
    aspects = ["9:16", "16:9"] if aspect == "both" else [aspect]
    material_gate = B("Chỉ quay chất liệu và nguyên liệu thuần khiết lấp đầy khung hình.", "Only pure raw materials and textures fill the frame.")
    hero_gate = B("Đính kèm ảnh SKU_REF thật vào chính lượt tạo này; tái hiện đúng hình dáng, màu, số lượng và chữ nhãn theo ảnh, không thêm chữ.",
                  "Attach the real SKU_REF image to this exact generation; reproduce shape, colour, count and label text exactly from the image, adding no text.")

    raw_shots = [dict(s) for s in spec["shots"]]
    if gate["packaging_allowed"]:
        h = spec["hero"]
        raw_shots.append(dict(
            role="hero", size="CU", lens_mm=100, aperture=2.8, motion="dolly-in",
            reason=B("Tiến chậm để chốt nét lên nhãn thật ở cuối cú.", "Ease in to land focus on the real label at the end of the take."),
            duration=h["duration"], capture_fps=48, focus=B("mặt nhãn của bao bì thật", "the label face of the real packaging"),
            setting=h["setting"], action=h["action"],
            physics=B("chuyển động chất liệu chậm êm, bao bì đứng vững không biến dạng", "material motion stays slow and smooth while the packaging stays rigid and undistorted"),
            light=L("Đèn chính mềm lớn phía phải, viền ngược sáng", "Large soft key from set right with a backlight rim", "set-right", "soft", 5000),
        ))

    shots = []
    for n, s in enumerate(raw_shots, 1):
        is_hero = s["role"] == "hero"
        gate_line = hero_gate if is_hero else material_gate
        prompts = {a: {lang: compose(s, a, lang, engine, deliver_fps, spec["material"], gate_line) for lang in ("vi", "en")} for a in aspects}
        if not is_hero:
            hits = sorted({h for a in prompts for lang in prompts[a] for h in packaging_hits(prompts[a][lang])})
            if hits:
                raise RuntimeError(f"{product_type} S{n:02d}: prompt chất liệu lọt từ vựng bao bì {hits}")
        slow = round(s["capture_fps"] / deliver_fps, 3)
        shots.append({
            "id": f"S{n:02d}",
            "role": s["role"],
            "size": s["size"],
            "lens_mm": s["lens_mm"],
            "aperture": s["aperture"],
            "motion": s["motion"],
            "capture_fps": s["capture_fps"],
            "playback_fps": deliver_fps,
            "speed_factor": slow,
            "duration_seconds": s["duration"],
            "generate_seconds": generate_seconds(s["duration"]),
            "requires_sku_attachment": is_hero,
            "refs": {"SKU_REF": gate["path"]} if is_hero else {},
            "prompts": prompts,
            "negative": NEGATIVE_HERO if is_hero else NEGATIVE,
        })
    durations = [s["duration_seconds"] for s in shots]
    return {
        "version": VERSION,
        "product_type": product_type,
        "engine": engine,
        "material": spec["material"],
        "delivery_fps": deliver_fps,
        "sku_gate": gate,
        "frames": {a: {k: v for k, v in FRAMES[a].items() if k != "note"} for a in aspects},
        "shots": shots,
        "checks": {
            "wave_pacing_ok": wave_pacing_ok(durations),
            "macro_100mm_f2_8": [s["id"] for s in shots if s["lens_mm"] == 100 and s["aperture"] == 2.8],
            "packaging_shots": [s["id"] for s in shots if s["requires_sku_attachment"]],
            "negative_field_note": "Trường negative chỉ dùng cho ô negative prompt của công cụ; không ghép vào prompt chính.",
        },
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="V12 Macro Commercial Director — đại cảnh + cận cảnh 100mm Macro f/2.8 song ngữ.")
    parser.add_argument("--product-type", choices=PRODUCT_TYPES)
    parser.add_argument("--sku-ref", help="Ảnh PNG/JPEG/WebP thật của đúng SKU. Thiếu hoặc sai → chỉ quay chất liệu.")
    parser.add_argument("--aspect", choices=("both", "9:16", "16:9"), default="both")
    parser.add_argument("--engine", choices=tuple(ENGINES), default="veo-flow")
    parser.add_argument("--fps", type=int, choices=(24, 25, 30), default=24, help="Tốc độ khung hình bàn giao.")
    parser.add_argument("--out-json")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    if not args.product_type:
        parser.error("cần --product-type (hoặc --self-test)")
    if args.out_json and not Path(args.out_json).resolve().parent.is_dir():
        print(f"LỖI: thư mục cha của --out-json chưa tồn tại: {Path(args.out_json).resolve().parent}", file=sys.stderr)
        return 2
    try:
        manifest = build(args.product_type, args.sku_ref, args.aspect, args.engine, args.fps)
    except (ValueError, RuntimeError) as exc:
        print(f"LỖI: {exc}", file=sys.stderr)
        return 2
    if manifest["sku_gate"]["status"] == "rejected":
        print(f"CẢNH BÁO: {manifest['sku_gate']['reason']} Đã khóa về chế độ chỉ quay chất liệu.", file=sys.stderr)
    text = json.dumps(manifest, ensure_ascii=False, indent=2)
    if args.out_json:
        Path(args.out_json).write_text(text + "\n", encoding="utf-8")
        print(f"OK {len(manifest['shots'])} cú · SKU gate: {manifest['sku_gate']['status']} · {args.out_json}")
    else:
        print(text)
    return 0


PNG_1PX = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082"
)


class MacroDirectorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        cls.good = root / "sku.png"
        cls.good.write_bytes(PNG_1PX)
        cls.fake = root / "fake.png"
        cls.fake.write_bytes(b"not an image")
        cls.txt = root / "sku.txt"
        cls.txt.write_bytes(PNG_1PX)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_all_types_material_only_without_sku(self):
        for kind in PRODUCT_TYPES:
            m = build(kind)
            self.assertEqual(m["sku_gate"]["status"], "absent")
            self.assertFalse(m["checks"]["packaging_shots"], kind)
            for s in m["shots"]:
                self.assertFalse(s["requires_sku_attachment"])
                self.assertEqual(s["refs"], {})
                for a in s["prompts"]:
                    for lang in ("vi", "en"):
                        self.assertEqual(packaging_hits(s["prompts"][a][lang]), [], (kind, s["id"], a, lang))

    def test_establishing_and_macro_lens(self):
        for kind in PRODUCT_TYPES:
            m = build(kind)
            roles = [s["role"] for s in m["shots"]]
            self.assertEqual(roles[0], "establishing")
            self.assertIn(m["shots"][0]["size"], {"EWS", "WS"})
            self.assertGreaterEqual(len(m["checks"]["macro_100mm_f2_8"]), 3)
            macro = [s for s in m["shots"] if s["role"] == "macro"][0]
            self.assertIn("100mm Macro f/2.8", macro["prompts"]["9:16"]["vi"])
            self.assertIn("100mm macro lens at f/2.8", macro["prompts"]["9:16"]["en"])

    def test_physical_frame_rates(self):
        m = build("serum-drop")
        self.assertTrue(any(s["capture_fps"] >= 1000 and s["speed_factor"] > 40 for s in m["shots"]))
        self.assertIn("1000 khung/giây", m["shots"][1]["prompts"]["16:9"]["vi"])
        nest = build("birds-nest")
        self.assertTrue(any(s["capture_fps"] < 1 for s in nest["shots"]))
        self.assertIn("Time-lapse", " ".join(s["prompts"]["9:16"]["en"] for s in nest["shots"]))

    def test_valid_sku_adds_hero_with_attachment(self):
        for kind in PRODUCT_TYPES:
            m = build(kind, str(self.good))
            self.assertEqual(m["sku_gate"]["status"], "accepted")
            hero = m["shots"][-1]
            self.assertEqual(hero["role"], "hero")
            self.assertTrue(hero["requires_sku_attachment"])
            self.assertEqual(hero["refs"]["SKU_REF"], str(self.good.resolve()))
            self.assertEqual(m["checks"]["packaging_shots"], [hero["id"]])
            for s in m["shots"][:-1]:
                self.assertFalse(s["requires_sku_attachment"])

    def test_invalid_sku_falls_back_to_material(self):
        for bad in (self.fake, self.txt, Path(self.tmp.name) / "missing.png"):
            m = build("crispy-chicken", str(bad))
            self.assertEqual(m["sku_gate"]["status"], "rejected")
            self.assertFalse(m["checks"]["packaging_shots"])
            self.assertTrue(all(s["role"] != "hero" for s in m["shots"]))

    def test_aspect_split(self):
        m = build("silk-fabric", aspect="both")
        self.assertEqual(m["frames"]["9:16"]["out_dir"], ".")
        self.assertEqual(m["frames"]["16:9"]["out_dir"], "Ngang")
        self.assertEqual((m["frames"]["16:9"]["width"], m["frames"]["16:9"]["height"]), (1920, 1080))
        self.assertEqual(m["frames"]["9:16"]["overlay_safe_zone"]["interaction_column"]["max_x"], 884)
        for s in m["shots"]:
            self.assertNotEqual(s["prompts"]["9:16"]["en"], s["prompts"]["16:9"]["en"])
        only = build("silk-fabric", aspect="9:16")
        self.assertEqual(list(only["frames"]), ["9:16"])
        self.assertEqual(list(only["shots"][0]["prompts"]), ["9:16"])

    def test_wave_pacing(self):
        self.assertFalse(wave_pacing_ok([2, 2, 2, 2]))
        self.assertTrue(wave_pacing_ok([2, 2, 2, 3]))
        for kind in PRODUCT_TYPES:
            for ref in (None, str(self.good)):
                m = build(kind, ref)
                self.assertTrue(m["checks"]["wave_pacing_ok"], kind)
                self.assertEqual(len({s["duration_seconds"] for s in m["shots"][1:4]}), 3, kind)

    def test_scanner_catches_packaging(self):
        self.assertTrue(packaging_hits("A white box sits here"))
        self.assertTrue(packaging_hits("Một hộp sản phẩm trên bàn"))
        self.assertEqual(packaging_hits("Softbox backlight glides across the glass rod"), [])

    def test_engines_and_generate_seconds(self):
        for engine in ENGINES:
            m = build("powder-dissolve", engine=engine)
            self.assertIn(ENGINES[engine][1], m["shots"][0]["prompts"]["16:9"]["en"])
        self.assertEqual(generate_seconds(1.5), 3)
        self.assertEqual(generate_seconds(3.5), 4)

    def test_cli_writes_utf8_json(self):
        out = Path(self.tmp.name) / "out.json"
        code = subprocess.run([sys.executable, "-X", "utf8", __file__, "--product-type", "herbal-tea",
                               "--sku-ref", str(self.good), "--out-json", str(out)], capture_output=True).returncode
        self.assertEqual(code, 0)
        data = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(data["sku_gate"]["status"], "accepted")
        self.assertIn("Chất liệu", data["shots"][0]["prompts"]["9:16"]["vi"])
        bad = subprocess.run([sys.executable, "-X", "utf8", __file__, "--product-type", "herbal-tea",
                              "--out-json", str(Path(self.tmp.name) / "nope" / "x.json")], capture_output=True).returncode
        self.assertEqual(bad, 2)


def self_test():
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(MacroDirectorTests)
    result = unittest.TextTestRunner(stream=sys.stdout, verbosity=1).run(suite)
    if result.wasSuccessful():
        print(f"SELF_TEST_OK ({result.testsRun} ca)")
        return 0
    print("SELF_TEST_FAILED")
    return 1


if __name__ == "__main__":
    sys.exit(main())
