"""
Seed command — CGV cinemas + Vietnamese movies 2015-2026 + showtimes.
Usage: python manage.py seed_data
"""

import random
import string
from datetime import datetime, date, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils import timezone

from cinema.models import Cinema, CinemaHall, Seat, SeatCategory, Movie, Showtime


# ─────────────────────────── RAW DATA ───────────────────────────

CGV_CINEMAS = [
    ("CGV Vincom Center Đồng Khởi", "Tầng 3, Vincom Center, 72 Lê Thánh Tôn, Q.1", "Hồ Chí Minh"),
    ("CGV Aeon Mall Bình Tân", "Tầng 3, Aeon Mall Bình Tân, 1 Đường số 17A, Q.Bình Tân", "Hồ Chí Minh"),
    ("CGV Crescent Mall", "Tầng 4, Crescent Mall, 101 Tôn Dật Tiên, Q.7", "Hồ Chí Minh"),
    ("CGV Vincom Thủ Đức", "Tầng 4, Vincom Thủ Đức, 216 Võ Văn Ngân, TP.Thủ Đức", "Hồ Chí Minh"),
    ("CGV Giga Mall Thủ Đức", "Tầng 5, Giga Mall, 240A Phạm Văn Đồng, TP.Thủ Đức", "Hồ Chí Minh"),
    ("CGV Vincom Mega Mall Royal City", "Tầng B1, Vincom Mega Mall, 72A Nguyễn Trãi, Thanh Xuân", "Hà Nội"),
    ("CGV Vincom Bà Triệu", "Tầng 6, Vincom Bà Triệu, 191 Bà Triệu, Hai Bà Trưng", "Hà Nội"),
    ("CGV Aeon Mall Long Biên", "Tầng 3, Aeon Mall Long Biên, 27 Cổ Linh, Long Biên", "Hà Nội"),
    ("CGV Hà Đông", "Tầng 5, Pandora City, Triều Khúc, Thanh Xuân", "Hà Nội"),
    ("CGV Vincom Plaza Nha Trang", "Tầng 3, Vincom Nha Trang, 44B Lê Thánh Tôn", "Khánh Hòa"),
    ("CGV Vincom Đà Nẵng", "Tầng 4, Vincom Plaza, 910A Ngô Quyền, Sơn Trà", "Đà Nẵng"),
    ("CGV Lotte Đà Nẵng", "Tầng 5, Lotte Mart Đà Nẵng, 6 Nại Nam, Hải Châu", "Đà Nẵng"),
    ("CGV Vincom Cần Thơ", "Tầng 4, Vincom Cần Thơ, 209 Trần Hưng Đạo, Ninh Kiều", "Cần Thơ"),
    ("CGV Gigamall Đồng Nai", "Tầng 2, Vincom Biên Hòa, Đường 30/4, TP. Biên Hòa", "Đồng Nai"),
    ("CGV Vincom Huế", "Tầng 4, Vincom Plaza Huế, 15 Hùng Vương, TP.Huế", "Thừa Thiên Huế"),
    ("CGV Vincom Hải Phòng", "Tầng 4, Vincom Plaza, 250A Lạch Tray, Ngô Quyền", "Hải Phòng"),
    ("CGV Lotte Mart Vũng Tàu", "Tầng 3, Lotte Mart, 22 Hoàng Hoa Thám, TP.Vũng Tàu", "Bà Rịa - Vũng Tàu"),
    ("CGV Vincom Bình Dương", "Tầng 4, Vincom Plaza, 208 Đại lộ Bình Dương, TP.Thủ Dầu Một", "Bình Dương"),
    ("CGV Aeon Mall Hà Đông", "Tầng 3, Aeon Mall Hà Đông, Dương Nội, Hà Đông", "Hà Nội"),
    ("CGV Vincom Quảng Ngãi", "Tầng 4, Vincom Plaza, 02 Hùng Vương, TP.Quảng Ngãi", "Quảng Ngãi"),
]

