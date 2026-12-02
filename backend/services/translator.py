import os
import re
import json
import asyncio
import urllib.parse
import urllib.request
from typing import Dict, List, Optional
import httpx
from dotenv import load_dotenv

from backend.services.vietphrase import vietphrase_service

load_dotenv()

SYSTEM_PROMPT = """Bạn là một dịch giả tiểu thuyết mạng chuyên nghiệp (Tiên hiệp, Huyền huyễn, Đô thị, Kiếm hiệp).
Nhiệm vụ: Dịch đoạn văn tiếng Trung sau sang tiếng Việt chuẩn văn phong truyện mạng.

Yêu cầu:
1. Giữ nguyên các đại từ nhân xưng, danh từ Hán-Việt quen thuộc: Huynh, muội, sư phụ, trưởng lão, đạo hữu, tông môn, công pháp, đan điền...
2. Xưng hô tự nhiên theo bối cảnh: Ta - ngươi, hắn - nàng, lão phu, tiểu bối...
3. Tên người và địa danh phải phiên âm Hán-Việt chuẩn xác.
4. Câu văn trôi chảy, đúng ngữ pháp tiếng Việt, loại bỏ cấu trúc ngữ pháp ngược của tiếng Trung.
5. Giữ nguyên định dạng các đoạn văn (mỗi đoạn cách nhau một dòng trống).
6. Chỉ trả về nội dung đã dịch, TUYỆT ĐỐI không thêm lời chào, giải thích hoặc ghi chú ngoài lề."""

GEMINI_MODELS = [
    "gemini-2.0-flash",
    "gemini-1.5-flash",
    "gemini-2.5-flash"
]


