"""Compile bilingual Full Studio V10 shot plans into local prompt manifests."""

import argparse
import base64
import copy
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unicodedata
import unittest


sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SIZES = {
    "EWS": ("Đại toàn", "Extreme wide shot"), "WS": ("Toàn", "Wide shot"),
    "MLS": ("Trung toàn", "Medium long shot"), "MS": ("Trung", "Medium shot"),
    "MCU": ("Trung cận", "Medium close-up"), "CU": ("Cận", "Close-up"),
    "ECU": ("Đặc tả", "Extreme close-up"),
}
LENSES = {
    24: ("giữ nhiều không gian và phối cảnh rõ", "hold more space and clear perspective"),
    35: ("giữ chủ thể trong bối cảnh", "keep the subject grounded in the setting"),
    50: ("cân bằng chủ thể và chiều sâu", "balance subject scale and depth"),
    85: ("cô lập điểm nhìn, giữ nét ở chi tiết chính", "isolate the subject and hold focus on the key detail"),
}
MOVES = {
    "locked": ("Máy cố định", "Locked-off camera"), "pan": ("Lia ngang", "Pan"),
    "tilt": ("Ngẩng/cúi máy", "Tilt"), "dolly-in": ("Dolly tiến", "Dolly in"),
    "dolly-out": ("Dolly lùi", "Dolly out"), "truck": ("Trượt ngang", "Truck laterally"),
    "track": ("Bám chủ thể", "Track the subject"), "arc": ("Chạy cung", "Arc move"),
    "crane": ("Nâng/hạ cần", "Crane move"), "handheld": ("Máy cầm tay có kiểm soát", "Controlled handheld"),
}
CROSSING_MOVES = {"arc", "truck", "track", "crane", "handheld", "dolly-in", "dolly-out"}
LIGHT_DIRECTIONS = {
    "set-left": ("từ bên trái sơ đồ bối cảnh", "from set left"),
    "set-right": ("từ bên phải sơ đồ bối cảnh", "from set right"),
    "set-front": ("từ phía trước bối cảnh", "from the front of the set"),
    "set-back": ("từ phía sau bối cảnh", "from the back of the set"),
    "overhead": ("từ trên xuống", "from overhead"),
}
LIGHT_QUALITIES = {"soft": ("ánh sáng mềm", "soft light"), "hard": ("ánh sáng cứng", "hard light")}
DIRECTIONS = {"ltr": ("trái → phải", "left to right"), "rtl": ("phải → trái", "right to left")}
ENGINE_NOTES = {
    "sora": (
        "Một cú máy liền. Chia hành động thành nhịp thấy được trong thời lượng dựng.",
        "One continuous take. Stage the action in visible beats within the edit duration.",
    ),
    "veo-flow": (
        "Giữ mốc không gian qua đầu và cuối cú máy. Ảnh tham chiếu đã gắn quyết định nhận diện.",
        "Hold spatial anchors through the take. Attached references govern visual identity.",
    ),
    "gemini-pro": (
        "Ưu tiên một hành động quan sát được và một đường máy rõ ràng trong cùng cú máy.",
        "Show one observable subject action and one clear camera path in a single take.",
    ),
}
FRAMES = {
    "9:16": (
        1080, 1920, ".",
        "Dựng khung dọc riêng, xếp chiều sâu theo trục dọc, giữ mặt và thao tác chính trong vùng trung tâm.",
        "Compose a dedicated vertical frame, stack depth and keep the face and key action near the center.",
    ),
    "16:9": (
        1920, 1080, "Ngang",
        "Dựng khung ngang riêng, tận dụng khoảng thở ngang, giữ địa hình và hướng nhìn trong khung.",
        "Compose a dedicated horizontal frame, use lateral breathing room and retain geography and eyelines.",
    ),
}
VERTICAL_OVERLAY_SAFE_ZONE = {
    "min_x": 54,
    "max_x": 1024,
    "min_y": 248,
    "max_y": 1548,
    "interaction_column": {"min_y": 860, "max_y": 1548, "max_x": 884},
}
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*\Z")
PACKAGING = re.compile(
    r"\b(?:sku(?: ref)?|products?|packag(?:ing|es?)|boxes?|box|cartons?|bottles?|"
    r"jars?|vials?|sachets?|pouches?|tubes?|containers?|wrappers?|blisters?|"
    r"cans?|canisters?|labels?|logos?|packshots?|pack shots?|unbranded|unlabell?ed|"
    r"white rectangles?|white cuboids?|display packs?|retail packs?|"
    r"hộp|hop|chai|lọ|lo dung|lo thuy tinh|bình|binh|hũ|hu|tuýp|típ kem|tuyp|lon|"
    r"bao bì|bao bi|gói bột|goi bot|gói nhỏ|goi nho|sản phẩm|san pham|"
    r"nhãn mác|nhan mac|tem nhãn|tem nhan|túi đựng|tui dung|vỉ thuốc|vi thuoc|"
    r"khối chữ nhật trắng|khoi chu nhat trang)\b"
)