VIETNAMESE_MOVIES = [
    # 2015
    ("Tôi Thấy Hoa Vàng Trên Cỏ Xanh", 2015, "Tâm lý, Gia đình", "Victor Vũ", "Thiện Nhân, Tường Vi, Trịnh Thịnh", 120, "P",
     "Câu chuyện về tình anh em và tuổi thơ tươi đẹp ở làng quê miền Trung Việt Nam.",
     "https://www.youtube.com/watch?v=dQw4w9WgXcQ", True),
    ("Em Là Bà Nội Của Anh", 2015, "Hài, Gia đình", "Phan Gia Nhật Linh", "Miu Lê, Ngô Kiến Huy, Hứa Vĩ Văn", 102, "P",
     "Bà nội 70 tuổi bỗng hóa thân thành cô gái 20 và trải qua những cuộc phiêu lưu thú vị.",
     "https://www.youtube.com/watch?v=dQw4w9WgXcQ", True),
    ("Truy Sát", 2015, "Hành động, Tội phạm", "Dustin Nguyễn", "Dustin Nguyễn, Trọng Hiếu", 95, "C16",
     "Một cảnh sát chìm phải đối mặt với băng đảng nguy hiểm trong thành phố.",
     "", False),
    ("Ngôi Nhà Trong Hẻm", 2015, "Kinh dị", "Lê Văn Kiệt", "Lan Phương, Quang Tuấn", 88, "C18",
     "Một gia đình chuyển đến ngôi nhà cũ và phát hiện những bí ẩn kinh hoàng.",
     "", False),

    # 2016
    ("Lật Mặt", 2016, "Hành động, Hài", "Lý Hải", "Lý Hải, Kiều Linh, Huỳnh Đông", 100, "C13",
     "Câu chuyện hài hước về một gia đình với những tình huống dở khóc dở cười.",
     "https://www.youtube.com/watch?v=dQw4w9WgXcQ", False),
    ("Cô Hầu Gái", 2016, "Tâm lý, Tình cảm", "Trọng Trinh", "Nhã Phương, Hứa Vĩ Văn", 90, "C13",
     "Cuộc tình ngang trái giữa tiểu thư nhà giàu và chàng trai bình dân.",
     "", False),
    ("Tấm Cám: Chuyện Chưa Kể", 2016, "Cổ tích, Hành động", "Ngô Thanh Vân", "Ngô Thanh Vân, Lan Ngọc, Jun Phạm", 115, "C13",
     "Phiên bản hiện đại của truyện cổ tích Tấm Cám với nhiều pha hành động mãn nhãn.",
     "https://www.youtube.com/watch?v=dQw4w9WgXcQ", True),
    ("Ông Ngoại Tuổi 30", 2016, "Hài, Gia đình", "Đức Thịnh", "Trấn Thành, Elly Trần", 100, "P",
     "Người đàn ông 70 tuổi hóa thân thành chàng trai 30 và học cách sống hiện đại.",
     "", False),

    # 2017
    ("Cô Ba Sài Gòn", 2017, "Tâm lý, Lịch sử", "Ngô Thanh Vân, Kay Nguyễn", "Ninh Dương Lan Ngọc, Ngô Thanh Vân, Diễm My 9x", 110, "P",
     "Câu chuyện về tà áo dài Việt Nam và tình yêu với văn hóa truyền thống.",
     "https://www.youtube.com/watch?v=dQw4w9WgXcQ", True),
    ("Lật Mặt 2: Phim Trường", 2017, "Hài, Hành động", "Lý Hải", "Lý Hải, Mạc Văn Khoa, Kiều Linh", 105, "C13",
     "Phần 2 của Lật Mặt với bối cảnh phim trường đầy bất ngờ.",
     "https://www.youtube.com/watch?v=dQw4w9WgXcQ", False),
    ("Gái Già Lắm Chiêu", 2017, "Hài, Lãng mạn", "Nam Cito, Bảo Nhân", "Ninh Dương Lan Ngọc, Mỹ Tâm, Thúy Diễm", 100, "P",
     "Cuộc đua tranh giữa các cô gái ở một resort sang trọng.",
     "", False),
    ("Em Chưa 18", 2017, "Hài, Tình cảm", "Lê Thanh Sơn", "Kaity Nguyễn, Will", 100, "C13",
     "Chuyện tình lãng mạn giữa cô gái 17 tuổi và chàng trai đã trưởng thành.",
     "https://www.youtube.com/watch?v=dQw4w9WgXcQ", True),

    # 2018
    ("Hai Phượng", 2018, "Hành động", "Lê Văn Kiệt", "Ngô Thanh Vân, Phan Thanh Nhiên, Phương Anh Đào", 98, "C16",
     "Câu chuyện về người mẹ một mình chiến đấu để cứu con gái bị bắt cóc.",
     "https://www.youtube.com/watch?v=dQw4w9WgXcQ", True),
    ("Siêu Sao Siêu Ngố", 2018, "Hài, Lãng mạn", "Võ Thanh Hòa", "Trấn Thành, Hari Won, Kiều Minh Tuấn", 98, "P",
     "Cặp đôi trái ngược phải cùng sống và nảy sinh tình cảm.",
     "", False),
    ("Chàng Vợ Của Em", 2018, "Hài, Tình cảm", "Vũ Ngọc Đãng", "Kiều Minh Tuấn, Kaity Nguyễn", 95, "C13",
     "Cuộc hôn nhân thử thách giữa hai con người hoàn toàn khác biệt.",
     "", False),
    ("Ở Đây Có Nắng", 2018, "Tình cảm, Gia đình", "Bùi Thạc Chuyên", "Nhã Phương, Dương Khắc Linh", 100, "P",
     "Câu chuyện cảm động về tình yêu và gia đình trong bối cảnh Sài Gòn.",
     "", False),
    ("Lật Mặt 3: Cát Nóng", 2018, "Hành động, Hài", "Lý Hải", "Lý Hải, Mạc Văn Khoa, Ốc Thanh Vân", 112, "C13",
     "Hành trình phiêu lưu tại vùng đất cát nóng với nhiều tình huống hồi hộp.",
     "https://www.youtube.com/watch?v=dQw4w9WgXcQ", False),

    # 2019
    ("Bố Già", 2019, "Hài, Gia đình", "Trấn Thành, Vũ Ngọc Đãng", "Trấn Thành, Tuấn Trần, Hạnh Thúy", 128, "P",
     "Câu chuyện cảm động về người cha chạy xe ôm và cậu con trai ở Sài Gòn.",
     "https://www.youtube.com/watch?v=dQw4w9WgXcQ", True),
    ("Mắt Biếc", 2019, "Tình cảm, Tâm lý", "Victor Vũ", "Trần Nghĩa, Trúc Anh, Kang Tae Oh", 115, "P",
     "Chuyện tình buồn bẽo và một chiều của Ngạn dành cho Hà Lan suốt mười mấy năm.",
     "https://www.youtube.com/watch?v=dQw4w9WgXcQ", True),
    ("Trạng Tí Phiêu Lưu Ký", 2019, "Hoạt hình, Gia đình", "Phan Thị Thu Hà", "Hoạt hình", 90, "P",
     "Cuộc phiêu lưu của cậu bé Trạng Tí thông minh trong thế giới cổ tích.",
     "", False),
    ("Gái Già Lắm Chiêu 3", 2019, "Hài, Tình cảm", "Nam Cito, Bảo Nhân", "Hồng Vân, Ninh Dương Lan Ngọc, Đức Thịnh", 108, "C13",
     "Phần 3 của thương hiệu Gái Già Lắm Chiêu với nhiều tình huống bất ngờ hơn.",
     "", False),
    ("Lật Mặt 4: Nhà Có Khách", 2019, "Hài, Hành động", "Lý Hải", "Lý Hải, Huy Khánh, Mạc Văn Khoa", 120, "C13",
     "Gia đình phải đối mặt với những vị khách lạ mặt đầy bí ẩn.",
     "https://www.youtube.com/watch?v=dQw4w9WgXcQ", False),

    # 2020
    ("Tiệc Trăng Máu", 2020, "Hài, Hồi hộp", "Nguyễn Quang Dũng", "Thu Trang, Tiến Luật, Kaity Nguyễn, Kiều Minh Tuấn", 102, "C13",
     "Bữa tiệc đặc biệt nơi mọi bí mật và mâu thuẫn được phơi bày.",
     "https://www.youtube.com/watch?v=dQw4w9WgXcQ", True),
    ("Chị Chị Em Em", 2020, "Tâm lý, Hành động", "Kathy Uyên", "Ngô Thanh Vân, Chi Pu", 106, "C16",
     "Câu chuyện về hai chị em cùng tranh giành quyền lực trong showbiz.",
     "https://www.youtube.com/watch?v=dQw4w9WgXcQ", False),
    ("Ma Da", 2020, "Kinh dị", "Nguyễn Hữu Tiến", "Phương Anh Đào, Isaac, Tuấn Trần", 95, "C18",
     "Nhóm bạn trẻ mắc kẹt trong khu rừng và đối mặt với thế lực siêu nhiên.",
     "", False),

    # 2021
    ("Bố Già (phim chiếu rạp)", 2021, "Hài, Gia đình", "Trấn Thành", "Trấn Thành, Tuấn Trần, Hạnh Thúy", 130, "P",
     "Phiên bản điện ảnh mở rộng của bộ phim Bố Già - câu chuyện cảm động về tình cha con.",
     "https://www.youtube.com/watch?v=dQw4w9WgXcQ", True),
    ("Lật Mặt 5: 48H", 2021, "Hành động, Hài", "Lý Hải", "Lý Hải, Mạc Văn Khoa, Huy Khánh, Võ Thành Tâm", 118, "C13",
     "48 giờ đầy kịch tính khi nhóm bạn phải giải quyết một vụ việc nguy hiểm.",
     "https://www.youtube.com/watch?v=dQw4w9WgXcQ", False),
    ("Truyền Thuyết Về Quán Tiên", 2021, "Kinh dị, Hồi hộp", "Đinh Tuấn Vũ", "Mai Thu Huyền, Quang Tuấn", 96, "C16",
     "Bí ẩn về ngôi quán cổ xưa trong rừng sâu và những câu chuyện rùng rợn.",
     "", False),
    ("Nghề Siêu Dễ", 2021, "Hài, Hành động", "Võ Thanh Hòa", "Trấn Thành, Thuý Ngân, Mạc Văn Khoa", 95, "C13",
     "Hành trình hài hước của hai thám tử nghiệp dư phá giải vụ án bí ẩn.",
     "", False),

    # 2022
    ("Nhà Bà Nữ", 2022, "Hài, Gia đình", "Trấn Thành", "Trấn Thành, Lê Giang, Tuấn Trần, Uyển Ân", 135, "P",
     "Câu chuyện về bà mẹ và ba cô con gái với những xung đột thế hệ hài hước.",
     "https://www.youtube.com/watch?v=dQw4w9WgXcQ", True),
    ("Lật Mặt 6: Tấm Vé Định Mệnh", 2022, "Hành động, Hài", "Lý Hải", "Lý Hải, Mạc Văn Khoa, Huy Khánh", 120, "C13",
     "Số phận của nhóm bạn thay đổi hoàn toàn vì một tấm vé số may mắn.",
     "https://www.youtube.com/watch?v=dQw4w9WgXcQ", False),
    ("Gái Già Lắm Chiêu 5", 2022, "Hài, Tình cảm", "Nam Cito, Bảo Nhân", "Ninh Dương Lan Ngọc, Isaac, Hồng Vân", 110, "C13",
     "Phần 5 của thương hiệu hài với nhiều tình huống mới mẻ và hối hả.",
     "", False),
    ("Kẻ Thứ Ba", 2022, "Tâm lý, Tình cảm", "Bảo Nhân", "Nhã Phương, Quang Tuấn, Lan Ngọc", 105, "C13",
     "Cuộc tình tay ba phức tạp trong thế giới người trẻ hiện đại.",
     "", False),
    ("Người Vợ Cuối Cùng", 2022, "Tâm lý, Lịch sử", "Victor Vũ", "Nhã Phương, Quang Tuấn, Thuý Diễm", 118, "C16",
     "Câu chuyện bi thương về người vợ cuối cùng của một quan lại thời phong kiến.",
     "https://www.youtube.com/watch?v=dQw4w9WgXcQ", True),

    # 2023
    ("Đất Rừng Phương Nam", 2023, "Phiêu lưu, Lịch sử", "Nguyễn Quang Dũng", "Hùng Thuận, Hứa Vĩ Văn, Tiến Luật", 140, "P",
     "Hành trình của cậu bé An trên con đường tìm cha giữa mảnh đất Nam Bộ năm xưa.",
     "https://www.youtube.com/watch?v=dQw4w9WgXcQ", True),
    ("Lật Mặt 7: Một Điều Ước", 2023, "Hài, Hành động", "Lý Hải", "Lý Hải, Mạc Văn Khoa, Trung Dũng, Thúy Diễm", 125, "C13",
     "Điều ước kỳ lạ dẫn nhóm bạn vào hành trình phiêu lưu đầy bất ngờ.",
     "https://www.youtube.com/watch?v=dQw4w9WgXcQ", False),
    ("Chị Dâu", 2023, "Tâm lý, Tình cảm", "Quang Huy", "Nhã Phương, Khánh Vân", 100, "C13",
     "Cuộc sống phức tạp và những hiểu lầm giữa chị dâu và em chồng.",
     "", False),
    ("Quý Cô Thừa Kế", 2023, "Hài, Lãng mạn", "Võ Thanh Hòa", "Midu, Hứa Vĩ Văn, Quang Sự", 105, "C13",
     "Cô gái bình thường bỗng thừa hưởng tài sản kếch xù và bước vào thế giới thượng lưu.",
     "", False),
    ("Lời Chào Hạnh Phúc", 2023, "Tâm lý, Gia đình", "Đặng Thái Huyền", "Xuân Hinh, Tự Long", 95, "P",
     "Câu chuyện ấm lòng về tình cảm gia đình và hành trình tìm lại hạnh phúc.",
     "", False),

    # 2024
    ("Mai", 2024, "Tình cảm, Tâm lý", "Trấn Thành", "Phương Anh Đào, Tuấn Trần, Hạnh Thúy, Trấn Thành", 135, "C13",
     "Câu chuyện tình yêu sâu sắc và bi thương của cô gái tên Mai trong cuộc đời đầy trắc trở.",
     "https://www.youtube.com/watch?v=dQw4w9WgXcQ", True),
    ("Lật Mặt 8", 2024, "Hành động, Hài", "Lý Hải", "Lý Hải, Mạc Văn Khoa, Huy Khánh", 128, "C13",
     "Phần 8 của thương hiệu Lật Mặt với nhiều cú twist đầy bất ngờ.",
     "https://www.youtube.com/watch?v=dQw4w9WgXcQ", False),
    ("Kẻ Ăn Hồn", 2024, "Kinh dị, Hồi hộp", "Trần Hữu Tấn", "Đoàn Thùy Trang, Quang Tuấn, Hoa Trần", 100, "C18",
     "Nỗi kinh hoàng ập đến ngôi làng nhỏ khi những người dân bắt đầu biến mất.",
     "https://www.youtube.com/watch?v=dQw4w9WgXcQ", False),
    ("Gặp Lại Chị Bầu", 2024, "Hài, Tình cảm", "Lý Minh Thắng", "Ngọc Nữ, Quang Tuấn, Lâm Vỹ Dạ", 100, "P",
     "Cuộc hội ngộ vui nhộn của những người bạn cũ sau nhiều năm xa cách.",
     "", False),
    ("Cám", 2024, "Kinh dị, Cổ tích", "Trần Hữu Tấn", "Lâm Thanh Mỹ, Rima Thanh Vy, Thúy Diễm", 105, "C18",
     "Phiên bản kinh dị của truyện cổ tích Tấm Cám khiến khán giả không khỏi rùng mình.",
     "https://www.youtube.com/watch?v=dQw4w9WgXcQ", True),

    # 2025
    ("Phương Quyến", 2025, "Tình cảm, Tâm lý", "Bùi Thạc Chuyên", "Phương Anh Đào, Quang Tuấn", 110, "C13",
     "Hành trình tìm lại bản thân của người phụ nữ hiện đại giữa dòng chảy cuộc sống.",
     "", True),
    ("Nhìn Lại Những Ngày Qua", 2025, "Tâm lý, Gia đình", "Victor Vũ", "Trần Nghĩa, Kaity Nguyễn", 118, "C13",
     "Câu chuyện cảm xúc về ký ức và tình yêu không bao giờ phai nhòa.",
     "", True),
    ("Bà Nội Thổi Lửa", 2025, "Hài, Hành động", "Võ Thanh Hòa", "Hồng Vân, Mạc Văn Khoa, Lê Lộc", 108, "P",
     "Bà nội bí ẩn thực ra là điệp viên và phải bảo vệ cháu trước thế lực đen tối.",
     "https://www.youtube.com/watch?v=dQw4w9WgXcQ", True),
    ("Làng Lạ", 2025, "Kinh dị, Hồi hộp", "Trần Hữu Tấn", "Thúy Diễm, Lâm Thanh Mỹ, Quang Tuấn", 95, "C18",
     "Nhóm du khách bị mắc kẹt trong ngôi làng kỳ lạ với những tập tục rùng rợn.",
     "", False),
    ("Lật Mặt 9", 2025, "Hành động, Hài", "Lý Hải", "Lý Hải, Mạc Văn Khoa, Huy Khánh, Ốc Thanh Vân", 130, "C13",
     "Hành trình gay cấn nhất của thương hiệu Lật Mặt với những bí mật cuối cùng được hé lộ.",
     "https://www.youtube.com/watch?v=dQw4w9WgXcQ", False),
    ("Thiên Thần Hộ Mệnh 2", 2025, "Kinh dị, Tâm lý", "Vic Ngo", "Đặng Thế Luân, Kaity Nguyễn", 100, "C16",
     "Sự quay trở lại ám ảnh của những thế lực siêu nhiên trong phần tiếp theo.",
     "", False),

    # 2026 - Sắp chiếu
    ("Chị Chị Em Em 3", 2026, "Hành động, Tâm lý", "Kathy Uyên", "Ngô Thanh Vân, Chi Pu, Hoa Trần", 110, "C16",
     "Cuộc chiến quyền lực tiếp tục căng thẳng hơn giữa hai chị em đối địch.",
     "", False),
    ("Môi Trường Sống", 2026, "Khoa học viễn tưởng, Hành động", "Lê Văn Kiệt", "Ngô Thanh Vân, Phan Gia Nhật Linh", 120, "C13",
     "Thế giới tương lai nơi con người phải chiến đấu để bảo vệ môi trường sống.",
     "", False),
    ("Ký Ức Của Biển", 2026, "Tình cảm, Phiêu lưu", "Victor Vũ", "Trần Nghĩa, Trúc Anh", 105, "P",
     "Chuyện tình lãng mạn trên những vùng biển đảo tuyệt đẹp của Việt Nam.",
     "", True),
]

