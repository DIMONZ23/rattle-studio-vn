# Module 06 — Vue Studio dashboard
Ngày: 30/12/2026 (ICT)
Nhánh: feature/06-vue-studio-ui tách từ dev.
## Nội dung
- Vue 3.5.48, Vite 8.4.6, TypeScript, Vue SFC; giao diện tiếng Việt, giữ nguyên Rattle syntax.
- Dashboard local hiển thị engine chưa sẵn sàng, adapter/workspace, job queue, trạng thái test, counts, stdout/stderr, exit code, hủy job. Responsive và cùng origin với API.
- API phục vụ static production assets từ bản publish; token lưu trong memory phiên, không lưu secrets vào repo.
- Script build/publish dùng npm ci + lockfile; npm audit khi install: 0 vulnerabilities tại thời điểm chạy.
## Kiểm thử
- Typecheck và Vite production build thành công.
- Publish ASP.NET Core thành công.
- Playwright thật Chrome headless + API local: 3/3 PASS (Node đúng hiển thị Đạt; Node cố ý sai hiển thị Không đạt; hủy Node đang chạy hiển thị Đã hủy).
- Không dùng mock cho 3 E2E. Ảnh chụp kết quả thực được lưu trong artifacts/ui-tests (không đưa ảnh vào code).
- Hồi quy 24 core + 2 VSTest + 17 API + 3 UI = 46 kiểm tra Studio.
## Cách chạy demo
Chạy scripts/build-studio.ps1. Set RATTLE_STUDIO_WORKSPACE_ROOT bằng đường dẫn tuyệt đối thư mục frontend/tests/fixtures hoặc thư mục workspace tin cậy khác. Set RATTLE_STUDIO_PORT nếu cần (mặc định 7215). Chạy dotnet artifacts/studio/RattleStudio.Api.dll rồi mở http://127.0.0.1:7215.
## Giới hạn
Mới là dashboard/test orchestration, chưa có code editor, lưu SQLite, Rattle proof inspector hay formal verification thật. Fixture negative cố ý FAIL để kiểm chứng UI.