def fields(value, allowed, where):
    if not isinstance(value, dict):
        raise ValueError(f"{where}: cần một JSON object")
    unknown = value.keys() - set(allowed.split())
    if unknown:
        raise ValueError(f"{where}: trường không hợp lệ {', '.join(sorted(unknown))}")
    return value


def choice(value, options, where):
    if not isinstance(value, str) or value not in options:
        raise ValueError(f"{where}: chọn {' / '.join(options)}")
    return value


def identifier(value, where):
    if not isinstance(value, str) or not IDENTIFIER.fullmatch(value):
        raise ValueError(f"{where}: cần ID chỉ gồm chữ ASCII, số, _ hoặc -")
    return value


def bilingual(value, where, *, product=False):
    value = fields(value, "vi en", where)
    phrases = []
    for language in ("vi", "en"):
        phrase = value.get(language)
        if not isinstance(phrase, str) or not phrase.strip():
            raise ValueError(f"{where}.{language}: cần chuỗi khác rỗng")
        phrase = " ".join(phrase.split())
        if not product:
            normalized = unicodedata.normalize("NFKC", phrase.casefold())
            normalized = "".join(char for char in normalized if unicodedata.category(char) != "Cf")
            normalized = " ".join(re.findall(r"[^\W_]+", normalized))
            if PACKAGING.search(normalized):
                raise ValueError(f"{where}.{language}: chuyển chi tiết SKU sang product và gắn refs.SKU_REF")
        phrases.append(phrase)
    return tuple(phrases)