SCREEN_TYPES = ["2D", "3D", "IMAX", "4DX", "Dolby Atmos"]


class Command(BaseCommand):
    help = 'Seed Vietnamese movies, CGV cinemas, halls, seats, and showtimes'

    def add_arguments(self, parser):
        parser.add_argument('--clear', action='store_true', help='Clear existing data before seeding')

    def handle(self, *args, **options):
        if options['clear']:
            self.stdout.write('🗑  Clearing existing data...')
            Showtime.objects.all().delete()
            Seat.objects.all().delete()
            CinemaHall.objects.all().delete()
            Cinema.objects.all().delete()
            Movie.objects.all().delete()
            SeatCategory.objects.all().delete()

        self._create_seat_categories()
        self._create_cinemas_and_halls()
        self._create_movies()
        self._create_showtimes()
        self._create_ticket_types()
        self.stdout.write(self.style.SUCCESS('\n✅ Seed data hoàn tất!\n'))

    # ─────────────────── SEAT CATEGORIES ───────────────────

    def _create_seat_categories(self):
        self.stdout.write('🪑 Tạo loại ghế...')
        categories = [
            ('Thường', 'FIXED', Decimal('0'), '#6B7280', 0),
            ('VIP', 'FIXED', Decimal('50000'), '#F59E0B', 1),
            ('Sweetbox', 'FIXED', Decimal('100000'), '#EC4899', 2),
        ]
        for name, mod_type, mod_val, color, order in categories:
            SeatCategory.objects.get_or_create(
                name=name,
                defaults=dict(
                    price_modifier_type=mod_type,
                    price_modifier_value=mod_val,
                    color_code=color,
                    display_order=order,
                )
            )
        self.stdout.write(f'   ✓ {SeatCategory.objects.count()} loại ghế')

    # ─────────────────── CINEMAS & HALLS ───────────────────

    def _create_cinemas_and_halls(self):
        self.stdout.write('🏟  Tạo rạp CGV và phòng chiếu...')
        std = SeatCategory.objects.get(name='Thường')
        vip = SeatCategory.objects.get(name='VIP')
        sweetbox = SeatCategory.objects.get(name='Sweetbox')

        hall_count = 0
        seat_count = 0

        for name, address, city in CGV_CINEMAS:
            cinema, _ = Cinema.objects.get_or_create(
                name=name,
                defaults=dict(address=address, city=city, phone='028-3636-xxxx', is_active=True)
            )

            # Each cinema gets 4-6 halls
            num_halls = random.randint(4, 6)
            for i in range(1, num_halls + 1):
                screen = SCREEN_TYPES[i % len(SCREEN_TYPES)]
                rows_count = random.choice([8, 10, 10, 12])
                cols_count = random.choice([12, 14, 14, 16])

                hall, created = CinemaHall.objects.get_or_create(
                    cinema=cinema,
                    name=f'Phòng {i}',
                    defaults=dict(
                        rows=rows_count, columns=cols_count,
                        screen_type=screen, is_active=True,
                        total_capacity=0,
                    )
                )
                if created:
                    self._generate_seats(hall, rows_count, cols_count, std, vip, sweetbox)
                    hall.update_capacity()
                    hall_count += 1
                    seat_count += hall.total_capacity

        self.stdout.write(f'   ✓ {Cinema.objects.count()} rạp, {hall_count} phòng, {seat_count} ghế')

    def _generate_seats(self, hall, rows, cols, std, vip, sweetbox):
        import string as _string
        letters = list(_string.ascii_uppercase)
        Seat.objects.filter(hall=hall).delete()
        bulk = []
        for y in range(rows):
            row_label = letters[y] if y < 26 else f"A{letters[y - 26]}"
            # Last 2 rows = VIP, first row = Sweetbox (loveseat), rest = Standard
            if y == 0:
                category = sweetbox
            elif y >= rows - 2:
                category = vip
            else:
                category = std
            for x in range(cols):
                bulk.append(Seat(
                    hall=hall,
                    category=category,
                    row_label=row_label,
                    seat_number=x + 1,
                    grid_x=x, grid_y=y,
                    is_active=True, is_aisle=False,
                ))
        Seat.objects.bulk_create(bulk)

    # ─────────────────── MOVIES ───────────────────

    def _create_movies(self):
        self.stdout.write('🎬 Tạo phim Việt Nam (2015-2026)...')
        today = date.today()

        for (title, year, genre, director, cast, duration, rating,
             description, trailer_url, is_featured) in VIETNAMESE_MOVIES:
            release = date(year, random.randint(1, 12), random.randint(1, 28))

            if release > today:
                status = Movie.Status.COMING_SOON
            elif (today - release).days > 90:
                status = Movie.Status.ENDED
            else:
                status = Movie.Status.NOW_SHOWING

            Movie.objects.get_or_create(
                title=title,
                defaults=dict(
                    original_title=title,
                    description=description,
                    duration_minutes=duration,
                    genre=genre,
                    director=director,
                    cast=cast,
                    release_date=release,
                    trailer_url=trailer_url,
                    status=status,
                    rating=rating,
                    language='Tiếng Việt',
                    is_featured=is_featured,
                    is_active=True,
                )
            )

        self.stdout.write(f'   ✓ {Movie.objects.count()} phim')

    # ─────────────────── SHOWTIMES ───────────────────

    def _create_showtimes(self):
        self.stdout.write('🗓  Tạo suất chiếu...')
        now_showing = list(Movie.objects.filter(status=Movie.Status.NOW_SHOWING))
        if not now_showing:
            self.stdout.write('   ⚠ Không có phim đang chiếu, bỏ qua suất chiếu.')
            return

        halls = list(CinemaHall.objects.filter(is_active=True).select_related('cinema'))
        base_prices = [75000, 85000, 90000, 95000, 100000, 120000, 150000]
        show_hours = [9, 11, 13, 15, 17, 19, 21]

        created = 0
        today = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)
        # Create showtimes for next 7 days
        for day_offset in range(7):
            day = today + timedelta(days=day_offset)
            # Pick a subset of halls for each day
            day_halls = random.sample(halls, min(len(halls), 30))
            for hall in day_halls:
                # Each hall gets 2-4 showtimes
                num_shows = random.randint(2, 4)
                chosen_hours = random.sample(show_hours, num_shows)
                chosen_hours.sort()
                for hour in chosen_hours:
                    movie = random.choice(now_showing)
                    start = day.replace(hour=hour, minute=random.choice([0, 15, 30]))
                    price = Decimal(str(random.choice(base_prices)))
                    try:
                        st = Showtime(
                            movie=movie, hall=hall,
                            start_time=start, base_price=price,
                            is_active=True,
                        )
                        st.full_clean()
                        st.save()
                        created += 1
                    except Exception:
                        pass  # Skip overlapping

        self.stdout.write(f'   ✓ {created} suất chiếu (7 ngày tới)')

    # ─────────────────── TICKET TYPES ───────────────────

    def _create_ticket_types(self):
        from bookings.models import TicketType
        self.stdout.write('🎟  Tạo loại vé...')
        types = [
            ('Người lớn', 'FIXED', Decimal('0'), False, 0),
            ('Học sinh / Sinh viên', 'FIXED', Decimal('20000'), True, 1),
            ('Trẻ em (dưới 13)', 'PERCENTAGE', Decimal('20'), False, 2),
            ('Người cao tuổi (trên 60)', 'FIXED', Decimal('30000'), True, 3),
            ('Combo Gia đình (3+)', 'FIXED', Decimal('50000'), False, 4),
        ]
        for name, dt, dv, req, order in types:
            TicketType.objects.get_or_create(
                name=name,
                defaults=dict(
                    discount_type=dt, discount_value=dv,
                    requires_verification=req, display_order=order,
                    is_active=True,
                )
            )
        self.stdout.write(f'   ✓ {5} loại vé')
