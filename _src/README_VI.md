# Trang studio: https://thanhpikachu-design.github.io/

Thư mục `StudioWebsite` là bản sao của kho GitHub công khai `thanhpikachu-design/thanhpikachu-design.github.io`.
GitHub Pages phát thẳng nhánh `main`, thư mục gốc. Đẩy lên là trang đổi sau khoảng 1 phút.

Trang này là trang gốc của tên miền, dùng để đăng ký Google AdSense. Các trang riêng của từng game
(`/<tên-game>-privacy/`) nằm ở kho khác và không bị thư mục này đụng tới.

## Cập nhật trang

Từ thư mục gốc `Android App`:

```powershell
powershell -File StudioWebsite\_src\publish.ps1 "Update Room Sort Cat links"
```

Script làm bốn việc: đọc lại hồ sơ Store và ảnh của từng game, hỏi xem link nào đã mở, dựng lại trang,
đẩy lên GitHub rồi so trang thật với thư mục này. Chỉ một game đổi thì thêm tên: `-Only room-sort-cat`.

Chạy tay từng bước:

```powershell
python StudioWebsite\_src\build.py --refresh room-sort-cat --check --links
node StudioWebsite\_src\check_pages.cjs          # cần máy chủ thử: python -m http.server 8191 --directory StudioWebsite
node StudioWebsite\_src\check_pages.cjs vn
node StudioWebsite\_src\check_pages.cjs vn catalogue
node StudioWebsite\_src\check_vn.cjs
python StudioWebsite\_src\build.py --verify      # sau khi đẩy
```

`check_pages.cjs` mở mọi trang ở 5 bề ngang, báo chữ tràn, một chữ rớt một mình xuống dòng cuối, ảnh không tải,
và chụp ảnh toàn trang để xem lại.

## Khi nào phải chạy

- Vừa phát hành xong một game Android (bản thử nghiệm kín được duyệt, hoặc lên công khai).
- Game có trang riêng hoặc bản chơi trên web mới.
- Đổi tên, mô tả, icon, ảnh bìa, ảnh chụp trên Store.

## Thêm hoặc sửa một game

Sửa `_src/games.json`. Mỗi game một mục, thứ tự trong tệp là thứ tự trên trang.
Chỉ **thêm** mục, không thay danh sách: game đang có trên trang mà biến mất khỏi tệp thì lệnh dựng dừng. Chủ máy bảo gỡ thật thì thêm `-Drop <slug>` vào `publish.ps1`.

| Mục | Ý nghĩa |
|---|---|
| `tier` | `featured`: một màn lớn và một trang riêng. `more`: ô nhỏ ở cuối. `hidden`: không lên trang. |
| `stage` | `dev`: chưa có trên Google Play. `closed`: đang thử nghiệm kín, có nút Google Play (người ngoài nhóm thử thấy 404). `public`: đã công khai. Link Store trả 200 thì trang tự ghi là đã công khai. |
| `dir` | Thư mục game trong `Android App`, hoặc `gh:chủ/kho` nếu mã nằm ở máy khác (Yarn Sort Scarf). |
| `site`, `web` | Trang riêng và bản chơi web. Chỉ hiện khi địa chỉ trả 200 ở lần `--check` gần nhất. |
| `playgama` | Trang game trên Playgama. Playgama đổi địa chỉ khi game vào danh mục chính thức, lúc đó sửa lại ở đây. |
| `noVi` | `true`: ẩn tại Việt Nam và trên bản tiếng Việt, kể cả khi đặt `"vn": "show"`. Dùng cho nhóm Đỏ, như Caro Nhà Mình. |
| `vn` | **Game mới để trống.** Game mặc định ẩn với khách Việt Nam, họ thấy thông báo và nút **Browse in English**. Chỉ cần một game ghi `"show"` là khách Việt Nam thấy đúng game đó, các game khác trông như bị xóa (đã xảy ra 02/01/2027 với ba game mới). `"show"` chỉ dành cho game đã công khai trên Google Play tại Việt Nam, lệnh dựng tự dừng nếu sai. Tiện ích mặc định hiện, đặt `"vn": "hide"` nếu cần ẩn. |

**Đầu trang chủ là lưới toàn bộ game** (chủ máy yêu cầu 25/12/2026): thấy hết mọi game ngay màn đầu, bấm game nào thì trang chạy xuống đúng game đó.
Lưới tự lấy mọi game `featured`, không phải sửa tay. Nút "Games" ở thanh trên đưa về lại lưới.

**Phim của game:** để ba tệp trong `playstore/video/trang_chu/` của game: `doan.mp4` (đoạn chạy im lặng, 960×540, khoảng 20 giây, 1 MB),
`phim.mp4` (trọn phim có tiếng, 1280×720, dưới 10 MB), `bia.webp` (ảnh chờ, 1280×720). Lần `--refresh` kế tiếp trang chủ và trang game tự có phim.
Kiểm bằng `node StudioWebsite/_src/check_film.mjs`. Mẫu lệnh cắt phim: xem WoolDragonLamb.