def image_reference(value, base, where):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{where}: cần đường dẫn tới ảnh cục bộ")
    path = (base / value).resolve()
    suffix = path.suffix.lower()
    if suffix not in {".png", ".jpg", ".jpeg", ".webp"} or not path.is_file():
        raise ValueError(f"{where}: cần tệp PNG, JPEG hoặc WebP hiện hữu")
    data = path.read_bytes()
    valid = {
        ".png": data.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR") and data.endswith(b"IEND\xaeB`\x82"),
        ".jpg": data.startswith(b"\xff\xd8\xff") and data.endswith(b"\xff\xd9"),
        ".webp": len(data) >= 20 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"
        and int.from_bytes(data[4:8], "little") + 8 == len(data) and data[12:16] in (b"VP8 ", b"VP8L", b"VP8X"),
    }
    if not valid[".jpg" if suffix == ".jpeg" else suffix]:
        raise ValueError(f"{where}: chữ ký tệp ảnh không hợp lệ")
    return str(path)


def read_axis(value, move, where):
    if value is None:
        return None
    axis = fields(value, "id side screen_direction cross_to", where)
    axis_id = identifier(axis.get("id"), f"{where}.id")
    side = choice(axis.get("side"), ("A", "B", "on-axis"), f"{where}.side")
    direction = axis.get("screen_direction")
    if direction is not None:
        choice(direction, DIRECTIONS, f"{where}.screen_direction")
        if side == "on-axis":
            raise ValueError(f"{where}: cú trên trục không khai báo hướng ngang")
    cross_to = axis.get("cross_to")
    if cross_to is not None:
        choice(cross_to, ("A", "B"), f"{where}.cross_to")
        if side in (cross_to, "on-axis") or move not in CROSSING_MOVES:
            raise ValueError(f"{where}: cú qua trục phải di chuyển máy từ A sang B hoặc B sang A")
    return {"id": axis_id, "side": side, "screen_direction": direction, "cross_to": cross_to}


def read_shot(raw, base, profile, index):
    where = f"shots[{index}]"
    raw = fields(raw, "id scene size lens_mm duration_seconds setting action motion lighting axis refs product framing continuity", where)
    shot_id = identifier(raw.get("id"), f"{where}.id")
    scene = identifier(raw.get("scene"), f"{where}.scene")
    size = choice(raw.get("size"), SIZES, f"{where}.size")
    lens = raw.get("lens_mm")
    if type(lens) is not int or lens not in LENSES:
        raise ValueError(f"{where}.lens_mm: chọn 24 / 35 / 50 / 85")
    duration = raw.get("duration_seconds")
    if type(duration) not in (int, float) or not 1 <= duration <= 15:
        raise ValueError(f"{where}.duration_seconds: thời lượng dựng phải từ 1 đến 15 giây")

    refs = raw.get("refs", {})
    if not isinstance(refs, dict):
        raise ValueError(f"{where}.refs: cần object ánh xạ tên tham chiếu → đường dẫn")
    has_product = "product" in raw
    if has_product != ("SKU_REF" in refs):
        raise ValueError(f"{where}: product và refs.SKU_REF phải có mặt cùng nhau")
    for ref_name in refs:
        identifier(ref_name, f"{where}.refs key")
        if ref_name.upper() == "SKU_REF" and ref_name != "SKU_REF":
            raise ValueError(f"{where}.refs: dùng đúng khóa SKU_REF")
    refs = {name: image_reference(path, base, f"{where}.refs.{name}") for name, path in refs.items()}
    product = bilingual(raw["product"], f"{where}.product", product=True) if has_product else None
    setting = bilingual(raw.get("setting"), f"{where}.setting")
    action = bilingual(raw.get("action"), f"{where}.action")

    motion = fields(raw.get("motion"), "type reason", f"{where}.motion")
    move = choice(motion.get("type"), MOVES, f"{where}.motion.type")
    reason = ("", "")
    if move != "locked" or "reason" in motion:
        reason = bilingual(motion.get("reason"), f"{where}.motion.reason")
    if "axis" not in raw:
        raise ValueError(f"{where}.axis: khai báo trục hoặc null cho cú không có hướng trục")
    axis = read_axis(raw["axis"], move, f"{where}.axis")

    light = fields(raw.get("lighting"), "source direction quality fill kelvin", f"{where}.lighting")
    source = bilingual(light.get("source"), f"{where}.lighting.source")
    direction = choice(light.get("direction"), LIGHT_DIRECTIONS, f"{where}.lighting.direction")
    quality = choice(light.get("quality"), LIGHT_QUALITIES, f"{where}.lighting.quality")
    fill = bilingual(light["fill"], f"{where}.lighting.fill") if "fill" in light else ("", "")
    kelvin = light.get("kelvin")
    if "kelvin" in light and (type(kelvin) is not int or kelvin <= 0):
        raise ValueError(f"{where}.lighting.kelvin: cần số nguyên dương")

    framing = fields(raw.get("framing", {}), "9:16 16:9", f"{where}.framing")
    framing = {ratio: bilingual(pair, f"{where}.framing.{ratio}") for ratio, pair in framing.items()}
    continuity = None
    if profile == "k4" or "continuity" in raw:
        continuity = fields(raw.get("continuity"), "start end", f"{where}.continuity")
        continuity = {key: bilingual(continuity.get(key), f"{where}.continuity.{key}") for key in ("start", "end")}
    return {
        "id": shot_id, "scene": scene, "size": size, "lens_mm": lens, "duration_seconds": duration,
        "setting": setting, "action": action, "move": move, "reason": reason, "axis": axis,
        "light": (source, direction, quality, fill, kelvin), "framing": framing,
        "refs": refs, "product": product, "continuity": continuity,
    }


def validate_sequence(shots, profile):
    sides, directions, seen_ids = {}, {}, set()
    previous, bridge = None, None
    wide_ids, adjacent_wides = [], []
    for shot in shots:
        shot_id, axis = shot["id"], shot["axis"]
        if shot_id in seen_ids:
            raise ValueError(f"{shot_id}: ID cú máy bị trùng")
        seen_ids.add(shot_id)
        if profile == "k4" and previous and previous["continuity"]["end"] != shot["continuity"]["start"]:
            raise ValueError(f"{shot_id}: continuity.start phải khớp continuity.end của {previous['id']} ở cả hai ngôn ngữ")
        if shot["size"] in {"WS", "MLS"}:
            wide_ids.append(shot_id)
            if previous and previous["scene"] == shot["scene"] and previous["size"] in {"WS", "MLS"}:
                adjacent_wides.append([previous["id"], shot_id])
        previous = shot
        if axis is None:
            bridge = None
            continue
        key = (shot["scene"], axis["id"])
        side, screen = axis["side"], axis["screen_direction"]
        if side == "on-axis":
            bridge = key
            continue
        if key in sides and side != sides[key] and bridge != key:
            raise ValueError(f"{shot_id}: cắt vượt trục 180° ({sides[key]} → {side}). Đặt cú on-axis ngay trước hoặc dùng cú di chuyển cross_to")
        if screen is not None:
            canonical = screen if side == "A" else opposite_direction(screen)
            if key in directions and canonical != directions[key]:
                raise ValueError(f"{shot_id}: screen_direction đảo sai hướng ở trục {axis['id']}")
            directions[key] = canonical
        sides[key] = axis["cross_to"] or side
        bridge = None

    count = len(wide_ids)
    if not 25 * len(shots) <= 100 * count <= 35 * len(shots):
        raise ValueError(f"Nhịp cỡ cảnh: {count}/{len(shots)} cú WS/MLS, cần 25–35% toàn chuỗi")
    return {
        "total_shots": len(shots), "wide_shots": count, "wide_percent": round(100 * count / len(shots), 2),
        "wide_ids": wide_ids, "adjacent_wides_in_scene": adjacent_wides,
    }


def opposite_direction(direction):
    return "rtl" if direction == "ltr" else "ltr"


def axis_notes(axis):
    if axis is None:
        return ("", "")
    side = axis["side"]
    if side == "on-axis":
        return ("Đặt máy trên đường hành động, giữ khung trung tính.",
                "Place the camera on the line of action for a neutral bridge.")
    vi, en = f"Bắt đầu phía {side} của trục hành động.", f"Begin on side {side} of the line of action."
    if axis["cross_to"]:
        vi += f" Cho thấy máy đi qua trục trong cùng cú và kết thúc ở phía {axis['cross_to']}."
        en += f" Visibly cross the line in the same take and finish on side {axis['cross_to']}."
    else:
        vi += " Giữ máy cùng phía và khớp hướng nhìn."
        en += " Hold that side and match eyelines."
    if axis["screen_direction"]:
        direction = axis["screen_direction"]
        vi_dir, en_dir = DIRECTIONS[direction]
        vi += f" Hướng trên màn hình lúc vào cú là {vi_dir}."
        en += f" Entry screen direction is {en_dir}."
        if axis["cross_to"]:
            vi_dir, en_dir = DIRECTIONS[opposite_direction(direction)]
            vi += f" Hướng trên màn hình lúc ra cú là {vi_dir}."
            en += f" Exit screen direction is {en_dir}."
    return vi, en


def render_prompt(shot, engine, ratio, profile, lang):
    source, direction, quality, fill, kelvin = shot["light"]
    size = SIZES[shot["size"]][lang]
    lens = shot["lens_mm"]
    move = MOVES[shot["move"]][lang]
    reason = shot["reason"][lang]
    custom_frame = shot["framing"].get(ratio, ("", ""))[lang]
    axis_line = axis_notes(shot["axis"])[lang]
    frame = FRAMES[ratio][3 + lang]
    if lang == 0:
        headings = ("IMAGE XUẤT HIỆN", "CHỐT KHÔNG GIAN & VỊ TRÍ", "BẮT ĐẦU PROMPT")
        camera = f"Cỡ {size} ({shot['size']}), {lens} mm anamorphic, {LENSES[lens][lang]}."
        light = f"Nguồn chính {source[lang]}, {LIGHT_DIRECTIONS[direction][lang]}, {LIGHT_QUALITIES[quality][lang]}"
        physics = "Giữ hướng bóng, suy giảm sáng và phản xạ theo vị trí nguồn, khoảng cách và vật liệu."
        guidance = "Giữ quán tính, parallax, điểm tì và tiếp xúc vật thể nhất quán trong cú."
        timing = f"Thời lượng dựng {shot['duration_seconds']:g}s."
        boundary = ("Đầu cú", "Cuối cú")
        no_product = "Chỉ đưa vào khung những người và đạo cụ phi thương mại đã mô tả."
        attached = "Dùng ảnh SKU_REF đã đính kèm làm chuẩn duy nhất cho hình dáng, màu và nhãn."
    else:
        headings = ("IMAGES IN FRAME", "SPACE AND BLOCKING", "START PROMPT")
        if profile == "k4":
            headings = ("IMAGE XUẤT HIỆN", "CHỐT KHÔNG GIAN & VỊ TRÍ", "BẮT ĐẦU PROMPT")
        camera = f"{size} ({shot['size']}), {lens} mm anamorphic, {LENSES[lens][lang]}."
        light = f"Key from {source[lang]}, {LIGHT_DIRECTIONS[direction][lang]}, {LIGHT_QUALITIES[quality][lang]}"
        physics = "Keep shadow direction, falloff and reflections consistent with source position, distance and materials."
        guidance = "Maintain believable inertia, parallax, weight transfer and object contact throughout the take."
        timing = f"Edit duration {shot['duration_seconds']:g}s."
        boundary = ("Opening frame", "Closing frame")
        no_product = "Show only the described people and non-commercial props."
        attached = "Use the attached SKU_REF as the sole source for its shape, color and label."
    if kelvin:
        light += f", {kelvin} K"
    light = " ".join(part for part in (f"{light}.", fill[lang], physics) if part)
    images = [shot["setting"][lang], no_product]
    if shot["product"]:
        images = [shot["setting"][lang], shot["product"][lang], attached]
    space = [f"{ratio}. {frame}", custom_frame, camera, axis_line, light]
    action = [timing, shot["action"][lang], f"{move}. {reason}".strip(), guidance, ENGINE_NOTES[engine][lang]]
    if shot["continuity"]:
        start, end = (shot["continuity"][key][lang] for key in ("start", "end"))
        space.append(f"{boundary[0]} — {start}")
        action.append(f"{boundary[1]} — {end}")
    return "\n\n".join(
        "\n".join([heading, *(line for line in lines if line)])
        for heading, lines in zip(headings, (images, space, action))
    )


def compile_plan(document, engine, base):
    document = fields(document, "profile shots", "input")
    profile = choice(document.get("profile", "standard"), ("standard", "k4"), "profile")
    raw_shots = document.get("shots")
    if not isinstance(raw_shots, list) or not raw_shots:
        raise ValueError("shots: cần một mảng cú máy khác rỗng theo thứ tự dựng")
    shots = [read_shot(raw, base, profile, index) for index, raw in enumerate(raw_shots)]
    cadence = validate_sequence(shots, profile)
    deliveries = {}
    for ratio, (width, height, folder, _, _) in FRAMES.items():
        key = f"{folder}\\{ratio}" if folder != "." else ratio
        deliveries[key] = {
            "aspect_ratio": ratio, "folder": folder, "width": width, "height": height,
            "shots": [
                {
                    **{field: shot[field] for field in ("id", "scene", "size", "lens_mm", "duration_seconds", "axis", "refs")},
                    "requires_sku_attachment": shot["product"] is not None,
                    "prompts": {language: render_prompt(shot, engine, ratio, profile, lang)
                                for lang, language in enumerate(("vi", "en"))},
                }
                for shot in shots
            ],
        }
        if ratio == "9:16":
            deliveries[key]["overlay_safe_zone"] = VERTICAL_OVERLAY_SAFE_ZONE
    return {"schema_version": 1, "engine": engine, "profile": profile, "cadence": cadence, "deliveries": deliveries}


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"JSON có khóa trùng: {key}")
        result[key] = value
    return result


def compile_file(input_path, engine, output_path):
    source = input_path.resolve()
    target = output_path.resolve()
    if source == target:
        raise ValueError("--out-json phải khác --shots-json")
    contents = source.read_text(encoding="utf-8").removeprefix("\ufeff")
    document = json.loads(contents, object_pairs_hook=unique_object)
    manifest = compile_plan(document, engine, source.parent)
    if any(target == Path(ref) for shot in manifest["deliveries"]["9:16"]["shots"] for ref in shot["refs"].values()):
        raise ValueError("--out-json phải khác đường dẫn ảnh tham chiếu")
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n", dir=target.parent,
                                         prefix=f".{target.name}.", suffix=".tmp", delete=False) as handle:
            temporary = Path(handle.name)
            json.dump(manifest, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        temporary.replace(target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shots-json", type=Path, help="Kịch bản JSON UTF-8")
    parser.add_argument("--engine", choices=ENGINE_NOTES, help="Profile prompt")
    parser.add_argument("--out-json", type=Path, help="Manifest JSON UTF-8; thư mục cha phải hiện hữu")
    parser.add_argument("--self-test", action="store_true", help="Chạy kiểm thử tích hợp cục bộ")
    args = parser.parse_args(argv)
    compile_args = (args.shots_json, args.engine, args.out_json)
    if args.self_test:
        if any(item is not None for item in compile_args):
            parser.error("--self-test chạy độc lập")
        return run_self_tests()
    if any(item is None for item in compile_args):
        parser.error("cần --shots-json, --engine và --out-json")
    try:
        compile_file(*compile_args)
    except (ValueError, OSError, RuntimeError) as error:
        parser.exit(2, f"Lỗi biên dịch: {error}\n")
    return 0


class CompilerTests(unittest.TestCase):
    def setUp(self):
        skill_dir = Path(__file__).resolve().parents[1]
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory(dir=skill_dir, prefix=".self-test-")))
        self.shots = [
            {
                "id": f"S{index}",
                "scene": "studio",
                "size": size,
                "lens_mm": lens,
                "duration_seconds": 2.5,
                "setting": {"vi": "An đứng bên trái cửa sổ.", "en": "An stands to the left of the window."},
                "action": {"vi": "An quay đầu về cửa sổ.", "en": "An turns toward the window."},
                "motion": {"type": "locked"},
                "lighting": {
                    "source": {"vi": "Cửa sổ", "en": "Window"},
                    "direction": "set-left",
                    "quality": "soft",
                    "kelvin": 5600,
                },
                "axis": {"id": "an-window", "side": "A", "screen_direction": "ltr"},
            }
            for index, (size, lens) in enumerate((("WS", 24), ("MS", 35), ("CU", 85)), start=1)
        ]

    def compile(self, engine="sora", profile="standard"):
        return compile_plan({"profile": profile, "shots": self.shots}, engine, self.base)

    def write_png(self):
        path = self.base / "ảnh SKU.png"
        path.write_bytes(base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4z8AAAAMBAQDJ/pLvAAAAAElFTkSuQmCC"
        ))
        return path

    def add_product(self):
        path = self.write_png()
        self.shots[0]["product"] = {"vi": "Hộp thật đặt trên bàn.", "en": "The referenced box sits on the table."}
        self.shots[0]["refs"] = {"SKU_REF": path.name}
        return path

    def cli(self, *args):
        return subprocess.run(
            [sys.executable, "-X", "utf8", str(Path(__file__).resolve()), *map(str, args)],
            cwd=self.base, capture_output=True, encoding="utf-8", check=False,
        )

    def test_bilingual_engine_and_aspect_variants(self):
        self.shots[0]["framing"] = {
            "9:16": {"vi": "Giữ tay gần mặt.", "en": "Keep hands near the face."},
            "16:9": {"vi": "Giữ lối đi ở mép trái.", "en": "Hold the aisle on the left."},
        }
        self.shots[0]["lighting"]["fill"] = {"vi": "Tường hắt sáng nhẹ.", "en": "The wall gives a gentle bounce."}
        for engine in ENGINE_NOTES:
            with self.subTest(engine=engine):
                manifest = self.compile(engine)
                self.assertEqual(manifest["engine"], engine)
                self.assertEqual(set(manifest["deliveries"]), {"9:16", "Ngang\\16:9"})
                vertical = manifest["deliveries"]["9:16"]
                horizontal = manifest["deliveries"]["Ngang\\16:9"]
                self.assertEqual((vertical["width"], vertical["height"], vertical["folder"]), (1080, 1920, "."))
                self.assertEqual((horizontal["width"], horizontal["height"], horizontal["folder"]), (1920, 1080, "Ngang"))
                self.assertEqual(vertical["overlay_safe_zone"]["interaction_column"]["max_x"], 884)
                self.assertNotIn("overlay_safe_zone", horizontal)
                for delivery in (vertical, horizontal):
                    self.assertEqual([shot["id"] for shot in delivery["shots"]], ["S1", "S2", "S3"])
                    shot = delivery["shots"][0]
                    self.assertEqual(shot["refs"], {})
                    self.assertFalse(shot["requires_sku_attachment"])
                    self.assertIn("Tường hắt sáng nhẹ.", shot["prompts"]["vi"])
                    self.assertIn("5600 K", shot["prompts"]["en"])
                    self.assertIn("24 mm anamorphic", shot["prompts"]["en"])
                    self.assertIn(ENGINE_NOTES[engine][1], shot["prompts"]["en"])
                    self.assertNotIn("SKU_REF", shot["prompts"]["en"])
                self.assertIn("Keep hands near the face.", vertical["shots"][0]["prompts"]["en"])
                self.assertNotIn("Hold the aisle on the left.", vertical["shots"][0]["prompts"]["en"])
                self.assertIn("Hold the aisle on the left.", horizontal["shots"][0]["prompts"]["en"])

    def test_sku_reference_propagates_in_both_deliveries(self):
        path = self.add_product()
        for delivery in self.compile("veo-flow")["deliveries"].values():
            shot, next_shot, _ = delivery["shots"]
            self.assertEqual(shot["refs"]["SKU_REF"], str(path.resolve()))
            self.assertTrue(shot["requires_sku_attachment"])
            self.assertIn("Hộp thật đặt trên bàn.", shot["prompts"]["vi"])
            self.assertIn("The referenced box sits on the table.", shot["prompts"]["en"])
            self.assertFalse(next_shot["requires_sku_attachment"])

    def test_sku_requires_exact_key_and_valid_file(self):
        path = self.add_product()
        original = copy.deepcopy(self.shots[0])
        cases = (
            {"ACTOR_REF": path.name}, {"sku_ref": path.name}, {"SKU_REF": "thiếu.png"},
            {"SKU_REF": "https://example.invalid/sku.png"}, {"SKU_REF": "giả.png"},
        )
        (self.base / "giả.png").write_text("đây là văn bản", encoding="utf-8")
        for refs in cases:
            with self.subTest(refs=refs):
                self.shots[0]["refs"] = refs
                with self.assertRaisesRegex(ValueError, "SKU_REF"):
                    self.compile()
        self.shots[0] = original
        del self.shots[0]["product"]
        with self.assertRaisesRegex(ValueError, "cùng nhau"):
            self.compile()

    def test_packaging_cannot_be_smuggled_through_other_fields(self):
        pair = {"vi": "Quay HỘP-trắng.", "en": "A white-box enters the frame."}
        phrase_locations = (
            (("setting",), pair),
            (("action",), {"vi": "An quay đầu.", "en": "An opens a sachet."}),
            (("motion",), {"type": "pan", "reason": pair}),
            (("lighting", "source"), pair),
            (("lighting", "fill"), pair),
            (("framing",), {"16:9": pair}),
            (("continuity",), {"start": pair, "end": pair}),
        )
        original = self.shots[0]
        for keys, value in phrase_locations:
            with self.subTest(keys=keys):
                self.shots[0] = copy.deepcopy(original)
                container = self.shots[0]
                for key in keys[:-1]:
                    container = container[key]
                container[keys[-1]] = value
                with self.assertRaisesRegex(ValueError, "gắn refs.SKU_REF"):
                    self.compile()
        self.shots[0] = original

    def test_vietnamese_false_homophones_are_allowed(self):
        self.shots[0]["setting"]["vi"] = "Phòng họp nhìn ra sân."
        self.shots[0]["action"]["vi"] = "Hai người phối hợp đón khách."
        self.assertIn("Phòng họp", self.compile()["deliveries"]["9:16"]["shots"][0]["prompts"]["vi"])

    def test_unbridged_axis_cut_is_rejected(self):
        self.shots[1]["axis"] = None
        self.shots[2]["axis"].update(side="B", screen_direction="rtl")
        with self.assertRaisesRegex(ValueError, "vượt trục 180"):
            self.compile()
        self.shots[2]["scene"] = "garden"
        self.compile()
        self.shots[2]["scene"] = "studio"
        self.shots[2]["axis"]["id"] = "second-axis"
        self.compile()

    def test_neutral_bridge_must_match_axis_and_be_immediate(self):
        self.shots[1]["axis"] = {"id": "an-window", "side": "on-axis"}
        self.shots[2]["axis"].update(side="B", screen_direction="rtl")
        prompts = self.compile()["deliveries"]["9:16"]["shots"][1]["prompts"]
        self.assertIn("neutral bridge", prompts["en"])
        self.shots[1]["axis"]["id"] = "other"
        with self.assertRaisesRegex(ValueError, "vượt trục 180"):
            self.compile()
        self.shots[1]["axis"]["id"] = "an-window"
        insert = copy.deepcopy(self.shots[1])
        insert.update(id="S4", axis=None)
        self.shots.insert(2, insert)
        with self.assertRaisesRegex(ValueError, "vượt trục 180"):
            self.compile()

    def test_visible_crossing_and_screen_direction(self):
        self.shots[1]["axis"]["cross_to"] = "B"
        self.shots[2]["axis"].update(side="B", screen_direction="rtl")
        with self.assertRaisesRegex(ValueError, "di chuyển máy"):
            self.compile()
        self.shots[1]["motion"] = {"type": "arc", "reason": {"vi": "Mở lối nhìn ra sân.", "en": "Reveal the courtyard."}}
        prompt = self.compile()["deliveries"]["9:16"]["shots"][1]["prompts"]["en"]
        self.assertIn("Exit screen direction is right to left.", prompt)
        self.assertIn("Reveal the courtyard.", prompt)
        self.shots[2]["axis"]["screen_direction"] = "ltr"
        with self.assertRaisesRegex(ValueError, "đảo sai hướng"):
            self.compile()

    def test_wide_boundaries_and_cadence(self):
        original = self.shots[0]
        for total, wides, valid in ((4, 1, True), (20, 7, True), (20, 8, False), (20, 4, False)):
            with self.subTest(total=total, wides=wides):
                self.shots = [
                    dict(original, id=f"S{index}", size="MLS" if index < wides else "CU")
                    for index in range(total)
                ]
                if valid:
                    cadence = self.compile()["cadence"]
                    self.assertEqual(cadence["wide_shots"], wides)
                    self.assertEqual(cadence["wide_percent"], 100 * wides / total)
                    self.assertEqual(len(cadence["adjacent_wides_in_scene"]), wides - 1)
                else:
                    with self.assertRaisesRegex(ValueError, "25–35%"):
                        self.compile()
        self.shots = [dict(original, id=f"S{index}", size="EWS") for index in range(3)]
        with self.assertRaisesRegex(ValueError, "0/3"):
            self.compile()

    def test_k4_continuity_required_and_bilingual(self):
        with self.assertRaisesRegex(ValueError, "continuity"):
            self.compile(profile="k4")
        for index, shot in enumerate(self.shots):
            shot["continuity"] = {
                "start": {"vi": f"An ở mốc {index}.", "en": f"An is at mark {index}."},
                "end": {"vi": f"An ở mốc {index + 1}.", "en": f"An is at mark {index + 1}."},
            }
        shot = self.compile(profile="k4")["deliveries"]["9:16"]["shots"][1]
        for prompt in shot["prompts"].values():
            self.assertTrue(prompt.startswith("IMAGE XUẤT HIỆN\n"))
            self.assertIn("\n\nCHỐT KHÔNG GIAN & VỊ TRÍ\n", prompt)
            self.assertIn("\n\nBẮT ĐẦU PROMPT\n", prompt)
        self.assertIn("Đầu cú — An ở mốc 1.", shot["prompts"]["vi"])
        self.assertIn("Closing frame — An is at mark 2.", shot["prompts"]["en"])
        self.shots[1]["continuity"]["start"]["en"] = "An is near mark 9."
        with self.assertRaisesRegex(ValueError, "phải khớp"):
            self.compile(profile="k4")

    def test_schema_rejects_ambiguous_or_incomplete_input(self):
        original = copy.deepcopy(self.shots[0])
        for patch, message in (
            ({"id": "S2"}, "trùng"),
            ({"lens_mm": 24.0}, "lens_mm"),
            ({"duration_seconds": True}, "duration_seconds"),
            ({"duration_seconds": 15.1}, "duration_seconds"),
            ({"caption": "hidden"}, "trường không hợp lệ"),
            ({"motion": {"type": "pan"}}, "motion.reason"),
            ({"action": {"vi": "An nhìn xuống."}}, "action.en"),
        ):
            with self.subTest(patch=patch):
                self.shots[0] = dict(original, **patch)
                with self.assertRaisesRegex(ValueError, message):
                    self.compile()
        self.shots[0] = original
        del self.shots[0]["axis"]
        with self.assertRaisesRegex(ValueError, "khai báo trục"):
            self.compile()

    def test_cli_utf8_and_atomic_failure(self):
        source = self.base / "kịch bản.json"
        target = self.base / "gói prompt.json"
        sku = self.add_product()
        source.write_text(
            "\ufeff" + json.dumps({"shots": self.shots}, ensure_ascii=False), encoding="utf-8",
        )
        args = ("--shots-json", source, "--engine", "gemini-pro")
        result = self.cli(*args, "--out-json", target)
        self.assertEqual(result.returncode, 0, result.stderr)
        output = target.read_text(encoding="utf-8")
        self.assertIn("Hộp thật đặt trên bàn.", output)
        self.assertEqual(json.loads(output)["engine"], "gemini-pro")
        for forbidden_target in (source, sku):
            with self.subTest(target=forbidden_target):
                before = forbidden_target.read_bytes()
                self.assertEqual(self.cli(*args, "--out-json", forbidden_target).returncode, 2)
                self.assertEqual(forbidden_target.read_bytes(), before)
        source.write_text('{"shots": [], "shots": []}', encoding="utf-8")
        bad = self.cli(*args, "--out-json", target)
        self.assertEqual(bad.returncode, 2)
        self.assertIn("khóa trùng", bad.stderr)
        self.assertEqual(target.read_text(encoding="utf-8"), output)
        self.assertEqual(set(self.base.iterdir()), {source, target, sku})


def run_self_tests():
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(CompilerTests)
    result = unittest.TextTestRunner(stream=sys.stdout, verbosity=2).run(suite)
    if result.wasSuccessful():
        print("SELF_TEST_OK")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