class NovelTranslator:
    def __init__(self):
        self.default_api_key = os.getenv("GEMINI_API_KEY", "").strip()

    def _get_api_key(self, client_key: Optional[str] = None) -> Optional[str]:
        if client_key and client_key.strip():
            return client_key.strip()
        if self.default_api_key:
            return self.default_api_key
        return None

    def _sync_fetch_free_neural(self, text: str) -> Optional[str]:
        """Synchronously translate text chunk using free neural translation API with fallback clients."""
        if not text or not text.strip():
            return ""
        
        clients = ["dict-chrome-ex", "gtx", "it"]
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
        }
        
        for client in clients:
            try:
                url = f"https://translate.googleapis.com/translate_a/single?client={client}&sl=zh-CN&tl=vi&dt=t&q=" + urllib.parse.quote(text)
                req = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(req, timeout=9) as resp:
                    if resp.status == 200:
                        data = json.loads(resp.read().decode("utf-8"))
                        if data and isinstance(data, list) and len(data) > 0 and isinstance(data[0], list):
                            translated = "".join(chunk[0] for chunk in data[0] if chunk and chunk[0])
                            if translated.strip():
                                return translated.strip()
            except Exception:
                continue
        return None

    async def _free_neural_translate_chunk(self, text: str) -> Optional[str]:
        """Runs synchronous free translation chunk in a non-blocking thread."""
        return await asyncio.to_thread(self._sync_fetch_free_neural, text)

    def _polish_novel_vietnamese(self, text: str) -> str:
        """
        Post-processor that enhances machine-translated text into genuine web novel style:
        1. Converts common Pinyin names/terms to traditional Sino-Vietnamese (Hán-Việt).
        2. Replaces modern conversational pronouns in dialogue with novel roleplay pronouns (ta - ngươi, hắn - nàng).
        3. Rephrases clunky literal machine translation idioms into natural Vietnamese phrases.
        """
        if not text:
            return ""

        # 1. Pinyin to Sino-Vietnamese names heuristic mapping
        pinyin_map = {
            "Lu Jiangxian": "Lục Giang Tiên", "Lu Jiang Xian": "Lục Giang Tiên", "Lujiangxian": "Lục Giang Tiên",
            "Lữ Giang Tiên": "Lục Giang Tiên", "Lujiang": "Lục Giang", "Jiangxian": "Giang Tiên",
            "Li Xiangping": "Lý Hạng Bình", "Li Xiang Ping": "Lý Hạng Bình",
            "Li Tongya": "Lý Thông Nhai", "Li Tong Ya": "Lý Thông Nhai",
            "Li Chijing": "Lý Xích Kính", "Li Chi Jing": "Lý Xích Kính",
            "Li Xuanfeng": "Lý Huyền Phong", "Li Xuan Feng": "Lý Huyền Phong",
            "Qin Shou": "Tần Thủ", "Qinshou": "Tần Thủ",
            "Lin Fan": "Lâm Phàm", "Linfan": "Lâm Phàm",
            "Xiao Yan": "Tiêu Viêm", "Xiaoyan": "Tiêu Viêm",
            "Han Li": "Hàn Lập", "Hanli": "Hàn Lập",
            "Bai Xiaochun": "Bạch Tiểu Thuần", "Baixiaochun": "Bạch Tiểu Thuần",
            "Fang Yuan": "Phương Nguyên", "Fangyuan": "Phương Nguyên",
            "Ning Zhuo": "Ninh Chuyết", "Ningzhuo": "Ninh Chuyết",
            "Teacher Li": "Thầy Lý", "Mr. Li": "Thầy Lý", "Li teacher": "Thầy Lý",
            "Yuehua": "Nguyệt Hoa", "Taiyin": "Thái Âm", "Dali Mountain": "Đại Lê Sơn", "Michi River": "Mi Xích Hà",
            "Quý Việt Người": "Quý Việt Nhân",
        }
        for py, hv in pinyin_map.items():
            text = re.sub(r"\b" + re.escape(py) + r"\b", hv, text, flags=re.I)

        # 2. Dialogue quotes pronoun & style polish (e.g. "..." or “...”)
        def _quote_repl(m):
            q = m.group(0)
            q = re.sub(r"\btôi\b", "ta", q, flags=re.I)
            q = re.sub(r"\bbạn\b", "ngươi", q, flags=re.I)
            q = re.sub(r"\banh ấy\b", "hắn", q, flags=re.I)
            q = re.sub(r"\bcô ấy\b", "nàng", q, flags=re.I)
            q = re.sub(r"\bchúng tôi\b", "chúng ta", q, flags=re.I)
            return q

        text = re.sub(r'([“\"\'\‘][^”\"\'\’]+[”\"\'\’])', _quote_repl, text)

        # 3. Novel idioms & clunky expressions smoothing
        phrases = [
            (r"\b(vũ khí tinh linh|tinh linh khí)\b", "khí linh"),
            (r"\bbóng ma đè xuống giường\b", "bóng đè"),
            (r"\bKỹ thuật luyện khí và thở Thái Âm\b", "Thái Âm Thổ Nạp Luyện Khí Quyết"),
            (r"\bBí mật và bí mật (?:Yuehua|Nguyệt Hoa)\b", "Nguyệt Hoa Kỷ Yếu Bí Chỉ"),
            (r"\bbãi bỏ tu luyện của ngươi\b", "phế bỏ tu vi của ngươi"),
            (r"\bbãi bỏ tu luyện\b", "phế bỏ tu vi"),
            (r"\bnghiệp tu luyện\b", "tu vi"),
            (r"\bCon chim trắng quan sát sự trung lập và vẽ một chiếc thuyền đang di chuyển trên bầu trời\b", "Bạch điểu soi gương nước, Thuyền hoa lướt mây trời"),
            (r"\bChim trắng quan sát sự trung lập.*?(?:bầu trời|thiên không)\b", "Bạch điểu soi gương nước, Thuyền hoa lướt mây trời"),
            (r"\bnuốt chửng nhật nguyệt tinh hoa\b", "thôn thổ nhật nguyệt tinh hoa"),
            (r"\bnuốt ánh trăng\b", "thôn thổ nguyệt hoa"),
            (r"\bcâu thần chú màu vàng\b", "phù văn màu vàng"),
            (r"\bphép thuật màu vàng\b", "phù văn màu vàng"),
            (r"\bthần chú màu vàng\b", "phù văn màu vàng"),
            (r"\bnhà cho thuê\b", "phòng trọ"),
            (r"\bngôi nhà thuê\b", "phòng trọ"),
            (r"\bnhà thuê\b", "phòng trọ"),
            (r"\bthay đổi kế hoạch\b", "sửa phương án"),
            (r"\bmất đi ý thức\b", "xóa sạch linh trí"),
            (r"\bchiếc TV màn hình dày\b", "chiếc tivi đầu to thời trước"),
            (r"\bMột đòn như vậy\b", "Cú va chạm này"),
            (r"\btu sĩ tiên nhân\b", "tu sĩ tu tiên"),
            (r"\bngười đứng thứ hai trong lớp\b", "đứng thứ hai toàn khối"),
            (r"\bngười đứng đầu trong lớp\b", "đứng đầu toàn khối"),
            (r"\bkhông tìm cách tiến bộ\b", "không chịu cầu tiến"),
            (r"\bkéo điểm trung bình của lớp xuống\b", "kéo tụt điểm trung bình của cả lớp xuống"),
            (r"\bchết đột ngột\b", "đột tử"),
            (r"\bviết mã ngoài giờ\b", "tăng ca viết code"),
            (r"\bhít một hơi không khí lạnh\b", "hít sâu một ngụm khí lạnh"),
            (r"\bphun ra một ngụm máu\b", "phun ra một ngụm máu tươi"),
            (r"\bngười lớn tuổi\b", "trưởng lão"),
            (r"\bvết thương nghiêm trọng\b", "trọng thương"),
            (r"\bnghiêm túc nhìn các học sinh trên khán đài\b", "nghiêm túc nhìn xuống toàn bộ học sinh bên dưới")
        ]
        for pat, repl in phrases:
            text = re.sub(pat, repl, text, flags=re.I)

        return text

    async def _translate_chapter_neural_free(
        self,
        title: str,
        paragraphs: List[str],
        glossary: Optional[Dict[str, str]] = None
    ) -> Optional[Dict[str, any]]:
        """
        Translates a chapter using Free Neural AI Engine (0đ, high fluency).
        Maintains paragraph structure and applies glossary substitutions.
        """
        try:
            # 1. Translate title
            m = re.match(r"^第\s*(\d+)\s*章\s*(.*)$", title)
            if m:
                num, rest = m.group(1), m.group(2).strip()
                if rest:
                    trans_rest = await self._free_neural_translate_chunk(rest)
                    trans_title = f"Chương {num}: {trans_rest}" if trans_rest else f"Chương {num}: {vietphrase_service.translate_text(rest)}"
                else:
                    trans_title = f"Chương {num}"
            else:
                trans_t = await self._free_neural_translate_chunk(title)
                trans_title = trans_t if trans_t else vietphrase_service.translate_title(title)

            # 2. Chunk paragraphs (max ~1500 chars per batch chunk)
            chunks = []
            current_chunk = []
            current_len = 0
            for p in paragraphs:
                p_clean = p.strip()
                if not p_clean:
                    continue
                p_len = len(p_clean)
                if current_chunk and (current_len + p_len > 1500):
                    chunks.append(current_chunk)
                    current_chunk = [p_clean]
                    current_len = p_len
                else:
                    current_chunk.append(p_clean)
                    current_len += p_len + 2
            if current_chunk:
                chunks.append(current_chunk)

            # 3. Translate chunks
            translated_paras = []
            for chunk in chunks:
                joined = "\n\n".join(chunk)
                trans_chunk = await self._free_neural_translate_chunk(joined)
                if trans_chunk:
                    parts = [p.strip() for p in trans_chunk.split("\n\n") if p.strip()]
                    if len(parts) == len(chunk):
                        translated_paras.extend(parts)
                    else:
                        # Fallback for minor split mismatch: split by single newline if needed
                        sub_parts = [p.strip() for p in trans_chunk.split("\n") if p.strip()]
                        translated_paras.extend(sub_parts if len(sub_parts) >= len(chunk) else parts)
                else:
                    # Fallback this chunk to Vietphrase if chunk failed
                    vp = vietphrase_service if not glossary else vietphrase_service.__class__(glossary)
                    translated_paras.extend(vp.translate_paragraphs(chunk))

            # 4. Polish novel style (dialogue pronouns, pinyin to Han-Viet, clunky phrasing)
            translated_paras = [self._polish_novel_vietnamese(p) for p in translated_paras]
            trans_title = self._polish_novel_vietnamese(trans_title)

            # 5. Apply custom glossary replacements if present
            if glossary:
                for i, p in enumerate(translated_paras):
                    for zh, vi in glossary.items():
                        p = p.replace(zh, vi)
                    translated_paras[i] = p

            if translated_paras:
                return {
                    "translated_title": trans_title,
                    "translated_paragraphs": translated_paras,
                    "provider": "neural_free",
                    "notice": None
                }
        except Exception:
            pass

        return None

    async def translate_chapter(
        self,
        title: str,
        paragraphs: List[str],
        glossary: Optional[Dict[str, str]] = None,
        gemini_key: Optional[str] = None,
        model_name: str = "gemini-2.0-flash"
    ) -> Dict[str, any]:
        """
        Translates chapter title and paragraphs using a multi-tiered architecture:
        Tier 1: Gemini AI (If API key provided)
        Tier 2: Free Neural AI Engine (0đ, high fluency, no key needed)
        Tier 3: Optimized Offline Vietphrase (Fallback if completely offline)
        """
        api_key = self._get_api_key(gemini_key)

        # Tier 1: Try Gemini API if key is present
        if api_key:
            glossary_note = ""
            if glossary:
                terms = "\n".join([f"- {zh} => {vi}" for zh, vi in glossary.items()])
                glossary_note = f"\n\nBẢNG TRA TÊN VÀ THUẬT NGỮ CỐ ĐỊNH (Phải tuân thủ nghiêm ngặt):\n{terms}\n"

            content_body = "\n\n".join(paragraphs)
            full_input = f"{glossary_note}\n\n[TIÊU ĐỀ CHƯƠNG]\n{title}\n\n[NỘI DUNG CHƯƠNG]\n{content_body}"

            for model in [model_name] + [m for m in GEMINI_MODELS if m != model_name]:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
                payload = {
                    "systemInstruction": {
                        "parts": [{"text": SYSTEM_PROMPT}]
                    },
                    "contents": [
                        {
                            "role": "user",
                            "parts": [{"text": full_input}]
                        }
                    ],
                    "generationConfig": {
                        "temperature": 0.3,
                        "maxOutputTokens": 8192
                    }
                }

                try:
                    async with httpx.AsyncClient(timeout=30.0) as client:
                        resp = await client.post(url, json=payload)
                        if resp.status_code == 200:
                            data = resp.json()
                            candidates = data.get("candidates", [])
                            if candidates:
                                raw_translation = candidates[0].get("content", {}).get("parts", [{}])[0].get("text", "")
                                if raw_translation.strip():
                                    trans_title, trans_paras = self._parse_translation(title, raw_translation)
                                    return {
                                        "translated_title": trans_title,
                                        "translated_paragraphs": trans_paras,
                                        "provider": f"gemini ({model})",
                                        "notice": None
                                    }
                        elif resp.status_code == 429:
                            continue
                        else:
                            continue
                except Exception:
                    continue

        # Tier 2: Free Neural AI Engine (Automatic 0Đ, no key required, fluent Vietnamese)
        neural_res = await self._translate_chapter_neural_free(title, paragraphs, glossary)
        if neural_res:
            return neural_res

        # Tier 3: Vietphrase Pure-Vietnamese Offline Fallback (If no internet or API blocked)
        vp = vietphrase_service if not glossary else vietphrase_service.__class__(glossary)
        return {
            "translated_title": vp.translate_chapter_title(title),
            "translated_paragraphs": vp.translate_paragraphs(paragraphs),
            "provider": "vietphrase_fallback",
            "notice": "Tạm thời dùng bộ dịch Vietphrase offline (Kết nối mạng để tự động bật AI Dịch 0Đ)."
        }

    def _parse_translation(self, original_title: str, text: str):
        lines = [line.strip() for line in text.strip().splitlines() if line.strip()]
        if not lines:
            return original_title, []

        title = lines[0]
        # Remove markdown heading hashes or tags if present
        title = title.replace("#", "").replace("[TIÊU ĐỀ CHƯƠNG]", "").replace("[TIÊU ĐỀ]", "").strip()
        
        paragraphs = []
        for line in lines[1:]:
            clean = line.replace("[NỘI DUNG CHƯƠNG]", "").replace("[NỘI DUNG]", "").strip()
            if clean:
                paragraphs.append(clean)

        return title, paragraphs


translator_service = NovelTranslator()
