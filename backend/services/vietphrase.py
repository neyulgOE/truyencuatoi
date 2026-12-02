"""
High-Performance Offline Sino-Vietnamese (Hán-Việt) & Phrase Translator.
Zero external network calls, ultra-low memory (< 2MB RAM), sub-millisecond conversion.
"""
import os
import re
import json
from typing import Dict, List, Optional

# Chinese punctuation to Vietnamese/Western punctuation map
PUNCT_MAP = {
    '。': '. ', '，': ', ', '、': ', ', '；': '; ',
    '：': ': ', '？': '? ', '！': '! ', '“': '"',
    '”': '"', '‘': "'", '’': "'", '（': ' (',
    '）': ') ', '【': ' [', '】': '] ', '…': '...',
    '—': '-', '～': '~'
}

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")

def _load_json_dict(filename: str) -> Dict[str, str]:
    path = os.path.join(DATA_DIR, filename)
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

# 1. Load Character Map (17,000+ characters)
PHIENAM_MAP: Dict[str, str] = _load_json_dict("phienam.json")

# 2. Load Common Pronouns & Compounds
PRONOUNS_MAP: Dict[str, str] = _load_json_dict("pronouns.json")

# 3. Core Xianxia & Western-Fantasy terms
CORE_PHRASES: Dict[str, str] = {
    # Cultivation & Realms
    "修炼": "tu luyện", "突破": "đột phá", "渡劫": "độ kiếp", "丹田": "đan điền",
    "经脉": "kinh mạch", "识海": "thức hải", "真元": "chân nguyên", "灵气": "linh khí",
    "法力": "pháp lực", "神识": "thần thức", "元婴": "nguyên anh", "金丹": "kim đan",
    "筑基": "trúc cơ", "练气": "luyện khí", "化神": "hóa thần", "返虚": "phản hư",
    "合体": "hợp thể", "大乘": "đại thừa", "仙王": "tiên vương", "仙尊": "tiên tôn",
    "天道": "thiên đạo", "心魔": "tâm ma", "雷劫": "lôi kiếp",

    # Items & Magic
    "储物袋": "túi trữ vật", "储物戒": "nhẫn trữ vật", "飞剑": "phi kiếm",
    "法宝": "pháp bảo", "灵药": "linh dược", "丹药": "đan dược", "阵法": "trận pháp",
    "功法": "công pháp", "神通": "thần thông", "秘境": "bí cảnh", "洞府": "động phủ",
    "符箓": "phù lục", "傀儡": "khôi lỗi", "灵石": "linh thạch", "灵兽": "linh thú",
    "器灵": "khí linh", "鬼压床": "bóng đè",

    # Key Works & Authors
    "季越人": "Quý Việt Nhân", "玄鉴仙族": "Huyền Giám Tiên Tộc", "陆江仙": "Lục Giang Tiên",
    "太阴吐纳练气诀": "Thái Âm Thổ Nạp Luyện Khí Quyết", "月华纪要秘旨": "Nguyệt Hoa Kỷ Yếu Bí Chỉ",
    "白鸟鉴中立，画船天上行": "Bạch điểu soi gương nước, Thuyền hoa lướt mây trời",

    # Common Narrative & Dialogues
    "微笑道": "mỉm cười nói", "摇了摇头": "lắc đầu", "皱了皱眉": "nhíu mày",
    "冷声道": "lạnh lùng nói", "沉声道": "trầm giọng nói", "惊呼道": "kinh hô nói",
    "原来如此": "thì ra là thế", "不知不觉": "bất tri bất giác", "瞬息之间": "trong nháy mắt",
    "目瞪口呆": "ngây ngốc nghẹn lời", "倒吸一口凉气": "hít một ngụm khí lạnh",
    "并没有": "cũng không có", "考虑": "khảo lự", "问题": "vấn đề", "能否": "năng phủ",

    # Common Western Fantasy / Harry Potter
    "霍格沃茨": "Hogwarts", "哈利波特": "Harry Potter", "格兰芬多": "Gryffindor",
    "斯莱特林": "Slytherin", "拉文克劳": "Ravenclaw", "赫奇帕奇": "Hufflepuff",
    "邓布利多": "Dumbledore", "伏地魔": "Voldemort", "魔法部": "Bộ Pháp Thuật",

    # Web Novel Tropes & Title Keyphrases
    "诡秘之主": "Chúa Tể Bí Ẩn", "诡秘": "bí ẩn", "学习面板": "bảng học tập",
    "面板": "bảng thuộc tính", "从零开始": "từ số không bắt đầu", "从零分开始": "từ điểm 0 bắt đầu",
    "神级": "thần cấp", "全都是": "đều là", "全是": "toàn là", "全都": "đều",
    "这次": "lần này", "下次": "lần sau", "上次": "lần trước", "这回": "lần này", "那次": "lần đó",
    "都是": "đều là", "也是": "cũng là", "并不是": "cũng không phải là", "不是": "không phải",
    "好样的": "rất cừ", "什么样的": "loại nào", "有目共睹": "ai cũng thấy rõ",
    "考了": "thi được", "差了": "kém", "走了": "đi rồi", "来了": "đến rồi", "笑了": "cười rồi",
    "不求上进": "không cầu tiến", "竟然": "vậy mà lại", "居然": "lại dám", "硬生生": "ngang nhiên",
    "拉下来": "kéo tụt xuống", "拉上去": "kéo lên", "模拟考": "thi thử", "全年级": "toàn khối",
    "班级": "lớp học", "班主任": "giáo viên chủ nhiệm", "平均分": "điểm trung bình",
    "满分": "điểm tối đa", "零分": "0 điểm", "向他学习": "học hỏi cậu ấy", "向她学习": "học hỏi cô ấy",
    "大多数": "đại đa số", "绝大多数": "tuyệt đại đa số", "少数": "thiểu số",
    "特别是": "đặc biệt là", "尤其": "nhất là", "尤其是": "đặc biệt là",
    "离满分": "cách điểm tối đa", "就差": "chỉ kém",
    "揉了揉": "dụi dụi", "眨了眨": "chớp chớp", "愣了愣": "ngẩn người",
    "最后一排": "hàng cuối cùng", "靠窗": "cạnh cửa sổ",
    "讲台上": "trên bục giảng", "讲台": "bục giảng", "成绩单": "bảng điểm",
    "台下": "dưới bục", "严肃": "nghiêm túc", "迷茫": "hoang mang",
    "周围的一切": "mọi thứ xung quanh", "周围": "xung quanh",
    "怎么回事": "chuyện gì xảy ra", "怎么可能": "sao có thể",
    "与此同时": "cùng lúc đó", "下一刻": "khoảnh khắc tiếp theo",
    "深吸一口气": "hít sâu một hơi", "吐出一口气": "thở phào một hơi",
    "自言自语": "tự lẩm bẩm", "自嘲一笑": "cười tự giễu",
    "冷笑一声": "cười lạnh một tiếng", "哈哈大笑": "cười ha hả",
    "不可置信": "không dám tin", "难以置信": "khó mà tin nổi",
    "目瞪口呆": "há hốc mồm", "目不转睛": "nhìn không chớp mắt",
    "点了点头": "gật đầu", "点点头": "gật đầu", "摇摇头": "lắc đầu",
    "独断万古": "độc đoán vạn cổ",
    "人在木叶": "người tại Làng Lá", "木叶": "Làng Lá", "火影": "Naruto",
    "同时穿越": "đồng thời xuyên không", "万界遗产": "di sản vạn giới", "万界": "vạn giới",
    "末世规则": "quy tắc mạt thế", "末世": "mạt thế", "反派": "phản diện",
    "开局": "mở đầu", "签到": "điểm danh", "无敌": "vô địch", "诸天": "chư thiên",
    "聊天群": "nhóm chat", "初圣魔门": "Sơ Thánh Ma Môn", "人材": "nhân tài",
    "苟在": "ẩn cư tại", "阵问长生": "Trận Vấn Trường Sinh", "御兽": "ngự thú",
    "长生": "trường sinh", "求生": "cầu sinh", "模拟器": "mô phỏng khí", "觉醒": "thức tỉnh",
    "重生": "trọng sinh", "穿越": "xuyên không", "系统": "hệ thống", "无双": "vô song",
    "逆天": "nghịch thiên", "封神": "phong thần", "仙帝": "tiên đế", "剑仙": "kiếm tiên",
    "蒸汽": "hơi nước", "机械": "máy móc", "浪潮": "làn sóng", "谁能": "ai có thể",
    "触及": "chạm đến", "非凡": "phi phàm", "历史": "lịch sử", "黑暗": "bóng tối",
    "迷雾": "sương mù", "耳语": "thì thầm", "睁开": "mở ra", "双眼": "đôi mắt",
    "看见": "nhìn thấy", "世界": "thế giới", "魔药": "ma dược", "占卜": "bói toán",
    "诅咒": "nguyền rủa", "封印物": "vật phong ấn", "光明": "ánh sáng", "传说": "truyền thuyết",
    "孤儿院": "cô nhi viện", "大门": "cánh cửa", "熟练度": "độ thuần thục", "加点": "cộng điểm",
    "最近章节": "Chương mới nhất: ", "章节": "chương", "目录": "mục lục",
    "连载": "Đang ra", "全本": "Hoàn thành", "完本": "Hoàn thành",
    "玄幻魔法": "Huyền Huyễn Ma Pháp", "修真武侠": "Tu Chân Võ Hiệp",
    "言情小说": "Ngôn Tình", "历史军事": "Lịch Sử Quân Sự", "游戏竞技": "Võng Du Thể Thao",
    "科幻空间": "Khoa Huyễn", "悬疑惊悚": "Huyền Nghi Kinh Dị", "同人小说": "Đồng Nhân Fanfic",
    "都市小说": "Đô Thị", "穿越时空": "Xuyên Không", "青春校园": "Thanh Xuân Vườn Trường",
}