Tên, mô tả lấy từ `playstore/aso_store_listings_18_languages.json` của game (tiếng Anh và tiếng Việt).
Ảnh lấy từ `playstore/graphics/`: icon 512, ảnh bìa 1024×500, 4 ảnh điện thoại đầu. Không vẽ ảnh mới.

ZôPop đang để `hidden`: game có chủ đề uống bia rượu, Google xếp nội dung đó vào loại hạn chế quảng cáo.
Muốn hiện thì đổi `tier` thành `more`.

## Sửa chữ và giao diện

- Chữ của trang (tiếng Anh, tiếng Việt, trang Giới thiệu, Liên hệ, Quyền riêng tư): `_src/site_copy.py`.
- Giao diện: `_src/style.css`. Nền đen, chữ trắng đậm, mỗi game một màn, theo kiểu trang chủ voodoo.io.
- Không sửa tay các tệp HTML: lần dựng sau sẽ ghi đè.

Trang tiếng Việt dẫn đến danh mục qua nút **English**. Khách tại Việt Nam thấy thông báo mặc định
và có thể chọn **Browse in English** hoặc mở `https://thanhpikachu-design.github.io/?lbadmin=1`
để xem giới thiệu game. Lựa chọn được giữ trong thẻ đang mở. Trang ẩn Playgama cùng các liên kết
chơi và tải game chưa phát hành tại Việt Nam.

Trang xác định quốc gia theo địa chỉ IP, dùng Cloudflare trước rồi country.is, mỗi dịch vụ tối đa
1,5 giây. Nếu cả hai lần tra đều không có kết quả, trang dùng múi giờ Việt Nam làm dấu hiệu dự phòng.
Ngôn ngữ điện thoại không ảnh hưởng tới kết quả. `check_vn.cjs` kiểm tra các trường hợp đó.
Để xem thông báo trên máy chủ thử, mở `http://127.0.0.1:8191/?vn=1`.

## Google AdSense

- **Đã nộp ngày 24/12/2026, 01:22 (giờ Việt Nam).** Tài khoản AdSense vốn chỉ có AdMob đã được nâng cấp qua
  `adsense.google.com/start`, trang `thanhpikachu-design.github.io` nằm trong mục *Trang web*, Google đã xác minh
  chủ trang bằng thẻ meta, trạng thái "Sắp sẵn sàng" (đang chờ xét). Google báo kết quả qua email, thường vài ngày,
  có khi 2 tới 4 tuần. Xem lại ở AdSense, mục *Trang web*.
- Cột "Trạng thái tệp ads.txt" lúc nộp ghi "Không tìm thấy" vì Google chưa đọc tệp. Tệp đã có đúng dòng, chỉ cần chờ.
- Đã có sẵn: `ads.txt` ở gốc và thẻ `<meta name="google-adsense-account">` trên mọi trang.
- Trong lúc chờ xét: đừng gỡ thẻ meta, đừng để trang lỗi, cứ cập nhật game như thường.
- Chưa gắn mã quảng cáo. Khi AdSense duyệt trang, tạo tệp rỗng `_src/ADSENSE_LIVE` rồi chạy lại `publish.ps1`:
  mọi trang sẽ nạp mã `adsbygoogle.js` (quảng cáo tự động), và câu "trang chưa có quảng cáo" trong chính sách
  quyền riêng tư tự bỏ đi. Nhớ bật thông báo đồng ý cho châu Âu trong AdSense trước.

## Đếm lượt truy cập

`dem.js` ở gốc kho là bộ đếm Google Analytics dùng chung cho mọi trang cùng tên miền, kể cả trang và bản web của từng game.
Mã đo lường nằm ở dòng `const MA`. Để trống thì không đếm gì. Đổi điều gì được gửi đi thì sửa luôn mục "Counting visits" trong
`site_copy.py` và chính sách của từng game đang dùng. Cách gắn và cách xem số: `DEM_TRUY_CAP_VI.md` trong skill android-app-factory.

## Không được đụng

`ads.txt`, `app-ads.txt`, `dem.js` (sửa tay, xem mục trên), `.well-known/assetlinks.json` (xác nhận link web mở bằng app cho mọi game, sửa bằng `lien_ket_web.py --sua` của skill android-app-factory), `.nojekyll`.
Script dựng trang không ghi vào các tệp này.

## Tên miền riêng

GitHub Pages gắn được tên miền riêng miễn phí. Nhưng gắn vào kho này thì mọi trang con `/<tên-game>-privacy/`
cũng chuyển sang tên miền mới (địa chỉ cũ tự chuyển hướng). Trước khi gắn phải tính tới link chính sách
quyền riêng tư và `app-ads.txt` đã khai trên Play Console và AdMob.
