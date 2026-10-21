import os
import re
import json
import time
from datetime import datetime
from typing import Dict, List, Optional
from urllib.parse import urljoin
from bs4 import BeautifulSoup
from curl_cffi import requests
from pydantic import BaseModel

from backend.services.vietphrase import vietphrase_service


class RankingItem(BaseModel):
    rank: int
    original_title: str
    translated_title: str
    author: str
    translated_author: str
    cover_url: Optional[str] = None
    url: str
    status: str
    status_vn: str
    category: str
    category_vn: str
    description: str
    translated_description: str
    latest_chapter: Optional[str] = None
    translated_latest_chapter: Optional[str] = None
    hot_metric: Optional[str] = None


class RankingResponse(BaseModel):
    source: str = "tangthuvien"
    source_name: str = "Tàng Thư Viện"
    ranking_type: str
    ranking_title: str
    category_id: int
    category_name: str
    status_id: int
    status_name: str
    updated_at: str
    is_cached: bool
    total: int
    items: List[RankingItem]
    notice: Optional[str] = None


class RankingsService:
    SOURCES = {
        "metruyenchu": {
            "id": "metruyenchu",
            "name": "Mê Truyện Chữ (Web Việt Live)",
            "badge": "MÊ TRUYỆN CHỮ",
            "desc": "Bảng xếp hạng thời gian thực từ Mê Truyện Chữ: truyện hot nhiều lượt đọc, đề cử, mới nổi, đánh giá cao",
            "icon": "⚡"
        },
        "tangthuvien": {
            "id": "tangthuvien",
            "name": "Tàng Thư Viện (Web Việt)",
            "badge": "TÀNG THƯ VIỆN",
            "desc": "Kho tàng tiểu thuyết dịch & convert kinh điển, tiên hiệp, huyền huyễn hàng đầu Việt Nam",
            "icon": "🇻🇳"
        },
        "truyenfull": {
            "id": "truyenfull",
            "name": "Truyện Full (Web Việt)",
            "badge": "TRUYỆN FULL",
            "desc": "Bảng xếp hạng tiểu thuyết đọc nhiều nhất trên các diễn đàn đọc truyện Việt Nam",
            "icon": "📖"
        },
        "featured": {
            "id": "featured",
            "name": "Tuyển Chọn TruyenCuaToi",
            "badge": "SIÊU PHẨM",
            "desc": "Tuyển tập những siêu phẩm tiểu thuyết đỉnh cao được cộng đồng bạn đọc đánh giá cao nhất",
            "icon": "💎"
        },
        "69shu": {
            "id": "69shu",
            "name": "69Shu (Raw Live Tàu)",
            "badge": "69SHUBA LIVE",
            "desc": "Bảng xếp hạng tiểu thuyết mạng Raw Tàu cập nhật liên tục hàng ngày thời gian thực",
            "icon": "🌐"
        },
        "biquge": {
            "id": "biquge",
            "name": "Biquge (Kinh Điển Tàu)",
            "badge": "BIQUGE HOT",
            "desc": "Kho tàng tiểu thuyết mạng kinh điển Trung Quốc: Tiên hiệp, đô thị, huyền huyễn chọn lọc",
            "icon": "📚"
        }
    }

    CATEGORIES = {
        0: {"zh": "全部", "vn": "Tất cả", "icon": "✨"},
        1: {"zh": "玄幻魔法", "vn": "Huyền Huyễn", "icon": "⚡"},
        2: {"zh": "修真武侠", "vn": "Tiên Hiệp", "icon": "🗡️"},
        3: {"zh": "言情小说", "vn": "Ngôn Tình", "icon": "🌸"},
        4: {"zh": "历史军事", "vn": "Lịch Sử", "icon": "📜"},
        5: {"zh": "游戏竞技", "vn": "Võng Du", "icon": "🎮"},
        6: {"zh": "科幻空间", "vn": "Khoa Huyễn", "icon": "🚀"},
        7: {"zh": "悬疑惊悚", "vn": "Huyền Nghi", "icon": "🕵️"},
        8: {"zh": "同人小说", "vn": "Đồng Nhân", "icon": "🪄"},
        9: {"zh": "都市小说", "vn": "Đô Thị", "icon": "🏙️"},
        11: {"zh": "穿越时空", "vn": "Xuyên Không", "icon": "🌀"},
    }

    STATUSES = {
        0: {"zh": "不限", "vn": "Tất cả"},
        2: {"zh": "连载", "vn": "Đang ra"},
        1: {"zh": "全本", "vn": "Hoàn thành"},
    }

    TYPES = {
        "hot": {
            "title": "Bảng Lượt Đọc (人气榜)",
            "desc": "Truyện có lượt đọc và quan tâm cao nhất",
            "icon": "📈",
            "badge": "Lượt đọc"
        },
        "latest": {
            "title": "Bảng Mới Đăng & Cập Nhật (刚更新/最新入库)",
            "desc": "Truyện vừa đăng tải hoặc vừa cập nhật chương mới nhất theo thời gian thực",
            "icon": "🆕",
            "badge": "Mới đăng"
        },
        "vote": {
            "title": "Bảng Đề Cử (推荐榜)",
            "desc": "Tác phẩm được độc giả bỏ phiếu đề cử nhiều nhất",
            "icon": "⭐",
            "badge": "Đề cử"
        },
        "reward": {
            "title": "Bảng Tặng Thưởng & Phong Vân (打赏/月票榜)",
            "desc": "Tác phẩm đang ra được donate, tặng thưởng & nguyệt phiếu áp đảo",
            "icon": "🎁",
            "badge": "Phong vân"
        },
        "new": {
            "title": "Bảng Truyện Mới Hot (新书榜)",
            "desc": "Tân tác phẩm mới ra mắt đang làm mưa làm gió",
            "icon": "⚡",
            "badge": "Mới nổi"
        },
        "week": {
            "title": "Bảng Tuần Hot (周榜/点击排行)",
            "desc": "Xu hướng truyện tăng trưởng nhanh nhất trong tuần",
            "icon": "🔥",
            "badge": "Tuần hot"
        },
        "full": {
            "title": "Bảng Hoàn Thành (完本榜)",
            "desc": "Các bộ truyện đã kết thúc trọn vẹn đỉnh cao nhất",
            "icon": "🏆",
            "badge": "Đã full"
        },
    }

    MIRRORS = [
        "https://www.69shuba.com",
        "https://www.69shuba.cx",
        "https://www.69xinshu.com"
    ]

    # Curated Multi-Genre Catalog covering Vietnamese and Chinese sources
    CATALOG = [
        # Tiên Hiệp (cat: 2)
        {
            "orig": "凡人修仙传", "trans": "Phàm Nhân Tu Tiên",
            "author": "忘语", "trans_author": "Vong Ngữ",
            "cat": 2, "cat_vn": "Tiên Hiệp", "status": "全本", "status_vn": "Hoàn thành",
            "cover": "https://cdn.cdnshu.com/files/article/image/1/1296/1296s.jpg",
            "url": "https://www.69shuba.com/book/1296.htm",
            "desc": "Một thiếu niên bình phàm bước vào giang hồ tu tiên hiểm ác. Không có thiên phú dị bẩm, chỉ bằng tâm tính kiên định và bình nhỏ thần bí, từng bước vấn đỉnh tiên đạo trường sinh.",
            "latest": "Chương 2446: Đại kết cục",
            "sources": ["tangthuvien", "truyenfull", "featured", "biquge"],
            "ranks": {"hot": 1, "vote": 3, "reward": 8, "new": 90, "week": 4, "full": 1}
        },
        {
            "orig": "仙逆", "trans": "Tiên Nghịch",
            "author": "耳根", "trans_author": "Nhĩ Căn",
            "cat": 2, "cat_vn": "Tiên Hiệp", "status": "全本", "status_vn": "Hoàn thành",
            "cover": "https://cdn.cdnshu.com/files/article/image/53/53029/53029s.jpg",
            "url": "https://www.69shuba.com/book/53029.htm",
            "desc": "Thuận vi phàm, nghịch vi tiên, chích tại trung gian nhất niệm gian. Vương Lâm thiếu niên chất phác mang theo Hạt Châu Nghịch Thiên bước lên con đường tu chân đẫm máu.",
            "latest": "Chương 2088: Đại kết cục",
            "sources": ["tangthuvien", "truyenfull", "biquge", "featured"],
            "ranks": {"hot": 5, "vote": 2, "reward": 6, "new": 88, "week": 3, "full": 3}
        },
        {
            "orig": "剑来（1-42册）精校版", "trans": "Kiếm Lai",
            "author": "烽火戏诸侯", "trans_author": "Phong Hỏa Hí Chư Hầu",
            "cat": 2, "cat_vn": "Tiên Hiệp", "status": "连载", "status_vn": "Đang ra",
            "cover": "https://cdn.cdnshu.com/files/article/image/53/53884/53884s.jpg",
            "url": "https://www.69shuba.com/book/53884.htm",
            "desc": "Đại thiên thế giới, vô kỳ bất hữu. Trần Bình An thiếu niên nghèo khó tại Ly Châu Động Thiên, lưng đeo trường kiếm, một kiếm chém khai thiên môn, tuần thị nhân gian.",
            "latest": "Chương mới nhất đang cập nhật",
            "sources": ["tangthuvien", "truyenfull", "featured"],
            "ranks": {"hot": 1, "vote": 1, "reward": 1, "new": 10, "week": 1, "full": 99}
        },
        {
            "orig": "蛊真人", "trans": "Cổ Chân Nhân",
            "author": "蛊真人", "trans_author": "Cổ Chân Nhân",
            "cat": 2, "cat_vn": "Tiên Hiệp", "status": "连载", "status_vn": "Đang ra",
            "cover": "https://cdn.cdnshu.com/files/article/image/1/1364/1364s.jpg",
            "url": "https://www.69shuba.com/book/1364.htm",
            "desc": "Người là vạn vật chi linh, Cổ là thiên địa chi tinh. Phương Nguyên ma đầu chuyển thế 500 năm về trước, mang theo Xuân Thu Thiền từng bước đạp lên ma đạo vô thượng, duy ta độc tôn.",
            "latest": "Chương 2334: Đại kết cục",
            "sources": ["tangthuvien", "featured", "truyenfull"],
            "ranks": {"hot": 2, "vote": 3, "reward": 2, "new": 80, "week": 2, "full": 99}
        },
        {
            "orig": "牧神记", "trans": "Mục Thần Ký",
            "author": "宅猪", "trans_author": "Trạch Trư",
            "cat": 2, "cat_vn": "Tiên Hiệp", "status": "全本", "status_vn": "Hoàn thành",
            "cover": "https://cdn.cdnshu.com/files/article/image/28/28446/28446s.jpg",
            "url": "https://www.69shuba.com/book/28446.htm",
            "desc": "Đại Khư tàn lão thôn, chín vị tàn tật nuôi lớn một đứa trẻ Tần Mục. Thiếu niên xuất sơn, lấy phàm thể phá thần ma, mục dưỡng chư thiên thần phật.",
            "latest": "Chương 1827: Đại kết cục",
            "sources": ["tangthuvien", "truyenfull", "featured"],
            "ranks": {"hot": 3, "vote": 4, "reward": 4, "new": 82, "week": 3, "full": 5}
        },
        {
            "orig": "诛仙", "trans": "Tru Tiên",
            "author": "萧鼎", "trans_author": "Tiêu Đỉnh",
            "cat": 2, "cat_vn": "Tiên Hiệp", "status": "全本", "status_vn": "Hoàn thành",
            "cover": "https://cdn.cdnshu.com/files/article/image/41/41439/41439s.jpg",
            "url": "https://www.69shuba.com/book/41439.htm",
            "desc": "Thiên địa bất nhân dĩ vạn vật vi sô cẩu. Thiếu niên Trương Tiểu Phàm bình phàm bước vào Thanh Vân Môn, mối tình khắc cốt ghi tâm cùng Bích Dao và Lục Tuyết Kỳ.",
            "latest": "Chương 258: Đại kết cục",
            "sources": ["tangthuvien", "truyenfull", "biquge"],
            "ranks": {"hot": 6, "vote": 2, "reward": 7, "new": 95, "week": 5, "full": 2}
        },
        {
            "orig": "光阴之外", "trans": "Quang Âm Chi Ngoại",
            "author": "耳根", "trans_author": "Nhĩ Căn",
            "cat": 2, "cat_vn": "Tiên Hiệp", "status": "连载", "status_vn": "Đang ra",
            "cover": "https://cdn.cdnshu.com/files/article/image/51/51256/51256s.jpg",
            "url": "https://www.69shuba.com/book/51256.htm",
            "desc": "Thiên địa là một ván cờ, chúng sinh là quân cờ. Hứa Thanh thiếu niên từ trong đống đổ nát quật khởi, tranh mệnh cùng trời đất, trảm thần diệt ma.",
            "latest": "Chương mới nhất đang cập nhật",
            "sources": ["tangthuvien", "featured"],
            "ranks": {"hot": 1, "vote": 2, "reward": 1, "new": 1, "week": 1, "full": 99}
        },
        {
            "orig": "道诡异仙", "trans": "Đạo Quỷ Dị Tiên",
            "author": "狐尾的笔", "trans_author": "Hồ Vĩ Đích Bút",
            "cat": 2, "cat_vn": "Tiên Hiệp", "status": "全本", "status_vn": "Hoàn thành",
            "cover": "https://cdn.cdnshu.com/files/article/image/44/44812/44812s.jpg",
            "url": "https://www.69shuba.com/book/44812.htm",
            "desc": "Quỷ dị tu tiên, chân giả khó phân. Lý Hỏa Vượng điên cuồng giữa hai thế giới bệnh viện tâm thần và tu tiên tà đạo đầy quỷ dị kinh hoàng.",
            "latest": "Chương 1026: Đại kết cục",
            "sources": ["featured", "tangthuvien"],
            "ranks": {"hot": 4, "vote": 3, "reward": 2, "new": 70, "week": 2, "full": 8}
        },
        {
            "orig": "一念永恒", "trans": "Nhất Niệm Vĩnh Hằng",
            "author": "耳根", "trans_author": "Nhĩ Căn",
            "cat": 2, "cat_vn": "Tiên Hiệp", "status": "全本", "status_vn": "Hoàn thành",
            "cover": "https://cdn.cdnshu.com/files/article/image/24/24745/24745s.jpg",
            "url": "https://www.69shuba.com/book/24745.htm",
            "desc": "Bạch Tiểu Thuần một lòng sợ chết, chỉ mong trường sinh bất tử nhưng lại khuấy đảo tông môn gà bay chó sủa, nghịch chuyển càn khôn tiên giới.",
            "latest": "Chương 1314: Đại kết cục",
            "sources": ["tangthuvien", "truyenfull", "biquge"],
            "ranks": {"hot": 8, "vote": 1, "reward": 5, "new": 85, "week": 9, "full": 4}
        },
        {
            "orig": "赤心巡天", "trans": "Xích Tâm Tuần Thiên",
            "author": "情何以甚", "trans_author": "Tình Hà Dĩ Thậm",
            "cat": 2, "cat_vn": "Tiên Hiệp", "status": "连载", "status_vn": "Đang ra",
            "cover": "https://cdn.cdnshu.com/files/article/image/51/51265/51265s.jpg",
            "url": "https://www.69shuba.com/book/51265.htm",
            "desc": "Thời đại sơn hà tráng lệ, tiên đạo vạn cổ. Thiếu niên ôm ấp xích tử chi tâm, từ trong máu lửa hận thù đạp lên con đường trường sinh, kiếm chỉ cửu thiên, tuần thiên vấn đạo.",
            "latest": "Chương 1140: Đang cập nhật",
            "sources": ["tangthuvien", "featured"],
            "ranks": {"hot": 4, "vote": 5, "reward": 2, "new": 1, "week": 2, "full": 99}
        },
        {
            "orig": "阵问长生", "trans": "Trận Vấn Trường Sinh",
            "author": "观虚", "trans_author": "Quan Hư",
            "cat": 2, "cat_vn": "Tiên Hiệp", "status": "连载", "status_vn": "Đang ra",
            "cover": "https://cdn.cdnshu.com/files/article/image/48/48273/48273s.jpg",
            "url": "https://www.69shuba.com/book/48273.htm",
            "desc": "Tu giới cửu châu, tông môn độc quyền, tu sĩ tầng đáy khốn cùng. Mặc Họa trời sinh thể nhược nhưng nhờ Đạo Bi vô thượng trong thức hải, đốn ngộ thiên đạo trận pháp kinh thiên động địa.",
            "latest": "Chương mới nhất đang cập nhật",
            "sources": ["tangthuvien", "featured"],
            "ranks": {"hot": 2, "vote": 9, "reward": 4, "new": 2, "week": 1, "full": 99}
        },
        {
            "orig": "没钱修什么仙？", "trans": "Hết Tiền Tu Tiên Gì?",
            "author": "秃笔", "trans_author": "Ngốc Bút",
            "cat": 2, "cat_vn": "Tiên Hiệp", "status": "连载", "status_vn": "Đang ra",
            "cover": "https://cdn.cdnshu.com/files/article/image/85/85122/85122s.jpg",
            "url": "https://www.69shuba.com/book/85122.htm",
            "desc": "Tu tiên cũng cần tư bản! Thiếu niên nghèo kiết xác xuyên không vào tu tiên giới, lấy thương đạo nhập tiên đạo, dùng linh thạch đập tan cường địch.",
            "latest": "Chương 480: Đang cập nhật",
            "sources": ["tangthuvien", "featured"],
            "ranks": {"hot": 10, "vote": 14, "reward": 7, "new": 3, "week": 5, "full": 99}
        },

        # Huyền Huyễn (cat: 1)
        {
            "orig": "斗破苍穹", "trans": "Đấu Phá Thương Khung",
            "author": "天蚕土豆", "trans_author": "Thiên Tằm Thổ Đậu",
            "cat": 1, "cat_vn": "Huyền Huyễn", "status": "全本", "status_vn": "Hoàn thành",
            "cover": "https://cdn.cdnshu.com/files/article/image/1/1384/1384s.jpg",
            "url": "https://www.69shuba.com/book/1384.htm",
            "desc": "Ba mươi năm Hà Đông, ba mươi năm Hà Tây, đừng khinh thiếu niên nghèo! Tiêu Viêm từ thiên tài biến thành phế vật, nhờ Dược Lão thức tỉnh, thu thập dị hỏa xưng bá Đấu Khí Đại Lục.",
            "latest": "Chương 1641: Đại kết cục",
            "sources": ["tangthuvien", "truyenfull", "biquge"],
            "ranks": {"hot": 3, "vote": 1, "reward": 9, "new": 95, "week": 7, "full": 2}
        },
        {
            "orig": "诡秘之主", "trans": "Chúa Tể Bí Ẩn",
            "author": "爱潜水的乌贼", "trans_author": "Ái Tiềm Thủy Đích Ô Tặc",
            "cat": 1, "cat_vn": "Huyền Huyễn", "status": "全本", "status_vn": "Hoàn thành",
            "cover": "https://cdn.cdnshu.com/files/article/image/29/29590/29590s.jpg",
            "url": "https://www.69shuba.com/book/29590.htm",
            "desc": "Hơi nước và máy móc cuồn cuộn sóng trào, sương mù lịch sử và bóng tối bao phủ. Từ trong bí ẩn tỉnh lại, chàng trai thức tỉnh nắm giữ sức mạnh Thầy Bói, xưng danh 'Ngu Giả' viết nên huyền thoại.",
            "latest": "Chương 1417: Đại kết cục",
            "sources": ["tangthuvien", "truyenfull", "featured", "biquge"],
            "ranks": {"hot": 1, "vote": 4, "reward": 1, "new": 80, "week": 1, "full": 5}
        },
        {
            "orig": "帝霸", "trans": "Đế Bá",
            "author": "厌笔萧生", "trans_author": "Yếm Bút Tiêu Sinh",
            "cat": 1, "cat_vn": "Huyền Huyễn", "status": "连载", "status_vn": "Đang ra",
            "cover": "https://cdn.cdnshu.com/files/article/image/51/51851/51851s.jpg",
            "url": "https://www.69shuba.com/book/51851.htm",
            "desc": "Năm xưa nuôi quạ đen xưng danh Lý Thất Dạ, qua ngàn vạn năm dạy dỗ vô số Tiên Đế, nay thu hồi chân thân tái nhập cửu giới vô địch thiên hạ.",
            "latest": "Chương 6100: Đang cập nhật",
            "sources": ["tangthuvien", "truyenfull"],
            "ranks": {"hot": 7, "vote": 6, "reward": 3, "new": 15, "week": 6, "full": 99}
        },
        {
            "orig": "太古龙象诀", "trans": "Thái Cổ Long Tượng Quyết",
            "author": "旺仔老馒头", "trans_author": "Vượng Tử Lão Man Đầu",
            "cat": 1, "cat_vn": "Huyền Huyễn", "status": "连载", "status_vn": "Đang ra",
            "cover": "https://cdn.cdnshu.com/files/article/image/29/29766/29766s.jpg",
            "url": "https://www.69shuba.com/book/29766.htm",
            "desc": "Thái Cổ thời đại, Long Tượng tung hoành, trấn áp chư thiên thần ma. Lâm Phong thiếu niên quật khởi tu luyện Thái Cổ Long Tượng Quyết, chém thần tru tiên.",
            "latest": "Chương 8500: Đang cập nhật",
            "sources": ["tangthuvien", "truyenfull"],
            "ranks": {"hot": 11, "vote": 8, "reward": 4, "new": 12, "week": 8, "full": 99}
        },
        {
            "orig": "斗罗大陆", "trans": "Đấu La Đại Lục",
            "author": "唐家三少", "trans_author": "Đường Gia Tam Thiếu",
            "cat": 1, "cat_vn": "Huyền Huyễn", "status": "全本", "status_vn": "Hoàn thành",
            "cover": "https://cdn.cdnshu.com/files/article/image/1/1399/1399s.jpg",
            "url": "https://www.69shuba.com/book/1399.htm",
            "desc": "Đường Môn ngoại môn đệ tử Đường Tam vì học trộm tuyệt học mà nhảy vực tạ tội, xuyên không đến Đấu La Đại Lục. Thức tỉnh song sinh Võ Hồn Phế Võ Hồn Lam Ngân Thảo cùng Hạo Thiên Chùy, từng bước thành Thần.",
            "latest": "Chương 336: Đại kết cục",
            "sources": ["tangthuvien", "truyenfull", "biquge"],
            "ranks": {"hot": 2, "vote": 1, "reward": 8, "new": 90, "week": 3, "full": 1}
        },
        {
            "orig": "完美世界", "trans": "Hoàn Mỹ Thế Giới",
            "author": "辰东", "trans_author": "Thần Đông",
            "cat": 1, "cat_vn": "Huyền Huyễn", "status": "全本", "status_vn": "Hoàn thành",
            "cover": "https://cdn.cdnshu.com/files/article/image/5/5277/5277s.jpg",
            "url": "https://www.69shuba.com/book/5277.htm",
            "desc": "Một hạt bụi có thể lấp biển, một cọng cỏ chém hết nhật nguyệt tinh thần. Thạch Hạo thiếu niên nghịch thiên quật khởi, độc đoán vạn cổ.",
            "latest": "Chương 2014: Đại kết cục",
            "sources": ["tangthuvien", "truyenfull", "featured"],
            "ranks": {"hot": 3, "vote": 2, "reward": 5, "new": 85, "week": 2, "full": 3}
        },
        {
            "orig": "遮天", "trans": "Già Thiên",
            "author": "辰东", "trans_author": "Thần Đông",
            "cat": 1, "cat_vn": "Huyền Huyễn", "status": "全本", "status_vn": "Hoàn thành",
            "cover": "https://cdn.cdnshu.com/files/article/image/1/1463/1463s.jpg",
            "url": "https://www.69shuba.com/book/1463.htm",
            "desc": "Cửu Long Kéo Quan tài rơi xuống Thái Sơn, mở ra một vũ trụ mênh mông vô tận. Diệp Phàm mang Hoang Cổ Thánh Thể nghịch thiên tu hành, phá toái hư không, vấn đỉnh Thiên Đế.",
            "latest": "Chương 1822: Đại kết cục",
            "sources": ["tangthuvien", "truyenfull", "featured"],
            "ranks": {"hot": 4, "vote": 3, "reward": 6, "new": 87, "week": 4, "full": 4}
        },
        {
            "orig": "圣墟", "trans": "Thánh Khư",
            "author": "辰东", "trans_author": "Thần Đông",
            "cat": 1, "cat_vn": "Huyền Huyễn", "status": "全本", "status_vn": "Hoàn thành",
            "cover": "https://cdn.cdnshu.com/files/article/image/27/27203/27203s.jpg",
            "url": "https://www.69shuba.com/book/27203.htm",
            "desc": "Trong chỗ rách nát quật khởi, tại trong tĩnh mịch khôi phục. Thế giới biến dị, Sở Phong bước lên con đường tiến hóa vô địch.",
            "latest": "Chương 1650: Đại kết cục",
            "sources": ["tangthuvien", "truyenfull"],
            "ranks": {"hot": 6, "vote": 4, "reward": 7, "new": 80, "week": 6, "full": 10}
        },
        {
            "orig": "大主宰", "trans": "Đại Chúa Tể",
            "author": "天蚕土豆", "trans_author": "Thiên Tằm Thổ Đậu",
            "cat": 1, "cat_vn": "Huyền Huyễn", "status": "全本", "status_vn": "Hoàn thành",
            "cover": "https://cdn.cdnshu.com/files/article/image/53/53653/53653s.jpg",
            "url": "https://www.69shuba.com/book/53653.htm",
            "desc": "Đại thiên thế giới, nơi các vị diện giao thoa, vạn tộc mọc như nấm. Mục Trần thiếu niên Bắc Linh cảnh cưỡi Cửu U Minh Tước, chưởng khống Chúa Tể chi lộ.",
            "latest": "Chương 1551: Đại kết cục",
            "sources": ["tangthuvien", "truyenfull", "biquge"],
            "ranks": {"hot": 5, "vote": 3, "reward": 4, "new": 88, "week": 5, "full": 6}
        },
        {
            "orig": "武动乾坤", "trans": "Vũ Động Càn Khôn",
            "author": "天蚕土豆", "trans_author": "Thiên Tằm Thổ Đậu",
            "cat": 1, "cat_vn": "Huyền Huyễn", "status": "全本", "status_vn": "Hoàn thành",
            "cover": "https://cdn.cdnshu.com/files/article/image/1/1274/1274s.jpg",
            "url": "https://www.69shuba.com/book/1274.htm",
            "desc": "Tu luyện một đường, chính là cướp đoạt thiên địa tạo hóa. Lâm Động thiếu niên Thanh Dương trấn nhặt được Thạch Phù thần bí, nghịch thiên cải mệnh, trấn áp dị ma.",
            "latest": "Chương 1307: Đại kết cục",
            "sources": ["tangthuvien", "truyenfull", "biquge"],
            "ranks": {"hot": 7, "vote": 5, "reward": 6, "new": 91, "week": 7, "full": 7}
        },
        {
            "orig": "万古神帝", "trans": "Vạn Cổ Thần Đế",
            "author": "飞天鱼", "trans_author": "Phi Thiên Ngư",
            "cat": 1, "cat_vn": "Huyền Huyễn", "status": "连载", "status_vn": "Đang ra",
            "cover": "https://cdn.cdnshu.com/files/article/image/51/51254/51254s.jpg",
            "url": "https://www.69shuba.com/book/51254.htm",
            "desc": "Tám trăm năm trước, Minh Đế chi tử Trương Nhược Trần bị vị hôn thê Trì Dao công chúa giết chết. Tám trăm năm sau trọng sinh, vị hôn thê năm xưa đã thành đệ nhất Nữ Hoàng.",
            "latest": "Chương 4200: Đang cập nhật",
            "sources": ["tangthuvien", "truyenfull", "featured"],
            "ranks": {"hot": 2, "vote": 2, "reward": 2, "new": 10, "week": 2, "full": 99}
        },
        {
            "orig": "万相之王", "trans": "Vạn Tương Chi Vương",
            "author": "天蚕土豆", "trans_author": "Thiên Tằm Thổ Đậu",
            "cat": 1, "cat_vn": "Huyền Huyễn", "status": "连载", "status_vn": "Đang ra",
            "cover": "https://cdn.cdnshu.com/files/article/image/43/43616/43616s.jpg",
            "url": "https://www.69shuba.com/book/43616.htm",
            "desc": "Thiên địa có vạn tướng, Lý Lạc trời sinh không tướng nhưng mang theo ba đạo nguyên tướng cung, từng bước quật khởi xưng vương.",
            "latest": "Chương 1280: Đang cập nhật",
            "sources": ["tangthuvien", "featured"],
            "ranks": {"hot": 3, "vote": 3, "reward": 3, "new": 2, "week": 3, "full": 99}
        },
        {
            "orig": "御兽从零分开始", "trans": "Ngự Thú Từ Điểm 0 Bắt Đầu",
            "author": "宝石猫", "trans_author": "Bảo Thạch Miêu",
            "cat": 1, "cat_vn": "Huyền Huyễn", "status": "连载", "status_vn": "Đang ra",
            "cover": "https://cdn.cdnshu.com/files/article/image/43/43484/43484s.jpg",
            "url": "https://www.69shuba.com/book/43484.htm",
            "desc": "Kỳ thi thử mô phỏng toàn trường tiến bộ rõ rệt, chỉ có bạn học thi 0 điểm kéo tụt điểm bình quân lớp học! Kiều Tang mang theo bảng ngự thú, từ điểm 0 bắt đầu trở thành Ngự Thú Sư huyền thoại.",
            "latest": "Chương 1600: Đang cập nhật",
            "sources": ["tangthuvien", "featured"],
            "ranks": {"hot": 1, "vote": 2, "reward": 1, "new": 1, "week": 1, "full": 99}
        },
        {
            "orig": "雪中悍刀行（张若昀、李庚希主演）", "trans": "Tuyết Trung Hãn Đao Hành",
            "author": "烽火戏诸侯", "trans_author": "Phong Hỏa Hí Chư Hầu",
            "cat": 1, "cat_vn": "Huyền Huyễn", "status": "全本", "status_vn": "Hoàn thành",
            "cover": "https://cdn.cdnshu.com/files/article/image/53/53760/53760s.jpg",
            "url": "https://www.69shuba.com/book/53760.htm",
            "desc": "Bắc Lương thế tử Từ Phượng Niên giả dạng hoàn khố, trải qua ngàn dặm du lịch giang hồ, gánh vác 30 vạn thiết kỵ Bắc Lương, một đao kháng cự cả thiên hạ.",
            "latest": "Chương 990: Đại kết cục",
            "sources": ["tangthuvien", "truyenfull", "featured"],
            "ranks": {"hot": 4, "vote": 2, "reward": 5, "new": 86, "week": 4, "full": 8}
        },

        # Ngôn Tình (cat: 3)
        {
            "orig": "天医凤九", "trans": "Thiên Y Phượng Cửu",
            "author": "凤炅", "trans_author": "Phượng Cảo",
            "cat": 3, "cat_vn": "Ngôn Tình", "status": "全本", "status_vn": "Hoàn thành",
            "cover": "https://cdn.cdnshu.com/files/article/image/29/29673/29673s.jpg",
            "url": "https://www.69shuba.com/book/29673.htm",
            "desc": "Nàng là thủ lĩnh y độc thế giới ngầm hiện đại, xuyên không thành thiên kim phế vật bị hủy dung hủy đan điền. Phượng hoàng niết bàn, một bộ hồng y kinh diễm thiên hạ.",
            "latest": "Chương 5219: Đại kết cục",
            "sources": ["truyenfull", "tangthuvien"],
            "ranks": {"hot": 6, "vote": 2, "reward": 10, "new": 92, "week": 5, "full": 6}
        },
        {
            "orig": "神医九小姐", "trans": "Thần Y Cửu Tiểu Thư",
            "author": "豆喵喵", "trans_author": "Đậu Miêu Miêu",
            "cat": 3, "cat_vn": "Ngôn Tình", "status": "全本", "status_vn": "Hoàn thành",
            "cover": "https://cdn.cdnshu.com/files/article/image/45/45447/45447s.jpg",
            "url": "https://www.69shuba.com/book/45447.htm",
            "desc": "Đặc công quân y hàng đầu xuyên qua làm cửu tiểu thư bao cỏ. Cầm ngân châm cứu vạn người, luyện thần đan chấn động tứ hải, được đế tôn sủng ái vô tận.",
            "latest": "Chương 3200: Đại kết cục",
            "sources": ["truyenfull", "tangthuvien"],
            "ranks": {"hot": 9, "vote": 3, "reward": 11, "new": 91, "week": 10, "full": 7}
        },

        # Đô Thị (cat: 9)
        {
            "orig": "万族之劫", "trans": "Vạn Tộc Chi Kiếp",
            "author": "老鹰吃小鸡", "trans_author": "Lão Ưng Cật Tiểu Kê",
            "cat": 9, "cat_vn": "Đô Thị", "status": "全本", "status_vn": "Hoàn thành",
            "cover": "https://cdn.cdnshu.com/files/article/image/30/30966/30966s.jpg",
            "url": "https://www.69shuba.com/book/30966.htm",
            "desc": "Chư thiên vạn tộc vây hãm nhân tộc. Tô Vũ từ Nam Nguyên quật khởi, một cây bút đồ sát thiên kiêu vạn tộc, mở ra kỷ nguyên văn minh nhân đạo vô địch.",
            "latest": "Chương 970: Đại kết cục",
            "sources": ["featured", "tangthuvien", "truyenfull"],
            "ranks": {"hot": 2, "vote": 5, "reward": 2, "new": 87, "week": 2, "full": 8}
        },
        {
            "orig": "我所有职业，天赋全是神级？", "trans": "Toàn Bộ Nghề Nghiệp Đều Thần Cấp",
            "author": "行陆苍穹", "trans_author": "Hành Lục Thương Khung",
            "cat": 9, "cat_vn": "Đô Thị", "status": "连载", "status_vn": "Đang ra",
            "cover": "https://cdn.cdnshu.com/files/article/image/90/90509/90509s.jpg",
            "url": "https://www.69shuba.com/book/90509.htm",
            "desc": "Mỗi lần thăng cấp nghề nghiệp đều nhận một thiên phú Thần Cấp. Làm pháp sư được kỹ năng vô hạn, làm dược sư được thuốc thần tiên, xưng bá dị giới đô thị.",
            "latest": "Chương 650: Đang cập nhật",
            "sources": ["tangthuvien", "featured"],
            "ranks": {"hot": 12, "vote": 7, "reward": 6, "new": 1, "week": 3, "full": 99}
        },

        # Lịch Sử (cat: 4)
        {
            "orig": "大奉打更人", "trans": "Đại Phụng Đả Canh Nhân",
            "author": "卖报小郎君", "trans_author": "Mại Báo Tiểu Lang Quân",
            "cat": 4, "cat_vn": "Lịch Sử", "status": "全本", "status_vn": "Hoàn thành",
            "cover": "https://cdn.cdnshu.com/files/article/image/31/31477/31477s.jpg",
            "url": "https://www.69shuba.com/book/31477.htm",
            "desc": "Hứa Thất An tốt nghiệp trường cảnh sát xuyên không đến vương triều Đại Phụng, gia nhập Đả Canh Nhân ty phá giải các kỳ án cung đình, trảm yêu trừ ma, phong lưu thiên hạ.",
            "latest": "Chương 800: Đại kết cục",
            "sources": ["featured", "tangthuvien", "truyenfull"],
            "ranks": {"hot": 3, "vote": 2, "reward": 3, "new": 86, "week": 3, "full": 9}
        },

        # Võng Du & Khoa Huyễn (cat: 5, 6)
        {
            "orig": "全职高手", "trans": "Toàn Chức Cao Thủ",
            "author": "蝴蝶蓝", "trans_author": "Hồ Điệp Lam",
            "cat": 5, "cat_vn": "Võng Du", "status": "全本", "status_vn": "Hoàn thành",
            "cover": "https://cdn.cdnshu.com/files/article/image/1/1155/1155s.jpg",
            "url": "https://www.69shuba.com/book/1155.htm",
            "desc": "Diệp Tu – tuyển thủ đẳng cấp giáo khoa bị trục xuất khỏi câu lạc bộ, bắt đầu lại từ khu 10 Vinh Diệu với món vũ khí tự chế Ô Thiên Cơ, quay lại đỉnh vinh quang.",
            "latest": "Chương 1728: Đại kết cục",
            "sources": ["biquge", "tangthuvien", "truyenfull", "featured"],
            "ranks": {"hot": 4, "vote": 1, "reward": 7, "new": 89, "week": 6, "full": 10}
        },
        {
            "orig": "全职法师", "trans": "Toàn Chức Pháp Sư",
            "author": "乱", "trans_author": "Loạn",
            "cat": 5, "cat_vn": "Võng Du", "status": "全本", "status_vn": "Hoàn thành",
            "cover": "https://cdn.cdnshu.com/files/article/image/19/19313/19313s.jpg",
            "url": "https://www.69shuba.com/book/19313.htm",
            "desc": "Tỉnh lại sau giấc ngủ, thế giới đổi khác thành thế giới ma pháp. Mạc Phàm thức tỉnh song hệ Lôi Hỏa kinh thiên, từng bước trở thành Pháp Thần thủ hộ nhân loại.",
            "latest": "Chương 3200: Đại kết cục",
            "sources": ["tangthuvien", "truyenfull", "biquge"],
            "ranks": {"hot": 6, "vote": 4, "reward": 8, "new": 93, "week": 8, "full": 11}
        },
        {
            "orig": "吞噬星空", "trans": "Thôn Phệ Tinh Không",
            "author": "我吃西红柿", "trans_author": "Ngã Cật Tây Hồng Thị",
            "cat": 6, "cat_vn": "Khoa Huyễn", "status": "全本", "status_vn": "Hoàn thành",
            "cover": "https://cdn.cdnshu.com/files/article/image/1/1448/1448s.jpg",
            "url": "https://www.69shuba.com/book/1448.htm",
            "desc": "Hậu tận thế quái thú hoành hành, La Phong từ thiếu niên bình dân quật khởi, bước ra tinh cầu bao la, đoạt xá Kim Giác Cự Thú, xưng bá vũ trụ ngân hà.",
            "latest": "Chương 1482: Đại kết cục",
            "sources": ["tangthuvien", "truyenfull", "biquge"],
            "ranks": {"hot": 5, "vote": 3, "reward": 5, "new": 94, "week": 4, "full": 12}
        },

        # Đồng Nhân & Huyền Nghi (cat: 8, 7)
        {
            "orig": "神秘复苏", "trans": "Thần Bí Phục Tô",
            "author": "佛前献花", "trans_author": "Phật Tiền Hiến Hoa",
            "cat": 7, "cat_vn": "Huyền Nghi", "status": "全本", "status_vn": "Hoàn thành",
            "cover": "https://cdn.cdnshu.com/files/article/image/51/51340/51340s.jpg",
            "url": "https://www.69shuba.com/book/51340.htm",
            "desc": "Năm trọc ác thế, quỷ dị sống lại. Quỷ không thể bị giết, chỉ có thể dùng quỷ đối phó quỷ. Dương Gian bước lên con đường ngự quỷ cầu sinh.",
            "latest": "Chương 1600: Đại kết cục",
            "sources": ["featured", "tangthuvien"],
            "ranks": {"hot": 7, "vote": 6, "reward": 1, "new": 84, "week": 5, "full": 13}
        },
        {
            "orig": "霍格沃茨的学习面板", "trans": "Bảng Học Tập Hogwarts",
            "author": "林曦遇鹿", "trans_author": "Lâm Hi Ngộ Lộc",
            "cat": 8, "cat_vn": "Đồng Nhân", "status": "连载", "status_vn": "Đang ra",
            "cover": "https://cdn.cdnshu.com/files/article/image/90/90442/90442s.jpg",
            "url": "https://www.69shuba.com/book/90442.htm",
            "desc": "Xuyên không đến thế giới Harry Potter, mang theo bảng thuộc tính học tập ma pháp, từng bước trở thành pháp sư vĩ đại nhất trường Hogwarts.",
            "latest": "Chương 850: Đang cập nhật",
            "sources": ["tangthuvien", "featured"],
            "ranks": {"hot": 8, "vote": 10, "reward": 3, "new": 2, "week": 2, "full": 99}
        },
        {
            "orig": "火影：人在木叶，我叫漩涡面麻", "trans": "Naruto: Người Tại Làng Lá, Ta Tên Uzumaki Menma",
            "author": "西星的落", "trans_author": "Tây Tinh Đích Lạc",
            "cat": 8, "cat_vn": "Đồng Nhân", "status": "连载", "status_vn": "Đang ra",
            "cover": "https://cdn.cdnshu.com/files/article/image/90/90460/90460s.jpg",
            "url": "https://www.69shuba.com/book/90460.htm",
            "desc": "Đồng nhân Naruto: Hắc hóa phiên bản Menma chưởng khống Cửu Vĩ, phá tan âm mưu Nhẫn giới, xây dựng lại trật tự Làng Lá.",
            "latest": "Chương 420: Đang cập nhật",
            "sources": ["tangthuvien"],
            "ranks": {"hot": 9, "vote": 11, "reward": 9, "new": 4, "week": 7, "full": 99}
        }
    ]

    def __init__(self):
        self.session = requests.Session(impersonate="chrome124")
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept-Language": "zh-CN,zh;q=0.9,en-US;q=0.8,en;q=0.7",
        })
        self._cache: Dict[str, Dict] = {}
        self._cache_ttl = 900  # 15 minutes
        self.data_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
        self.disk_cache_file = os.path.join(self.data_dir, "rankings_cache.json")
        self._load_disk_cache()

    def _load_disk_cache(self):
        if os.path.exists(self.disk_cache_file):
            try:
                with open(self.disk_cache_file, "r", encoding="utf-8") as f:
                    self._cache = json.load(f)
            except Exception:
                self._cache = {}

    def _save_disk_cache(self):
        try:
            os.makedirs(self.data_dir, exist_ok=True)
            with open(self.disk_cache_file, "w", encoding="utf-8") as f:
                json.dump(self._cache, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def get_meta(self) -> Dict:
        return {
            "sources": [
                {"id": k, **v} for k, v in self.SOURCES.items()
            ],
            "types": [
                {"id": k, **v} for k, v in self.TYPES.items()
            ],
            "categories": [
                {"id": k, **v} for k, v in self.CATEGORIES.items()
            ],
            "statuses": [
                {"id": k, **v} for k, v in self.STATUSES.items()
            ]
        }

    def get_rankings(
        self,
        source: str = "tangthuvien",
        ranking_type: str = "hot",
        category: int = 0,
        status: int = 0,
        page: int = 1,
        force_refresh: bool = False
    ) -> RankingResponse:
        if source not in self.SOURCES:
            source = "metruyenchu"

        if source == "69shu":
            return self._get_69shu_rankings(ranking_type, category, status, page, force_refresh)
        elif source == "metruyenchu":
            return self._get_metruyenchu_rankings(ranking_type, category, status, page, force_refresh)
        else:
            return self._get_catalog_rankings(source, ranking_type, category, status, force_refresh)

    def _get_catalog_rankings(
        self,
        source: str,
        ranking_type: str,
        category: int,
        status: int,
        force_refresh: bool = False
    ) -> RankingResponse:
        cache_key = f"{source}_{ranking_type}_{category}_{status}"
        now_ts = time.time()

        if not force_refresh and cache_key in self._cache:
            entry = self._cache[cache_key]
            if now_ts - entry.get("timestamp", 0) < self._cache_ttl:
                data = entry["data"]
                return RankingResponse(**{**data, "is_cached": True})

        # Filter catalog by source
        filtered = [b for b in self.CATALOG if source in b.get("sources", [])]

        # Filter by category if requested
        if category > 0:
            filtered = [b for b in filtered if b.get("cat") == category]

        # Filter by status if requested
        if status == 1:
            filtered = [b for b in filtered if b.get("status_vn") == "Hoàn thành"]
        elif status == 2:
            filtered = [b for b in filtered if b.get("status_vn") == "Đang ra"]

        # Sort dynamically by the requested ranking_type
        if ranking_type == "latest":
            def get_latest_order(b):
                m = re.search(r"/(\d+)", b.get("url", ""))
                return int(m.group(1)) if m else 0
            filtered.sort(key=get_latest_order, reverse=True)
        else:
            def get_rank_weight(b):
                ranks = b.get("ranks", {})
                return ranks.get(ranking_type, 50)
            filtered.sort(key=get_rank_weight)

        # Build items
        items: List[RankingItem] = []
        for idx, b in enumerate(filtered, 1):
            if ranking_type == "latest":
                hot_metric = f"Mới đăng: {b.get('latest', 'Mới nhất')[:18]}"
            elif ranking_type == "vote":
                hot_metric = f"Top {idx} Đề cử"
            elif ranking_type == "reward":
                hot_metric = f"Top {idx} Phong vân"
            elif ranking_type == "new":
                hot_metric = f"Top {idx} Mới nổi"
            elif ranking_type == "week":
                hot_metric = f"Top {idx} Tuần"
            elif ranking_type == "full":
                hot_metric = f"Top {idx} Đã Full"
            else:
                hot_metric = f"Top {idx} Lượt đọc"

            items.append(RankingItem(
                rank=idx,
                original_title=b["orig"],
                translated_title=b["trans"],
                author=b["author"],
                translated_author=b["trans_author"],
                cover_url=b["cover"],
                url=b["url"],
                status=b["status"],
                status_vn=b["status_vn"],
                category=b.get("cat_vn", "Tiểu thuyết"),
                category_vn=b.get("cat_vn", "Tiểu thuyết"),
                description=b["desc"],
                translated_description=b["desc"],
                latest_chapter=b["latest"],
                translated_latest_chapter=b["latest"],
                hot_metric=hot_metric
            ))

        src_info = self.SOURCES.get(source, self.SOURCES["tangthuvien"])
        type_info = self.TYPES.get(ranking_type, self.TYPES["hot"])
        cat_info = self.CATEGORIES.get(category, self.CATEGORIES[0])
        status_info = self.STATUSES.get(status, self.STATUSES[0])

        now_str = datetime.now().strftime("%H:%M:%S %d/%m/%Y")
        resp_data = RankingResponse(
            source=source,
            source_name=src_info["name"],
            ranking_type=ranking_type,
            ranking_title=f"{type_info['title']} - {src_info['name']}",
            category_id=category,
            category_name=cat_info["vn"],
            status_id=status,
            status_name=status_info["vn"],
            updated_at=now_str,
            is_cached=False,
            total=len(items),
            items=items
        )

        self._cache[cache_key] = {
            "timestamp": now_ts,
            "data": resp_data.model_dump()
        }
        self._save_disk_cache()
        return resp_data

    def _get_metruyenchu_rankings(
        self,
        ranking_type: str = "hot",
        category: int = 0,
        status: int = 0,
        page: int = 1,
        force_refresh: bool = False
    ) -> RankingResponse:
        cache_key = f"metruyenchu_{ranking_type}_{category}_{status}_{page}"
        now_ts = time.time()

        if not force_refresh and cache_key in self._cache:
            entry = self._cache[cache_key]
            if now_ts - entry.get("timestamp", 0) < self._cache_ttl:
                data = entry["data"]
                return RankingResponse(**{
                    **data,
                    "source": "metruyenchu",
                    "source_name": self.SOURCES["metruyenchu"]["name"],
                    "is_cached": True
                })

        # Category mapping for MeTruyenChu
        cat_slug_map = {
            1: "huyen-huyen",
            2: "tien-hiep",
            3: "ngon-tinh",
            4: "lich-su",
            5: "tro-choi",
            6: "khoa-huyen",
            7: "huyen-nghi",
            8: "dong-nhan",
            9: "do-thi",
            11: "xuyen-qua",
        }

        # Determine target URL
        if category in cat_slug_map:
            target_url = f"https://metruyenchu.co/danh-sach/{cat_slug_map[category]}"
        elif ranking_type == "vote":
            target_url = "https://metruyenchu.co/xep-hang/yeu-thich"
        elif ranking_type in ["reward", "review"]:
            target_url = "https://metruyenchu.co/xep-hang/danh-gia"
        elif ranking_type == "latest":
            target_url = "https://metruyenchu.co/danh-sach/truyen-moi"
        elif ranking_type == "full":
            target_url = "https://metruyenchu.co/danh-sach/truyen-full"
        elif ranking_type == "new":
            target_url = "https://metruyenchu.co/xep-hang"
        else:
            target_url = "https://metruyenchu.co/xep-hang/luot-doc"

        # Fetch HTML from MeTruyenChu
        html = None
        try:
            resp = self.session.get(target_url, timeout=12)
            if resp.status_code == 200 and len(resp.content) > 1000:
                html = resp.text
        except Exception as e:
            print(f"[RankingsService] MeTruyenChu fetch error: {e}")

        if not html:
            if cache_key in self._cache:
                data = self._cache[cache_key]["data"]
                return RankingResponse(**{
                    **data,
                    "source": "metruyenchu",
                    "source_name": self.SOURCES["metruyenchu"]["name"],
                    "is_cached": True,
                    "notice": "Đang hiển thị bản lưu gần nhất (mạng MeTruyenChu đang bận)."
                })
            fallback_resp = self._get_catalog_rankings("featured", ranking_type, category, status)
            fallback_resp.notice = "Đang hiển thị danh sách tuyển chọn do nguồn MeTruyenChu tạm thời bận."
            return fallback_resp

        # Parse novel list from HTML
        soup = BeautifulSoup(html, "html.parser")
        novel_map = {}
        order = []
        for a in soup.find_all("a", href=lambda h: h and h.startswith("/truyen/") and not "/chuong-" in h):
            href = a["href"]
            if href not in novel_map:
                novel_map[href] = {"title": "", "cover": None, "author": "Chưa rõ", "cat": "Tiểu thuyết", "desc": ""}
                order.append(href)

            img = a.find("img")
            if img and img.get("src") and ("ttyapi" in img["src"] or "cover" in img["src"] or "jpg" in img["src"] or "webp" in img["src"]):
                novel_map[href]["cover"] = img["src"]

            t = a.get_text(strip=True)
            if t and len(t) > len(novel_map[href]["title"]):
                novel_map[href]["title"] = t
                p = a.find_parent("div")
                if p:
                    if not novel_map[href]["cover"]:
                        p_img = p.find("img", src=lambda s: s and ("ttyapi" in s or "cover" in s or "jpg" in s or "webp" in s))
                        if p_img:
                            novel_map[href]["cover"] = p_img["src"]
                    aut = p.find("a", href=lambda h: h and "/tac-gia/" in h)
                    if aut:
                        novel_map[href]["author"] = aut.get_text(strip=True)
                    ct = p.find("a", href=lambda h: h and "/danh-sach/" in h)
                    if ct:
                        novel_map[href]["cat"] = ct.get_text(strip=True)
                    dsc = p.find(["span", "p"], class_=lambda c: c and "line-clamp" in c)
                    if dsc:
                        novel_map[href]["desc"] = dsc.get_text(strip=True)

        items: List[RankingItem] = []
        for idx, href in enumerate(order, 1):
            info = novel_map[href]
            if not info["title"] or len(info["title"]) < 2:
                continue

            full_novel_url = f"https://metruyenchu.co{href}"

            if ranking_type == "latest":
                hot_metric = "Mới cập nhật"
            elif ranking_type == "vote":
                hot_metric = f"Top {idx} Yêu thích"
            elif ranking_type in ["reward", "review"]:
                hot_metric = f"Top {idx} Đánh giá cao"
            elif ranking_type == "new":
                hot_metric = f"Top {idx} Mới nổi"
            else:
                hot_metric = f"Top {idx} Lượt đọc"

            items.append(RankingItem(
                rank=idx,
                original_title=info["title"],
                translated_title=info["title"],
                author=info["author"],
                translated_author=info["author"],
                cover_url=info["cover"] or "/assets/icon-192.png",
                url=full_novel_url,
                status="Đang ra",
                status_vn="Đang ra",
                category=info["cat"],
                category_vn=info["cat"],
                description=info["desc"] or f"Tiểu thuyết hot trên MeTruyenChu: {info['title']}",
                translated_description=info["desc"] or f"Tiểu thuyết hot trên MeTruyenChu: {info['title']}",
                latest_chapter="Mới nhất",
                translated_latest_chapter="Mới nhất",
                hot_metric=hot_metric
            ))

        src_info = self.SOURCES["metruyenchu"]
        type_info = self.TYPES.get(ranking_type, self.TYPES["hot"])
        cat_info = self.CATEGORIES.get(category, self.CATEGORIES[0])
        status_info = self.STATUSES.get(status, self.STATUSES[0])

        now_str = datetime.now().strftime("%H:%M:%S %d/%m/%Y")
        resp_data = RankingResponse(
            source="metruyenchu",
            source_name=src_info["name"],
            ranking_type=ranking_type,
            ranking_title=f"{type_info['title']} - {src_info['name']}",
            category_id=category,
            category_name=cat_info["vn"],
            status_id=status,
            status_name=status_info["vn"],
            updated_at=now_str,
            is_cached=False,
            total=len(items),
            items=items
        )

        self._cache[cache_key] = {
            "timestamp": now_ts,
            "data": resp_data.model_dump()
        }
        self._save_disk_cache()
        return resp_data

    def _build_url_69shu(self, mirror: str, r_type: str, category: int, status: int, page: int = 1) -> str:
        if r_type == "latest":
            return f"{mirror}/last.html"
        elif r_type == "vote":
            return f"{mirror}/novels/allvote_{category}_{status}_{page}.htm"
        elif r_type == "reward":
            if category == 0 and status == 0:
                return f"{mirror}/novels/allvote_0_2_{page}.htm"
            return f"{mirror}/novels/allvote_{category}_2_{page}.htm"
        elif r_type == "full":
            return f"{mirror}/novels/monthvisit_{category}_1_{page}.htm"
        elif r_type == "new":
            if category == 0 and status == 0 and page == 1:
                return mirror
            return f"{mirror}/novels/monthvisit_{category}_2_{page}.htm"
        elif r_type == "week":
            if category == 0 and status == 0 and page == 1:
                return mirror
            return f"{mirror}/novels/allvote_{category}_0_{page}.htm"
        else:
            return f"{mirror}/novels/monthvisit_{category}_{status}_{page}.htm"

    def _get_69shu_rankings(
        self,
        ranking_type: str = "hot",
        category: int = 0,
        status: int = 0,
        page: int = 1,
        force_refresh: bool = False
    ) -> RankingResponse:
        cache_key = f"69shu_{ranking_type}_{category}_{status}_{page}"
        now_ts = time.time()

        if not force_refresh and cache_key in self._cache:
            entry = self._cache[cache_key]
            if now_ts - entry.get("timestamp", 0) < self._cache_ttl:
                data = entry["data"]
                return RankingResponse(**{
                    **data,
                    "source": "69shu",
                    "source_name": self.SOURCES["69shu"]["name"],
                    "is_cached": True
                })

        html = None
        used_url = ""
        for mirror in self.MIRRORS:
            target_url = self._build_url_69shu(mirror, ranking_type, category, status, page)
            try:
                resp = self.session.get(target_url, timeout=10)
                if resp.status_code == 200 and len(resp.content) > 1000:
                    used_url = target_url
                    try:
                        html = resp.content.decode("gbk")
                    except UnicodeDecodeError:
                        try:
                            html = resp.content.decode("utf-8")
                        except Exception:
                            html = resp.text
                    break
            except Exception:
                continue

        if not html:
            if cache_key in self._cache:
                data = self._cache[cache_key]["data"]
                return RankingResponse(**{
                    **data,
                    "source": "69shu",
                    "source_name": self.SOURCES["69shu"]["name"],
                    "is_cached": True,
                    "notice": "Đang hiển thị bản lưu gần nhất (mạng nguồn truyện đang phản hồi chậm)."
                })
            fallback_resp = self._get_catalog_rankings("featured", ranking_type, category, status)
            fallback_resp.notice = "Đang hiển thị danh sách tuyển chọn do nguồn mạng tạm thời bận."
            return fallback_resp

        # Parse HTML
        try:
            soup = BeautifulSoup(html, "html.parser")
            parsed_items: List[RankingItem] = []
            type_info = self.TYPES.get(ranking_type, self.TYPES["hot"])
            cat_info = self.CATEGORIES.get(category, self.CATEGORIES[0])
            status_info = self.STATUSES.get(status, self.STATUSES[0])
            is_homepage = any(used_url.rstrip("/").endswith(m.rstrip("/")) for m in self.MIRRORS) or used_url.endswith("/index.html")

            if ranking_type == "latest":
                rank = 1
                seen_bids = set()
                for li in soup.find_all("li"):
                    book_a = li.find("a", href=re.compile(r"/book/(\d+)"))
                    if not book_a:
                        continue
                    b_id_match = re.search(r"/book/(\d+)", book_a.get("href", ""))
                    if not b_id_match:
                        continue
                    bid = b_id_match.group(1)
                    if bid in seen_bids:
                        continue
                    seen_bids.add(bid)

                    sub = bid[:len(bid)-3] if len(bid) > 3 else "0"
                    cover = f"https://cdn.cdnshu.com/files/article/image/{sub}/{bid}/{bid}s.jpg"
                    
                    tit = book_a.get_text(strip=True)
                    if not tit or any(k in tit for k in ["首页", "书架", "榜单", "小说"]):
                        continue

                    chap_a = li.find("a", href=re.compile(r"/txt/"))
                    chap_text = chap_a.get_text(strip=True) if chap_a else "Chương mới nhất"
                    time_span = li.find("span")
                    time_str = time_span.get_text(strip=True) if time_span else "Vừa xong"

                    trans_tit = vietphrase_service.translate_title(tit)
                    trans_chap = vietphrase_service.translate_chapter_title(chap_text)
                    
                    parsed_items.append(RankingItem(
                        rank=rank,
                        original_title=tit,
                        translated_title=trans_tit,
                        author="Tác giả mới",
                        translated_author="Tác giả mới",
                        cover_url=cover,
                        url=f"https://www.69shuba.com/book/{bid}.htm",
                        status="连载",
                        status_vn="Đang ra",
                        category="Mới Cập Nhật",
                        category_vn="Mới Đăng",
                        description=f"Chương mới nhất: {trans_chap} ({chap_text}) - Vừa cập nhật lúc {time_str}.",
                        translated_description=f"Chương mới nhất: {trans_chap} ({chap_text}) - Vừa cập nhật lúc {time_str}.",
                        latest_chapter=chap_text,
                        translated_latest_chapter=trans_chap,
                        hot_metric=f"⚡ Cập nhật: {time_str}"
                    ))
                    rank += 1
                    if len(parsed_items) >= 30:
                        break

            elif is_homepage and ranking_type in ["new", "week"]:
                target_kw = "新书" if ranking_type == "new" else "点击"
                for b in soup.select(".mybox-index"):
                    t_el = b.select_one(".mytitle")
                    if t_el and target_kw in t_el.text:
                        for idx, a in enumerate(b.select("ul li a"), 1):
                            href = a.get("href", "")
                            b_id_match = re.search(r"/book/(\d+)", href)
                            if not b_id_match:
                                continue
                            bid = b_id_match.group(1)
                            sub = bid[:len(bid)-3] if len(bid) > 3 else "0"
                            cover = f"https://cdn.cdnshu.com/files/article/image/{sub}/{bid}/{bid}s.jpg"
                            tit_el = a.select_one(".ranktit")
                            tit = tit_el.text.strip() if tit_el else a.text.strip()
                            status_span = a.select_one(".rank_right span")
                            st = status_span.text.strip() if status_span else "连载"
                            
                            trans_tit = vietphrase_service.translate_title(tit)
                            metric = f"Top {idx} Tân Thư" if ranking_type == "new" else f"Top {idx} Tuần"
                            status_vn = "Hoàn thành" if "全" in st else "Đang ra"

                            parsed_items.append(RankingItem(
                                rank=idx,
                                original_title=tit,
                                translated_title=trans_tit,
                                author="69Shuba VIP",
                                translated_author="69Shuba VIP",
                                cover_url=cover,
                                url=f"https://www.69shuba.com/book/{bid}.htm",
                                status=st,
                                status_vn=status_vn,
                                category="Hot Trend",
                                category_vn="Thịnh Hành",
                                description=f"Tác phẩm {tit} đang lọt top bảng xếp hạng thời gian thực.",
                                translated_description=f"Tác phẩm {trans_tit} ({tit}) đang lọt top bảng xếp hạng thịnh hành thời gian thực.",
                                latest_chapter="Mới nhất",
                                translated_latest_chapter="Chương mới nhất",
                                hot_metric=metric
                            ))
                        break
            
            if not parsed_items:
                items = soup.select(".listright ul li, .listright li")
                if not items:
                    items = soup.select(".listbox ul li, .row li")

                for idx, li in enumerate(items, 1):
                    h3_a = li.select_one("h3 a") or li.select_one("a.imgbox") or li.select_one("a")
                    if not h3_a:
                        continue

                    orig_title = h3_a.text.strip()
                    if not orig_title or orig_title in ["首页", "上一页", "下一页", "排行榜"]:
                        continue

                    novel_url = h3_a.get("href", "")
                    if novel_url and not novel_url.startswith("http"):
                        novel_url = urljoin("https://www.69shuba.com", novel_url)

                    img = li.select_one("img")
                    cover_url = ""
                    if img:
                        cover_url = img.get("data-src") or img.get("src") or ""
                        if cover_url and not cover_url.startswith("http"):
                            cover_url = urljoin("https://www.69shuba.com", cover_url)

                    labels = [lb.text.strip() for lb in li.select(".labelbox label, .labelbox span")]
                    author = labels[0] if len(labels) > 0 else "Chưa rõ"
                    raw_status = labels[1] if len(labels) > 1 else ("全本" if ranking_type == "full" else "连载")
                    raw_category = labels[2] if len(labels) > 2 else cat_info["zh"]

                    desc_el = li.select_one("ol.ellipsis_2, .intro, p")
                    desc = desc_el.text.strip() if desc_el else ""

                    zxzj = li.select_one(".zxzj p, .zxzj")
                    latest_chap = zxzj.text.strip() if zxzj else ""

                    trans_title = vietphrase_service.translate_title(orig_title)
                    trans_author = vietphrase_service.translate_title(author)
                    trans_desc = vietphrase_service.translate_text(desc[:180])
                    trans_latest = vietphrase_service.translate_chapter_title(latest_chap) if latest_chap else None

                    status_vn = "Hoàn thành" if "全本" in raw_status or "完本" in raw_status else "Đang ra"
                    cat_vn = cat_info["vn"]
                    if raw_category and raw_category != "全部":
                        cat_vn = vietphrase_service.translate_text(raw_category).strip()

                    if ranking_type == "vote":
                        hot_metric = f"Top {idx} Đề cử"
                    elif ranking_type == "reward":
                        hot_metric = f"Top {idx} Phong Vân"
                    elif ranking_type == "week":
                        hot_metric = f"Top {idx} Tuần"
                    elif ranking_type == "new":
                        hot_metric = f"Top {idx} Mới nổi"
                    elif ranking_type == "full":
                        hot_metric = f"Top {idx} Đã Full"
                    else:
                        hot_metric = f"Top {idx} Lượt đọc"

                    parsed_items.append(RankingItem(
                        rank=idx,
                        original_title=orig_title,
                        translated_title=trans_title,
                        author=author,
                        translated_author=trans_author,
                        cover_url=cover_url,
                        url=novel_url,
                        status=raw_status,
                        status_vn=status_vn,
                        category=raw_category,
                        category_vn=cat_vn,
                        description=desc,
                        translated_description=trans_desc,
                        latest_chapter=latest_chap,
                        translated_latest_chapter=trans_latest,
                        hot_metric=hot_metric
                    ))

            now_str = datetime.now().strftime("%H:%M:%S %d/%m/%Y")
            resp_data = RankingResponse(
                source="69shu",
                source_name=self.SOURCES["69shu"]["name"],
                ranking_type=ranking_type,
                ranking_title=f"{type_info['title']} - 69Shuba Live",
                category_id=category,
                category_name=cat_info["vn"],
                status_id=status,
                status_name=status_info["vn"],
                updated_at=now_str,
                is_cached=False,
                total=len(parsed_items),
                items=parsed_items
            )

            self._cache[cache_key] = {
                "timestamp": now_ts,
                "data": resp_data.model_dump()
            }
            self._save_disk_cache()
            return resp_data

        except Exception as e:
            fallback_resp = self._get_catalog_rankings("featured", ranking_type, category, status)
            fallback_resp.notice = f"Dữ liệu bản lưu (lỗi: {str(e)[:40]})"
            return fallback_resp


rankings_service = RankingsService()