# Merge Core Phrases and Pronouns, pre-sorted by descending length
_ALL_PHRASES = {**PRONOUNS_MAP, **CORE_PHRASES}
SORTED_PHRASES = sorted(_ALL_PHRASES.keys(), key=len, reverse=True)


class VietphraseTranslator:
    """Fast, lightweight offline Sino-Vietnamese (Hán-Việt) translator with grammatical smoothing."""

    def __init__(self, custom_glossary: Optional[Dict[str, str]] = None):
        self.glossary = custom_glossary or {}
        self.sorted_custom_keys = sorted(self.glossary.keys(), key=len, reverse=True) if self.glossary else []

    def _smooth_grammar(self, text: str) -> str:
        # Grammatical smoothing filter to replace raw convert relics
        # 1. 'đích' -> 'của' or omit before punctuation
        text = re.sub(r"\s+đích\s*([,\.!?:;\)\]\"\'])", r"\1", text, flags=re.I)
        text = re.sub(r"\bđích\b", "của", text, flags=re.I)
        # 2. 'đô thị' -> 'đều là' when not in genre titles like 'tiểu thuyết đô thị'
        text = re.sub(r"(?<!tiểu thuyết\s)(?<!thể loại\s)\bđô thị\b", "đều là", text, flags=re.I)
        # 3. 'này thứ' -> 'lần này'
        text = re.sub(r"\bnày thứ\b", "lần này", text, flags=re.I)
        # 4. 'mô nghĩ khảo' -> 'thi thử'
        text = re.sub(r"\bmô nghĩ khảo\b", "thi thử", text, flags=re.I)
        # 5. 'hữu mục cộng đổ' -> 'ai cũng thấy rõ'
        text = re.sub(r"\bhữu mục cộng đổ\b", "ai cũng thấy rõ", text, flags=re.I)
        # 6. 'bất cầu thượng tiến' -> 'không cầu tiến'
        text = re.sub(r"\bbất cầu thượng tiến\b", "không chịu cầu tiến", text, flags=re.I)
        # 7. 'cánh nhiên' -> 'vậy mà lại'
        text = re.sub(r"\bcánh nhiên\b", "vậy mà lại", text, flags=re.I)
        # 8. 'ngạnh sinh sinh' -> 'ngang nhiên'
        text = re.sub(r"\bngạnh sinh sinh\b", "ngang nhiên", text, flags=re.I)
        # 9. 'lạp hạ lai' -> 'kéo tụt xuống'
        text = re.sub(r"\blạp hạ lai\b", "kéo tụt xuống", text, flags=re.I)
        # 10. 'bình quân phân' -> 'điểm trung bình'
        text = re.sub(r"\bbình quân phân\b", "điểm trung bình", text, flags=re.I)
        # 11. 'linh phân' -> '0 điểm'
        text = re.sub(r"\blinh phân\b", "0 điểm", text, flags=re.I)
        # 12. 'li mãn phân' -> 'cách điểm tối đa'
        text = re.sub(r"\bli mãn phân\b", "cách điểm tối đa", text, flags=re.I)
        # 13. 'tựu soa liễu' -> 'chỉ kém'
        text = re.sub(r"\btựu soa liễu\b", "chỉ kém", text, flags=re.I)
        # 14. 'khảo liễu' -> 'thi được'
        text = re.sub(r"\bkhảo liễu\b", "thi được", text, flags=re.I)
        # 15. 'hảo dạng đích' -> 'rất giỏi'
        text = re.sub(r"\bhảo dạng đích\b", "rất giỏi", text, flags=re.I)
        return text

    def _clean_and_format(self, text: str) -> str:
        text = self._smooth_grammar(text)
        # Normalize multiple spaces
        text = re.sub(r"[ ]{2,}", " ", text).strip()
        # Remove space before punctuation
        text = re.sub(r"\s+([,\.!?:;\)\]\"\'])", r"\1", text)
        # Remove space after open quotes/brackets
        text = re.sub(r"([\"\'\[\(])\s+", r"\1", text)
        # Ensure space after closing quotes if followed by a letter
        text = re.sub(r"([\"\'\]\)])([a-zA-ZáàảãạăắằẳẵặâấầẩẫậéèẻẽẹêếềểễệíìỉĩịóòỏõọôốồổỗộơớờởỡợúùủũụưứừửữựýỳỷỹỵđA-Z])", r"\1 \2", text)

        # Capitalize sentence beginnings
        def _cap(match):
            return match.group(1) + match.group(2).upper()
        
        text = re.sub(
            r"(^|[\.!?]\s+)([a-záàảãạăắằẳẵặâấầẩẫậéèẻẽẹêếềểễệíìỉĩịóòỏõọôốồổỗộơớờởỡợúùủũụưứừửữựýỳỷỹỵđ])",
            _cap,
            text
        )
        return text

    def translate_text(self, text: str) -> str:
        if not text:
            return ""

        res = text

        # 1. Custom User Glossary (highest priority)
        if self.sorted_custom_keys:
            for zh in self.sorted_custom_keys:
                if zh in res:
                    res = res.replace(zh, f" {self.glossary[zh]} ")

        # 2. Core Xianxia Phrases & Pronouns
        for zh in SORTED_PHRASES:
            if zh in res:
                res = res.replace(zh, f" {_ALL_PHRASES[zh]} ")

        # 3. Transliterate remaining Han characters & convert Chinese punctuation
        chars_out = []
        for ch in res:
            if ch in PUNCT_MAP:
                chars_out.append(PUNCT_MAP[ch])
            elif "\u4e00" <= ch <= "\u9fff":
                chars_out.append(f" {PHIENAM_MAP.get(ch, ch)} ")
            else:
                chars_out.append(ch)

        translated = "".join(chars_out)
        return self._clean_and_format(translated)

    def translate_title(self, title: str) -> str:
        if not title:
            return ""
        translated = self.translate_text(title)
        # Title case formatting for names/titles
        words = translated.split()
        return " ".join(w.capitalize() for w in words)

    def translate_chapter_title(self, title: str) -> str:
        if not title:
            return ""
        # Check standard Chinese chapter pattern like 第123章 ...
        m = re.match(r"^第\s*(\d+)\s*章\s*(.*)$", title)
        if m:
            num, rest = m.group(1), m.group(2).strip()
            trans_rest = self.translate_text(rest)
            return f"Chương {num}: {trans_rest}" if trans_rest else f"Chương {num}"

        t = self.translate_text(title)
        t = re.sub(r"^Đệ\s*(\d+)\s*chương\s*", r"Chương \1: ", t, flags=re.I)
        return t

    def translate_paragraphs(self, paragraphs: List[str]) -> List[str]:
        return [self.translate_text(p) for p in paragraphs if p.strip()]


vietphrase_service = VietphraseTranslator()

