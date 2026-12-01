"""Populate deep 5-chain Detection Engineering playbooks in Supabase (0004_technique_playbooks.sql)."""

import json
from apps.api.app.db import SupabaseDataClient

DDL = """
-- 
-- HỒ SƠ 5 MẮT XÍCH CHUYÊN SÂU (0004_technique_playbooks.sql)
-- 

CREATE TABLE IF NOT EXISTS public.technique_playbooks (
    attack_id TEXT PRIMARY KEY,
    technique_name TEXT NOT NULL,
    summary_vi TEXT NOT NULL,
    review_status TEXT NOT NULL DEFAULT 'draft' CHECK (review_status IN ('draft', 'reviewed')),
    behavior JSONB NOT NULL,
    artifacts JSONB NOT NULL,
    telemetry JSONB NOT NULL,
    detection JSONB NOT NULL,
    mitigation JSONB NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE public.technique_playbooks ENABLE ROW LEVEL SECURITY;

DO $$
BEGIN
    DROP POLICY IF EXISTS p_select_playbooks ON public.technique_playbooks;
    CREATE POLICY p_select_playbooks ON public.technique_playbooks FOR SELECT TO authenticated USING (true);
EXCEPTION WHEN OTHERS THEN
    NULL;
END $$;
"""

PLAYBOOKS = [
    {
        "attack_id": "T1059.001",
        "technique_name": "PowerShell",
        "summary_vi": "Kẻ tấn công lạm dụng PowerShell (công cụ có sẵn trên Windows) để chạy kịch bản từ xa hoặc trực tiếp trong bộ nhớ mà không cần thả tệp EXE lên đĩa.",
        "review_status": "draft",
        "behavior": {
            "variants": [
                {
                    "name": "Chạy lệnh mã hoá Base64 & ẩn cửa sổ",
                    "how_vi": "Gọi powershell.exe kèm tham số `-EncodedCommand` (`-enc`) và `-WindowStyle Hidden` (`-w hidden`) để che giấu nội dung thực thi và tránh hiển thị cửa sổ console.",
                    "prerequisites_vi": "Quyền người dùng tiêu chuẩn; PowerShell chưa bị chặn qua AppLocker/WDAC.",
                    "platforms": ["Windows"]
                },
                {
                    "name": "Tải và thực thi trực tiếp trong bộ nhớ (Download Cradle)",
                    "how_vi": "Dùng lớp .NET WebClient (`DownloadString`) kết hợp `Invoke-Expression` (`IEX`) để kéo payload từ mạng vào RAM và chạy ngay.",
                    "prerequisites_vi": "Máy trạm kết nối được ra ngoài (qua Internet/Proxy) hoặc tới máy chủ nội bộ chứa stage-2.",
                    "platforms": ["Windows"]
                },
                {
                    "name": "Macro Office hoặc Shortcut gọi PowerShell",
                    "how_vi": "Tài liệu Word/Excel chứa macro VBA hoặc tệp LNK kích hoạt powershell.exe làm tiến trình con để thực thi giai đoạn tiếp theo.",
                    "prerequisites_vi": "Người dùng mở tệp đính kèm và bật macro/nội dung động.",
                    "platforms": ["Windows"]
                }
            ]
        },
        "artifacts": {
            "items": [
                {"variant": "Chạy lệnh mã hoá", "kind": "process", "detail_vi": "Tiến trình powershell.exe hoặc pwsh.exe với cờ `-enc`, `-EncodedCommand`, `-w hidden`, `-nop`, `-ep bypass` trong CommandLine."},
                {"variant": "Download Cradle", "kind": "network", "detail_vi": "powershell.exe tự mở kết nối HTTP/HTTPS ra IP/domain bên ngoài (hiếm gặp ở máy văn phòng thông thường)."},
                {"variant": "Download Cradle", "kind": "log", "detail_vi": "Script Block Logging (EID 4104) ghi lại toàn bộ nội dung lệnh đã giải mã dù bên ngoài CommandLine bị mã hoá Base64."},
                {"variant": "Macro Office", "kind": "process", "detail_vi": "Cây tiến trình cha–con bất thường: winword.exe / excel.exe / outlook.exe sinh ra powershell.exe."},
                {"variant": "Tất cả biến thể", "kind": "memory", "detail_vi": "Nạp các DLL đặc trưng của .NET CLR (`clr.dll`, `System.Management.Automation.dll`) vào tiến trình không phải powershell.exe (unmanaged PowerShell)."}
            ],
            "baseline": [
                {"context_vi": "Quan hệ tiến trình cha–con", "normal_vi": "Admin mở PowerShell từ explorer.exe, Windows Terminal hoặc công cụ quản trị SCCM/Intune với script đã ký số.", "anomalous_vi": "powershell.exe được sinh ra từ winword.exe, excel.exe, mshta.exe, wmiprvse.exe hoặc trình duyệt."},
                {"context_vi": "Cấu trúc dòng lệnh", "normal_vi": "Đường dẫn script rõ ràng trong thư mục IT (`C:\\Scripts\\...`), câu lệnh ngắn, dễ đọc.", "anomalous_vi": "Chuỗi Base64 dài hàng trăm ký tự, nhiều dấu nháy/nối chuỗi rối (`^`, `+`, `-join`), có `-w hidden` hoặc `IEX`."}
            ]
        },
        "telemetry": {
            "collect": [
                {"source": "Microsoft-Windows-PowerShell/Operational", "event": "EID 4104 (Script Block Logging)", "fields": ["ScriptBlockText", "Path", "UserId"], "enable_vi": "Bật GPO: Turn on PowerShell Script Block Logging", "volume": "medium", "why_vi": "Ghi lại mã thực tế sau khi giải obfuscation/Base64 — nguồn giá trị nhất để bắt payload fileless."},
                {"source": "Sysmon / WinSec", "event": "Sysmon EID 1 / Security 4688", "fields": ["ParentImage", "Image", "CommandLine", "User"], "enable_vi": "Bật GPO: Include command line in process creation events", "volume": "medium", "why_vi": "Thấy rõ tiến trình cha nào đẻ ra PowerShell và các cờ khởi chạy trên dòng lệnh."},
                {"source": "Microsoft-Windows-PowerShell/Operational", "event": "EID 4103 (Module Logging)", "fields": ["Payload", "ContextInfo"], "enable_vi": "Bật GPO: Turn on Module Logging (*)", "volume": "high", "why_vi": "Bắt chi tiết từng cmdlet và tham số gọi tới .NET/WMI bên trong phiên chạy."},
                {"source": "Sysmon", "event": "EID 3 (Network Connection)", "fields": ["Image", "DestinationIp", "DestinationPort"], "enable_vi": "Cấu hình Sysmon rule cho powershell.exe", "volume": "low", "why_vi": "Phát hiện powershell.exe tự tải payload từ mạng ra ngoài."}
            ],
            "skip": [
                {"source": "Windows PowerShell EID 400/600 không lọc", "reason_vi": "Trùng thông tin khởi tạo engine với Sysmon EID 1/4104 nhưng thiếu nội dung lệnh cụ thể, không đáng ưu tiên lưu trữ riêng."}
            ]
        },
        "detection": {
            "logic": [
                {"name": "Office / Script Host sinh PowerShell", "logic_vi": "Cảnh báo khi tiến trình con là `powershell.exe` / `pwsh.exe` và tiến trình cha thuộc nhóm Office (`winword.exe`, `excel.exe`, `outlook.exe`) hoặc `wmiprvse.exe` / `mshta.exe`.", "fp_vi": "Rất thấp. Đôi khi gặp ở add-in kế toán cũ gọi script hỗ trợ.", "tuning_vi": "Loại trừ theo đường dẫn script đã ký số của nội bộ nếu có add-in hợp lệ."},
                {"name": "Cờ che giấu & Download Cradle trong ScriptBlock", "logic_vi": "Tìm đồng thời chỉ báo ẩn/mã hoá (`-enc`, `-w hidden`) hoặc kết hợp tải mạng trong 4104 (`DownloadString` / `Net.WebClient` + `IEX` / `Invoke-Expression`).", "fp_vi": "Trung bình: các gói cài đặt Chocolatey hoặc script kiểm tra cập nhật của IT.", "tuning_vi": "Bổ sung allowlist theo tài khoản dịch vụ triển khai phần mềm hoặc đường dẫn thư mục chuẩn của IT."}
            ]
        },
        "mitigation": {
            "items": [
                {"control": "Constrained Language Mode (CLM)", "mitre_id": "M1042", "config_vi": "Triển khai AppLocker/WDAC ở chế độ Enforce để PowerShell tự động chuyển sang Constrained Language Mode cho người dùng thường.", "applies_to": "Ngăn Download Cradle & gọi trực tiếp .NET API nguy hiểm", "side_effect_vi": "Một số script quản trị dùng COM/.NET cũ sẽ lỗi nếu không nằm trong danh sách ký số tin cậy."},
                {"control": "Gỡ PowerShell v2.0", "mitre_id": "M1042", "config_vi": "Gỡ Windows Feature `MicrosoftWindowsPowerShellV2Root` qua GPO/SCCM.", "applies_to": "Chống kỹ thuật hạ cấp (`powershell -Version 2`) để né EID 4104 và AMSI", "side_effect_vi": "Gần như không ảnh hưởng phần mềm hiện đại; kiểm tra trước với máy chủ chạy Exchange/SharePoint rất cũ."},
                {"control": "Attack Surface Reduction (ASR)", "mitre_id": "M1038", "config_vi": "Bật rule ASR: 'Block all Office applications from creating child processes'.", "applies_to": "Chặn nhánh Macro Office gọi PowerShell", "side_effect_vi": "Có thể ảnh hưởng macro/add-in văn phòng tự động mở ứng dụng ngoài; chạy Audit mode 2 tuần trước."}
            ]
        }
    },
    {
        "attack_id": "T1003.001",
        "technique_name": "LSASS Memory",
        "summary_vi": "Kẻ tấn công đọc vùng nhớ của tiến trình `lsass.exe` để trích xuất mật khẩu, mã băm NTLM hoặc vé Kerberos nhằm di chuyển ngang sang các máy khác.",
        "review_status": "draft",
        "behavior": {
            "variants": [
                {
                    "name": "Dump bộ nhớ qua thư viện hệ thống comsvcs.dll",
                    "how_vi": "Dùng `rundll32.exe` gọi hàm `MiniDump` trong `C:\\Windows\\System32\\comsvcs.dll` trỏ tới PID của `lsass.exe` để xuất file `.dmp` mà không cần mang theo công cụ ngoài.",
                    "prerequisites_vi": "Quyền Local Administrator kèm đặc quyền `SeDebugPrivilege`.",
                    "platforms": ["Windows"]
                },
                {
                    "name": "Dùng công cụ dump hợp pháp (ProcDump / Task Manager)",
                    "how_vi": "Tận dụng công cụ ký số chính chủ Microsoft (Sysinternals `procdump.exe`) hoặc tạo dump trực tiếp từ Task Manager để né Antivirus dựa trên chữ ký file.",
                    "prerequisites_vi": "Quyền Administrator cục bộ.",
                    "platforms": ["Windows"]
                },
                {
                    "name": "Đọc trực tiếp bộ nhớ LSASS trong tiến trình tấn công",
                    "how_vi": "Tiến trình công cụ tấn công gọi Windows API `OpenProcess` với quyền đọc VM (`PROCESS_VM_READ`) nhắm vào `lsass.exe` để giải mã trực tiếp trong RAM.",
                    "prerequisites_vi": "Đặc quyền `SeDebugPrivilege`; LSASS chưa bật RunAsPPL.",
                    "platforms": ["Windows"]
                }
            ]
        },
        "artifacts": {
            "items": [
                {"variant": "Mọi biến thể đọc LSASS", "kind": "process", "detail_vi": "Sự kiện mở handle tới `C:\\Windows\\System32\\lsass.exe` với `GrantedAccess` chứa quyền đọc bộ nhớ (`0x1010`, `0x1410`, `0x1438`, `0x1FFFFF`)."},
                {"variant": "comsvcs.dll MiniDump", "kind": "process", "detail_vi": "Dòng lệnh `rundll32.exe` chứa đồng thời chuỗi `comsvcs` và `MiniDump` (hoặc số ordinal `#24`)."},
                {"variant": "Dump ra đĩa", "kind": "file", "detail_vi": "Tệp `.dmp` kích thước vài chục MB được tạo trong `C:\\Windows\\Temp`, `AppData` hoặc `C:\\Users\\Public`."},
                {"variant": "ProcDump", "kind": "process", "detail_vi": "Tiến trình hợp pháp với tham số `-ma lsass` hoặc `-accepteula` trỏ vào PID LSASS."}
            ],
            "baseline": [
                {"context_vi": "Tiến trình mở handle vào lsass.exe", "normal_vi": "Tiến trình hệ thống (`csrss.exe`, `wininit.exe`, `svchost.exe`) hoặc tác nhân EDR/AV đã ký số chuẩn truy cập với quyền tối thiểu (`0x1000` query limited info).", "anomalous_vi": "Tiến trình từ `AppData`/`Temp`, hoặc PowerShell, Python, rundll32, Taskmgr mở `lsass.exe` với `GrantedAccess` có `0x0010` (VM_READ)."},
                {"context_vi": "Tạo tệp dump bộ nhớ (.dmp)", "normal_vi": "Windows Error Reporting (`WerFault.exe`) ghi dump vào thư mục hệ thống khi có ứng dụng bị crash.", "anomalous_vi": "Tạo tệp `lsass*.dmp` hoặc dump dung lượng > 20MB bởi shell/công cụ dòng lệnh."}
            ]
        },
        "telemetry": {
            "collect": [
                {"source": "Sysmon", "event": "EID 10 (ProcessAccess)", "fields": ["SourceImage", "TargetImage", "GrantedAccess", "CallTrace"], "enable_vi": "Cấu hình Sysmon: `<ProcessAccess onmatch='include'><TargetImage condition='is'>C:\\Windows\\System32\\lsass.exe</TargetImage></ProcessAccess>`", "volume": "low", "why_vi": "Tín hiệu trực diện nhất: chỉ riêng `TargetImage=lsass.exe` có rất ít nhiễu nhưng bắt được cả đọc trực tiếp lẫn dump."},
                {"source": "Sysmon / WinSec", "event": "Sysmon EID 1 / Security 4688", "fields": ["Image", "CommandLine", "ParentImage", "User"], "enable_vi": "Bật Process Creation kèm CommandLine", "volume": "medium", "why_vi": "Bắt ngay lệnh `rundll32 comsvcs.dll MiniDump` hoặc `procdump`."},
                {"source": "Sysmon", "event": "EID 11 (FileCreate)", "fields": ["Image", "TargetFilename"], "enable_vi": "Lọc TargetFilename kết thúc bằng `.dmp` / `.hdmp`", "volume": "low", "why_vi": "Phát hiện file dump được ghi ra đĩa chuẩn bị đem đi giải mã offline."}
            ],
            "skip": [
                {"source": "Sysmon EID 10 cho mọi tiến trình không lọc TargetImage", "reason_vi": "Sinh hàng triệu sự kiện mỗi ngày từ các app bình thường; chỉ cần thu cho các tiến trình nhạy cảm như `lsass.exe`."}
            ]
        },
        "detection": {
            "logic": [
                {"name": "Truy cập bộ nhớ LSASS trái phép", "logic_vi": "Bắt Sysmon EID 10 có `TargetImage` kết thúc bằng `\\lsass.exe`, `GrantedAccess` thuộc nhóm `0x1010`, `0x1410`, `0x1438`, `0x143a`, `0x1FFFFF`, và `SourceImage` không nằm trong danh sách AV/EDR/hệ thống tin cậy.", "fp_vi": "Thấp–trung bình: một số phần mềm giám sát phần cứng, EDR nội bộ hoặc công cụ hỗ trợ của hãng OEM.", "tuning_vi": "Chỉ whitelist `SourceImage` khi đi kèm đường dẫn chuẩn + kiểm tra chữ ký số hợp lệ (hoặc dùng `CallTrace` không chứa `UNKNOWN`)."},
                {"name": "Kỹ thuật comsvcs.dll MiniDump", "logic_vi": "Phát hiện dòng lệnh chứa `comsvcs` và (`MiniDump` hoặc `#24`) kết hợp tiến trình `rundll32.exe`.", "fp_vi": "Gần như bằng 0 — quản trị viên hầu như không dùng `comsvcs.dll` thủ công.", "tuning_vi": "Ưu tiên mức Critical để kích hoạt điều tra ngay."}
            ]
        },
        "mitigation": {
            "items": [
                {"control": "LSA Protection (RunAsPPL)", "mitre_id": "M1025", "config_vi": "Bật Registry `HKLM\\SYSTEM\\CurrentControlSet\\Control\\Lsa\\RunAsPPL = 1` (UEFI lock trên Windows 11/Server 2022).", "applies_to": "Chặn tiến trình thường và cả công cụ Admin không ký số Protected Process mở đọc LSASS", "side_effect_vi": "Driver/plugin xác thực bên thứ ba (smartcard, SSO cũ) chưa ký chuẩn PPL sẽ không nạp được."},
                {"control": "Windows Defender Credential Guard", "mitre_id": "M1043", "config_vi": "Bật Virtualization-Based Security (VBS) + Credential Guard qua GPO.", "applies_to": "Cô lập bí mật NTLM/Kerberos trong vùng nhớ ảo hoá (LsaIso.exe), dù dump được LSASS vẫn không thấy hash", "side_effect_vi": "Không hỗ trợ giao thức cũ như NTLMv1, Kerberos DES hoặc một số VPN/Wi-Fi MS-CHAPv2 đời cũ."},
                {"control": "ASR Rule: Block credential stealing from LSASS", "mitre_id": "M1040", "config_vi": "Bật rule ASR `9e6c4e1f-7d60-472f-ba1a-a39ef669e4b2` ở chế độ Block.", "applies_to": "Chặn hành vi dump từ các công cụ như Mimikatz, ProcDump, comsvcs", "side_effect_vi": "Cần kiểm tra loại trừ tác nhân AV/monitoring hợp pháp ở giai đoạn Audit."}
            ]
        }
    },
    {
        "attack_id": "T1218.011",
        "technique_name": "Rundll32",
        "summary_vi": "Lợi dụng tệp hợp pháp `rundll32.exe` của Windows để nạp và chạy DLL độc hại hoặc thực thi script qua tham số dòng lệnh nhằm né tránh danh sách chặn ứng dụng.",
        "review_status": "draft",
        "behavior": {
            "variants": [
                {
                    "name": "Nạp DLL từ thư mục người dùng hoặc mạng nội bộ",
                    "how_vi": "Gọi `rundll32.exe` trỏ tới tệp DLL nằm trong `AppData`, `Temp`, `Users\\Public` hoặc đường dẫn mạng UNC (`\\\\server\\share\\...`), đôi khi dùng tên hàm xuất không chuẩn hoặc đổi đuôi tệp.",
                    "prerequisites_vi": "Kẻ tấn công đã đặt được DLL lên máy hoặc lên chia sẻ mạng.",
                    "platforms": ["Windows"]
                },
                {
                    "name": "Thực thi JavaScript/VBScript gián tiếp (Proxy Execution)",
                    "how_vi": "Truyền tham số chứa `javascript:` hoặc `mshtml,RunHTMLApplication` vào dòng lệnh `rundll32.exe` để thực thi mã script trực tiếp không cần tệp DLL.",
                    "prerequisites_vi": "Chưa bị kiểm soát bởi ASR/WDAC.",
                    "platforms": ["Windows"]
                }
            ]
        },
        "artifacts": {
            "items": [
                {"variant": "Nạp DLL lạ", "kind": "process", "detail_vi": "Dòng lệnh `rundll32.exe` có tham số trỏ tới đường dẫn không thuộc `System32` / `SysWOW64` / `Program Files`."},
                {"variant": "Nạp DLL lạ", "kind": "file", "detail_vi": "Sysmon ImageLoad (EID 7) ghi nhận `rundll32.exe` nạp DLL không có chữ ký số hoặc mới tạo gần đây."},
                {"variant": "Script proxy", "kind": "process", "detail_vi": "CommandLine của `rundll32.exe` chứa `javascript:`, `vbscript:`, `RunHTMLApplication` hoặc chạy `rundll32.exe` không có bất kỳ tham số nào (thường là dấu hiệu Process Hollowing/Injection)."},
                {"variant": "C2 qua Rundll32", "kind": "network", "detail_vi": "`rundll32.exe` tạo kết nối mạng ra ngoài Internet (HTTP/HTTPS hoặc cổng lạ)."}
            ],
            "baseline": [
                {"context_vi": "Tham số dòng lệnh của rundll32", "normal_vi": "Chạy Control Panel (`shell32.dll,Control_RunDLL`), mở hộp thoại in, hoặc cập nhật driver từ `System32`.", "anomalous_vi": "Trỏ tới tệp ở `Temp`/`AppData`/`ProgramData`, tệp không mang đuôi `.dll`, hoặc không có tham số nào đi kèm."},
                {"context_vi": "Kết nối mạng", "normal_vi": "Hầu như không tự mở kết nối HTTP/TCP dài hạn ra ngoài.", "anomalous_vi": "`rundll32.exe` liên tục beacon ra IP/domain bên ngoài."}
            ]
        },
        "telemetry": {
            "collect": [
                {"source": "Sysmon / WinSec", "event": "Sysmon EID 1 / Security 4688", "fields": ["Image", "CommandLine", "ParentImage", "User"], "enable_vi": "Bật Process Creation + CommandLine", "volume": "medium", "why_vi": "Phân biệt ngay tham số gọi DLL hợp pháp với đường dẫn lạ hoặc `javascript:`."},
                {"source": "Sysmon", "event": "EID 3 (Network Connection)", "fields": ["Image", "DestinationIp", "DestinationPort"], "enable_vi": "Rule Sysmon lọc `Image endswith \\rundll32.exe`", "volume": "low", "why_vi": "Rất ít nhiễu vì `rundll32.exe` bình thường gần như không kết nối mạng ra ngoài."},
                {"source": "Sysmon", "event": "EID 7 (ImageLoad)", "fields": ["Image", "ImageLoaded", "Signed", "Signature"], "enable_vi": "Chỉ bật cho các LOLBin chọn lọc (`rundll32.exe`, `regsvr32.exe`)", "volume": "medium", "why_vi": "Xác minh tên thật DLL đã nạp ngay cả khi dòng lệnh truyền tên giả hoặc số ordinal."}
            ],
            "skip": [
                {"source": "Sysmon EID 7 cho toàn hệ thống", "reason_vi": "Cực kỳ tốn dung lượng log (hàng chục nghìn DLL load mỗi phút); chỉ nên bật giới hạn cho riêng tiến trình LOLBin."}
            ]
        },
        "detection": {
            "logic": [
                {"name": "Rundll32 thực thi từ đường dẫn khả nghi hoặc dùng script", "logic_vi": "Bắt `Image` kết thúc bằng `\\rundll32.exe` với `CommandLine` chứa `\\Temp\\`, `\\AppData\\`, `\\Users\\Public\\`, `javascript:`, `RunHTMLApplication`, hoặc `CommandLine` rỗng không tham số.", "fp_vi": "Thấp: một số bộ cài phần mềm giải nén vào `AppData\\Local\\Temp` để chạy DLL thiết lập.", "tuning_vi": "Loại trừ các đường dẫn bộ cài tạm có chữ ký số vendor tin cậy."},
                {"name": "Rundll32 kết nối mạng ra ngoài", "logic_vi": "Cảnh báo Sysmon EID 3 từ `rundll32.exe` tới IP công cộng.", "fp_vi": "Rất thấp.", "tuning_vi": "Kết hợp kiểm tra tiến trình cha; nếu cha là Word/Excel/PowerShell thì nâng lên High/Critical."}
            ]
        },
        "mitigation": {
            "items": [
                {"control": "Windows Defender Application Control (WDAC)", "mitre_id": "M1038", "config_vi": "Áp dụng chính sách WDAC chặn nạp DLL không có chữ ký số tin cậy trong không gian người dùng.", "applies_to": "Ngăn nạp DLL độc hại từ AppData/Temp", "side_effect_vi": "Phần mềm nội bộ không ký số sẽ cần quy trình ký mã hoặc bổ sung ngoại lệ theo thư mục được bảo vệ."},
                {"control": "ASR Rule cho Office & Script", "mitre_id": "M1042", "config_vi": "Bật ASR chặn ứng dụng Office sinh tiến trình con và chặn script thực thi các payload tải về.", "applies_to": "Cắt đứt chuỗi từ tài liệu/lừa đảo gọi sang rundll32", "side_effect_vi": "Cần theo dõi Audit log trước khi chuyển sang Block với các macro nghiệp vụ."},
                {"control": "Kiểm soát ghi vào thư mục người dùng", "mitre_id": "M1022", "config_vi": "Chặn thực thi tệp nhị phân/DLL từ `%TEMP%` và `%APPDATA%` qua AppLocker DLL Rules.", "applies_to": "Giảm bề mặt lạm dụng DLL ở vùng người dùng", "side_effect_vi": "Một số phần mềm như Zoom, Teams, Chrome bản user-mode cài trong AppData cần rule cho phép theo chữ ký publisher."}
            ]
        }
    },
    {
        "attack_id": "T1021.002",
        "technique_name": "SMB/Windows Admin Shares",
        "summary_vi": "Kẻ tấn công dùng tài khoản chiếm được truy cập chia sẻ quản trị mặc định (`ADMIN$`, `C$`, `IPC$`) qua cổng SMB 445 để sao chép công cụ và thực thi trên máy khác.",
        "review_status": "draft",
        "behavior": {
            "variants": [
                {
                    "name": "Sao chép payload qua C$ / ADMIN$ kết hợp chạy dịch vụ (kiểu PsExec)",
                    "how_vi": "Kết nối vào `\\\\target\\ADMIN$`, chép tệp thực thi sang đó rồi tạo dịch vụ từ xa hoặc dùng WMI/Scheduled Task để kích hoạt.",
                    "prerequisites_vi": "Tài khoản có quyền Local Administrator trên máy đích; cổng TCP 445 mở.",
                    "platforms": ["Windows"]
                },
                {
                    "name": "Dò quét và truy xuất dữ liệu từ xa qua SMB",
                    "how_vi": "Từ một máy trạm đã kiểm soát, kết nối tuần tự vào nhiều địa chỉ IP trong mạng qua `IPC$` / `C$` để liệt kê file, xác thực mật khẩu dùng lại.",
                    "prerequisites_vi": "Không có firewall chặn giao tiếp ngang hàng (workstation-to-workstation) trên TCP 445.",
                    "platforms": ["Windows"]
                }
            ]
        },
        "artifacts": {
            "items": [
                {"variant": "Mọi biến thể", "kind": "log", "detail_vi": "Security EID 5140 / 5145 trên máy đích ghi nhận truy cập ShareName `\\\\*\\ADMIN$`, `\\\\*\\C$` hoặc `\\\\*\\IPC$` từ IP máy nguồn."},
                {"variant": "Đăng nhập mạng", "kind": "log", "detail_vi": "Security EID 4624 với `LogonType = 3` (Network) kèm `IpAddress` nguồn ngay trước khi tạo file hoặc dịch vụ."},
                {"variant": "Kiểu PsExec", "kind": "log", "detail_vi": "System EID 7045 trên máy đích tạo dịch vụ mới trỏ tới file trong `C:\\Windows\\` (như tên ngẫu nhiên hoặc `PSEXESVC`)."},
                {"variant": "Quét ngang hàng", "kind": "network", "detail_vi": "Lưu lượng SMB (TCP 445) xuất phát từ một máy trạm người dùng kết nối tới nhiều máy trạm khác."}
            ],
            "baseline": [
                {"context_vi": "Nguồn truy cập ADMIN$ / C$", "normal_vi": "Máy chủ quản trị tập trung (SCCM, Vulnerability Scanner, Jump Host của IT) truy cập định kỳ bằng tài khoản dịch vụ chuyên dụng.", "anomalous_vi": "Máy trạm văn phòng (laptop nhân viên) mở kết nối tới `ADMIN$`/`C$` của máy trạm khác hoặc Domain Controller."},
                {"context_vi": "Tần suất kết nối cổng 445", "normal_vi": "Máy trạm chỉ kết nối 445 tới File Server và Domain Controller.", "anomalous_vi": "Một IP máy trạm mở phiên TCP 445 tới hàng loạt IP cùng subnet trong vài giây."}
            ]
        },
        "telemetry": {
            "collect": [
                {"source": "Windows Security", "event": "EID 5140 & 5145 (File Share Access)", "fields": ["SubjectUserName", "IpAddress", "ShareName", "RelativeTargetName"], "enable_vi": "Bật Advanced Audit Policy: Audit File Share + Audit Detailed File Share", "volume": "high", "why_vi": "5145 cho biết chính xác tên file nào vừa được thả qua `ADMIN$`/`C$` (ví dụ thả `.exe`/`.dll`)."},
                {"source": "Windows Security", "event": "EID 4624 (LogonType 3)", "fields": ["TargetUserName", "IpAddress", "AuthenticationPackageName"], "enable_vi": "Bật mặc định (Audit Logon)", "volume": "medium", "why_vi": "Xác định tài khoản và giao thức xác thực (NTLM hay Kerberos) từ nguồn nào đi tới."},
                {"source": "Windows System", "event": "EID 7045 (Service Installed)", "fields": ["ServiceName", "ImagePath", "AccountName"], "enable_vi": "Bật mặc định trên Windows", "volume": "low", "why_vi": "Cảnh báo ngay nếu ngay sau khi truy cập `ADMIN$` xuất hiện cài đặt dịch vụ mới để thực thi từ xa."},
                {"source": "Sysmon / Firewall", "event": "Sysmon EID 3 / Windows Firewall", "fields": ["SourceIp", "DestinationIp", "DestinationPort"], "enable_vi": "Log kết nối TCP 445 nội bộ", "volume": "medium", "why_vi": "Phát hiện sớm máy trạm quét ngang hàng trước khi thực thi thành công."}
            ],
            "skip": [
                {"source": "EID 5145 cho thư mục chia sẻ tài liệu công cộng đọc-nhiều", "reason_vi": "Tạo log khổng lồ khi người dùng mở file bình thường; chỉ cần lọc/cảnh báo trọng tâm vào `ADMIN$`, `C$` hoặc hành vi ghi file `.exe`/`.dll`/`.bat`."}
            ]
        },
        "detection": {
            "logic": [
                {"name": "Ghi tệp thực thi qua Admin Share", "logic_vi": "Bắt EID 5145 khi `ShareName` là `\\\\*\\ADMIN$` hoặc `\\\\*\\C$`, `AccessMask` có quyền ghi (`0x2` / `WriteData`), và `RelativeTargetName` kết thúc bằng `.exe`, `.dll`, `.ps1`, `.bat` từ IP không thuộc dải máy chủ quản trị.", "fp_vi": "Thấp: công cụ triển khai phần mềm của IT nếu chưa được đưa vào ngoại lệ.", "tuning_vi": "Whitelist danh sách IP máy chủ SCCM/IT deployment và máy quét lỗ hổng."},
                {"name": "Kết nối SMB ngang hàng giữa các máy trạm", "logic_vi": "Tương quan EID 5140 hoặc lưu lượng cổng 445 khi cả nguồn và đích đều thuộc dải IP máy trạm người dùng.", "fp_vi": "Rất thấp trong mạng doanh nghiệp hiện đại.", "tuning_vi": "Không áp dụng với mạng Peer-to-Peer nội bộ nhỏ có chia sẻ máy in cục bộ; loại trừ chia sẻ máy in `print$`."}
            ]
        },
        "mitigation": {
            "items": [
                {"control": "Chặn SMB giữa các máy trạm (Host Firewall)", "mitre_id": "M1030", "config_vi": "Dùng Windows Firewall qua GPO chặn Inbound TCP 445 trên máy trạm từ các dải subnet máy trạm khác, chỉ cho phép từ dải Admin/Server.", "applies_to": "Ngăn lây lan sâu mạng (như NotPetya/WannaCry) giữa các máy nhân viên", "side_effect_vi": "Mất tính năng chia sẻ file/máy in ngang hàng trực tiếp giữa 2 máy nhân viên."},
                {"control": "Triển khai Windows LAPS", "mitre_id": "M1027", "config_vi": "Cấu hình LAPS xoay vòng mật khẩu Local Administrator riêng biệt cho từng máy.", "applies_to": "Dù chiếm được một máy, kẻ tấn công không dùng lại được mật khẩu Local Admin để đi sang máy khác qua C$/ADMIN$", "side_effect_vi": "Đội Helpdesk phải tra cứu mật khẩu tạm qua AD/Intune thay vì dùng chung một mật khẩu cố định."},
                {"control": "LocalAccountTokenFilterPolicy = 0", "mitre_id": "M1026", "config_vi": "Giữ nguyên mặc định UAC remote restrictions (không đặt `LocalAccountTokenFilterPolicy = 1`) trên máy trạm.", "applies_to": "Chặn tài khoản Local Admin không phải RID-500 thực thi quản trị từ xa qua SMB", "side_effect_vi": "Một số công cụ quét kiểm kê từ xa dùng tài khoản local sẽ không thu được đầy đủ dữ liệu."}
            ]
        }
    },
    {
        "attack_id": "T1047",
        "technique_name": "Windows Management Instrumentation",
        "summary_vi": "Sử dụng giao diện quản trị WMI (`wmic.exe`, WMI qua mạng DCOM/WinRM, hoặc WMI Event Subscription) để thực thi lệnh cục bộ/từ xa hoặc duy trì bám trụ.",
        "review_status": "draft",
        "behavior": {
            "variants": [
                {
                    "name": "Thực thi tiến trình từ xa qua WMI (`Win32_Process.Create`)",
                    "how_vi": "Gửi yêu cầu WMI qua DCOM (cổng 135 + cổng động RPC) hoặc `wmic /node:... process call create` khiến máy đích thực thi tiến trình thông qua `wmiprvse.exe`.",
                    "prerequisites_vi": "Tài khoản quản trị trên máy đích và cổng RPC/WMI thông suốt.",
                    "platforms": ["Windows"]
                },
                {
                    "name": "Bám trụ bằng WMI Event Subscription",
                    "how_vi": "Đăng ký bộ ba `__EventFilter`, `CommandLineEventConsumer` và `__FilterToConsumerBinding` trong kho lưu trữ CIM để tự động chạy mã khi hệ thống khởi động hoặc theo chu kỳ.",
                    "prerequisites_vi": "Quyền Administrator cục bộ.",
                    "platforms": ["Windows"]
                }
            ]
        },
        "artifacts": {
            "items": [
                {"variant": "WMI Process Create", "kind": "process", "detail_vi": "Trên máy đích, `C:\\Windows\\System32\\wbem\\WmiPrvSE.exe` sinh tiến trình con `cmd.exe`, `powershell.exe`, `mshta.exe` hoặc `rundll32.exe`."},
                {"variant": "WMI CLI", "kind": "process", "detail_vi": "Trên máy nguồn, `wmic.exe` chạy với `/node:` và `process call create`."},
                {"variant": "WMI Subscription", "kind": "log", "detail_vi": "Sysmon EID 19 (WmiFilter), 20 (WmiConsumer) và 21 (WmiBinding) ghi nhận bộ lọc/consumer mới."},
                {"variant": "WMI Operational", "kind": "log", "detail_vi": "Kênh `Microsoft-Windows-WMI-Activity/Operational` ghi lại EID 5857–5861 (đặc biệt EID 5861 ghi nhận Event Consumer)."}
            ],
            "baseline": [
                {"context_vi": "Tiến trình con của WmiPrvSE.exe", "normal_vi": "Hiếm khi sinh shell tương tác; chủ yếu chạy câu truy vấn kiểm kê tài nguyên hoặc công cụ giám sát nội bộ (như Zabbix/SCCM agent).", "anomalous_vi": "`WmiPrvSE.exe` sinh ra `cmd.exe`, `powershell.exe -enc`, hoặc tiến trình lạ trong thư mục người dùng."},
                {"context_vi": "WMI Event Consumer (EID 20 / 5861)", "normal_vi": "Chỉ có một vài consumer mặc định của Windows (`BVTConsumer`, `SCM Event Log Consumer`) sau khi cài OS.", "anomalous_vi": "Xuất hiện `CommandLineEventConsumer` hoặc `ActiveScriptEventConsumer` mới sau thời điểm cài đặt hệ điều hành."}
            ]
        },
        "telemetry": {
            "collect": [
                {"source": "Sysmon / WinSec", "event": "Sysmon EID 1 / Security 4688", "fields": ["ParentImage", "Image", "CommandLine", "User"], "enable_vi": "Bật Process Creation + CommandLine", "volume": "medium", "why_vi": "Bắt trực tiếp mô hình kinh điển: `WmiPrvSE.exe` sinh shell."},
                {"source": "Sysmon", "event": "EID 19, 20, 21 (WmiEvent)", "fields": ["Operation", "User", "EventNamespace", "Destination", "Filter"], "enable_vi": "Mặc định trong cấu hình Sysmon chuẩn", "volume": "low", "why_vi": "Cực kỳ ít sự kiện bình thường nhưng bắt trọn 100% kỹ thuật bám trụ bằng WMI Subscription."},
                {"source": "Microsoft-Windows-WMI-Activity/Operational", "event": "EID 5857, 5860, 5861", "fields": ["NamespaceName", "Query", "Consumer"], "enable_vi": "Bật mặc định trên Windows 10/11/Server", "volume": "medium", "why_vi": "Cung cấp dấu vết truy vấn WMI và consumer ngay cả khi máy chưa cài Sysmon."}
            ],
            "skip": [
                {"source": "WMI Debug Trace log thô", "reason_vi": "Quá nhiều sự kiện đọc truy vấn hệ thống thông thường, dễ làm nghẽn agent; chỉ cần tập trung vào Process Creation (`WmiPrvSE.exe`) và EID 19/20/21/5861."}
            ]
        },
        "detection": {
            "logic": [
                {"name": "WmiPrvSE.exe sinh tiến trình dòng lệnh/LOLBin", "logic_vi": "Bắt khi `ParentImage` là `\\wbem\\WmiPrvSE.exe` và `Image` thuộc danh sách `cmd.exe`, `powershell.exe`, `wscript.exe`, `cscript.exe`, `mshta.exe`, `rundll32.exe`.", "fp_vi": "Thấp: một số phần mềm giám sát hạ tầng hoặc script kiểm tra trạng thái hệ thống cũ.", "tuning_vi": "Loại trừ theo chuỗi lệnh kiểm kê cố định từ tài khoản SCCM/monitoring."},
                {"name": "Đăng ký WMI Event Consumer mới", "logic_vi": "Cảnh báo mọi sự kiện Sysmon EID 20 (`CommandLineEventConsumer` / `ActiveScriptEventConsumer`) hoặc EID 5861.", "fp_vi": "Gần như bằng 0 trên máy trạm đang vận hành ổn định.", "tuning_vi": "Kiểm tra ngay bất kỳ consumer nào không phải của vendor đã biết."}
            ]
        },
        "mitigation": {
            "items": [
                {"control": "ASR Rule: Block process creations from PSExec and WMI commands", "mitre_id": "M1038", "config_vi": "Bật ASR rule `d1e49aac-8f56-4280-b9ba-993a6d77406c` ở mức Block.", "applies_to": "Chặn trực tiếp `WmiPrvSE.exe` sinh tiến trình tấn công từ xa", "side_effect_vi": "Các công cụ quản trị IT cũ sử dụng WMI để đẩy cài đặt từ xa (như một số tác vụ SCCM cũ) có thể bị chặn nếu không đặt ngoại lệ."},
                {"control": "Hạn chế tường lửa cổng RPC/DCOM từ máy trạm", "mitre_id": "M1030", "config_vi": "Chặn Inbound TCP 135 và RPC dynamic ports giữa các máy trạm người dùng, chỉ mở từ Admin Jump Host.", "applies_to": "Ngăn lạm dụng WMI di chuyển ngang hàng loạt", "side_effect_vi": "Công cụ điều tra từ xa ngang hàng nếu không đi qua Jump Host sẽ không kết nối được."},
                {"control": "Phân quyền Administrator tối thiểu", "mitre_id": "M1026", "config_vi": "Loại bỏ quyền Local Admin của người dùng cuối; tách riêng tài khoản Domain Admin không cho đăng nhập máy trạm.", "applies_to": "Chặn cả WMI từ xa lẫn tạo WMI Subscription", "side_effect_vi": "Người dùng muốn cài ứng dụng phải dùng kho ứng dụng doanh nghiệp (Software Center/Company Portal)."}
            ]
        }
    },
    {
        "attack_id": "T1070.001",
        "technique_name": "Clear Windows Event Logs",
        "summary_vi": "Kẻ tấn công xoá sạch hoặc làm gián đoạn kênh nhật ký sự kiện (Security, System, PowerShell) nhằm xoá dấu vết xâm nhập trước khi rời đi hoặc kích hoạt mã độc phá hoại.",
        "review_status": "draft",
        "behavior": {
            "variants": [
                {
                    "name": "Xoá log qua tiện ích dòng lệnh `wevtutil` hoặc PowerShell",
                    "how_vi": "Chạy `wevtutil cl Security` (hoặc System, PowerShell) hay cmdlet `Clear-EventLog` / `Remove-EventLog` để dọn sạch nhật ký trên máy.",
                    "prerequisites_vi": "Quyền Administrator cục bộ hoặc đặc quyền `SeSecurityPrivilege`.",
                    "platforms": ["Windows"]
                },
                {
                    "name": "Vô hiệu hoá hoặc treo dịch vụ EventLog (`svchost -k LocalServiceNetworkRestricted`)",
                    "how_vi": "Thay vì phát lệnh xoá (sẽ để lại sự kiện 1102/104), kẻ tấn công tạm dừng luồng ghi của dịch vụ `EventLog` để các hành vi sau đó không được ghi nhận.",
                    "prerequisites_vi": "Quyền SYSTEM / Administrator.",
                    "platforms": ["Windows"]
                }
            ]
        },
        "artifacts": {
            "items": [
                {"variant": "Xoá kênh Security", "kind": "log", "detail_vi": "Windows Security EID 1102 ('The audit log was cleared') — luôn là sự kiện đầu tiên còn lại ngay sau khi xoá."},
                {"variant": "Xoá kênh khác", "kind": "log", "detail_vi": "Windows System EID 104 ('The System log file was cleared') ghi nhận tên kênh vừa bị xoá (System, Application, PowerShell...)."},
                {"variant": "Dùng CLI", "kind": "process", "detail_vi": "CommandLine của `wevtutil.exe` chứa `cl ` / `clear-log`, hoặc PowerShell chứa `Clear-EventLog` / `ClearEventLog`."}
            ],
            "baseline": [
                {"context_vi": "Sự kiện EID 1102 / 104", "normal_vi": "Gần như không bao giờ xảy ra trong vận hành bình thường; chỉ xuất hiện nếu IT dọn máy thủ công khi bàn giao hoặc khắc phục đĩa đầy.", "anomalous_vi": "Bất kỳ lúc nào xuất hiện EID 1102 hoặc 104 trên máy chủ/máy trạm đang hoạt động bình thường đều là cảnh báo mức độ cao."},
                {"context_vi": "Chạy lệnh `wevtutil`", "normal_vi": "IT dùng `wevtutil qe` để truy vấn log hoặc `wevtutil gl` để xem cấu hình.", "anomalous_vi": "`wevtutil` đi với động từ `cl` / `clear-log` hoặc `sl` kèm `/e:false` (tắt kênh log)."}
            ]
        },
        "telemetry": {
            "collect": [
                {"source": "Windows Security", "event": "EID 1102 (Audit log cleared)", "fields": ["SubjectUserName", "SubjectDomainName", "TimeCreated"], "enable_vi": "Bật mặc định trên Windows", "volume": "low", "why_vi": "Chứng cứ trực tiếp nhất của hành động xoá Security log."},
                {"source": "Windows System", "event": "EID 104 (Log file cleared)", "fields": ["SubjectUserName", "Channel"], "enable_vi": "Bật mặc định trên Windows", "volume": "low", "why_vi": "Bắt hành vi xoá các kênh System, PowerShell, TaskScheduler, Sysmon."},
                {"source": "Sysmon / WinSec", "event": "Sysmon EID 1 / Security 4688", "fields": ["Image", "CommandLine", "ParentImage", "User"], "enable_vi": "Bật Process Creation + CommandLine", "volume": "medium", "why_vi": "Lưu lại chính xác lệnh `wevtutil` và tiến trình cha đã phát lệnh trước khi log bị xoá."}
            ],
            "skip": [
                {"source": "Lưu log cục bộ không chuyển tiếp ra ngoài", "reason_vi": "Nếu chỉ lưu trên máy mà không đẩy về SIEM theo thời gian thực, khi kẻ tấn công xoá xong bạn chỉ còn thấy một dòng 1102 trống trơn."}
            ]
        },
        "detection": {
            "logic": [
                {"name": "Cảnh báo xoá Event Log tức thì", "logic_vi": "Phát cảnh báo High/Critical ngay khi nhận được Security EID 1102 hoặc System EID 104, kết hợp truy vấn toàn bộ log của máy đó 15 phút trước thời điểm xảy ra trên SIEM.", "fp_vi": "Cực thấp.", "tuning_vi": "Chỉ loại trừ nếu có quy trình bảo trì máy định kỳ có mã ticket xác nhận."},
                {"name": "Lệnh wevtutil hoặc PowerShell xoá/tắt log", "logic_vi": "Bắt CommandLine chứa `wevtutil` + (`cl ` / `clear-log` / `/e:false`) hoặc `Clear-EventLog`.", "fp_vi": "Cực thấp.", "tuning_vi": "Giữ độ nhạy tối đa kể cả trên máy trạm quản trị."}
            ]
        },
        "mitigation": {
            "items": [
                {"control": "Chuyển tiếp Log thời gian thực (WEF / SIEM Agent)", "mitre_id": "M1029", "config_vi": "Cài agent thu thập log đẩy liên tục về SIEM/Log Server tập trung bên ngoài máy trạm.", "applies_to": "Bảo toàn bằng chứng trước khi kẻ tấn công kịp xoá trên máy đích", "side_effect_vi": "Tăng băng thông mạng nội bộ; cần cấu hình nén và lọc bớt event nhiễu."},
                {"control": "Thu hồi quyền xoá log không cần thiết", "mitre_id": "M1022", "config_vi": "Giới hạn `Manage auditing and security log` (`SeSecurityPrivilege`) trong GPO chỉ cấp cho nhóm Administrators tối thiểu.", "applies_to": "Ngăn các tài khoản hỗ trợ cấp trung xoá dấu vết", "side_effect_vi": "Nhân viên hỗ trợ cấp thấp không tự dọn được log nếu cần; phải thông qua quy trình chuẩn."},
                {"control": "Giám sát Heartbeat của Agent thu log", "mitre_id": "M1047", "config_vi": "Thiết lập cảnh báo trên SIEM khi một máy chủ quan trọng đột ngột mất kết nối/ngừng gửi log > 15 phút trong giờ hoạt động.", "applies_to": "Phát hiện kỹ thuật làm treo dịch vụ EventLog mà không dùng lệnh xoá", "side_effect_vi": "Cần phân biệt với máy trạm tắt máy cuối ngày (chỉ nên bật rule mất heartbeat nhạy cho máy chủ 24/7)."}
            ]
        }
    },
    {
        "attack_id": "T1486",
        "technique_name": "Data Encrypted for Impact",
        "summary_vi": "Ransomware hoặc wiper mã hoá hàng loạt tệp người dùng/dữ liệu kinh doanh và thường xoá bản sao lưu Shadow Copies trước khi đòi tiền chuộc hoặc phá huỷ hệ thống.",
        "review_status": "draft",
        "behavior": {
            "variants": [
                {
                    "name": "Mã hoá cục bộ hàng loạt & xoá Shadow Copies",
                    "how_vi": "Tiến trình ransomware duyệt cây thư mục, đọc–mã hoá–đổi đuôi tệp hàng loạt đồng thời chạy `vssadmin`, `wbadmin` hoặc `bcdedit` để vô hiệu hoá khả năng khôi phục của Windows.",
                    "prerequisites_vi": "Quyền ghi vào thư mục dữ liệu; cần quyền Admin nếu muốn xoá Shadow Copies.",
                    "platforms": ["Windows", "Linux"]
                },
                {
                    "name": "Mã hoá từ xa qua SMB Share (Remote Encryption)",
                    "how_vi": "Từ một máy ít được giám sát hoặc máy không cài EDR, kẻ tấn công ánh xạ ổ đĩa mạng SMB tới File Server để mã hoá tệp từ xa mà không chạy binary trên Server.",
                    "prerequisites_vi": "Tài khoản có quyền ghi vào các share trên File Server.",
                    "platforms": ["Windows", "Linux"]
                }
            ]
        },
        "artifacts": {
            "items": [
                {"variant": "Chuẩn bị mã hoá", "kind": "process", "detail_vi": "Lệnh `vssadmin.exe delete shadows /all`, `wmic shadowcopy delete`, `bcdedit /set {default} recoveryenabled No` hoặc `wbadmin delete catalog`."},
                {"variant": "Mã hoá tệp", "kind": "file", "detail_vi": "Hàng trăm/nghìn sự kiện ghi đè hoặc đổi tên file sang đuôi lạ (`.locked`, `.enc`, `.crypted`) trong vài giây kèm tạo tệp hướng dẫn đòi tiền chuộc (`README*.txt`)."},
                {"variant": "Mã hoá từ xa SMB", "kind": "log", "detail_vi": "Security EID 5145 trên File Server ghi nhận một IP máy trạm duy nhất liên tục mở & sửa/xoá hàng nghìn file qua share trong thời gian ngắn."},
                {"variant": "Wiper / NotPetya", "kind": "file", "detail_vi": "Truy cập ghi trực tiếp xuống thiết bị vật lý `\\\\.\\PhysicalDrive0` và lên lịch khởi động lại gấp (`shutdown /r`)."}
            ],
            "baseline": [
                {"context_vi": "Tốc độ ghi/đổi tên file trên máy trạm", "normal_vi": "Người dùng hoặc công cụ nén file xử lý vài chục file trong một thư mục cụ thể.", "anomalous_vi": "Một tiến trình lạ không có chữ ký liên tục ghi mới/xoá file xuyên qua nhiều thư mục `Documents`, `Desktop`, ổ dữ liệu chung với tốc độ hàng chục file/giây."},
                {"context_vi": "Xoá Volume Shadow Copies", "normal_vi": "Chỉ thấy ở kịch bản sao lưu định kỳ đã khai báo rõ hoặc nhân viên IT dọn ổ đĩa khi xử lý sự cố.", "anomalous_vi": "Xuất hiện `vssadmin delete shadows` hoặc PowerShell gọi `Win32_ShadowCopy.Delete()` trên máy trạm/máy chủ đang chạy."}
            ]
        },
        "telemetry": {
            "collect": [
                {"source": "Sysmon / WinSec", "event": "Sysmon EID 1 / Security 4688", "fields": ["Image", "CommandLine", "ParentImage"], "enable_vi": "Bật Process Creation + CommandLine", "volume": "medium", "why_vi": "Bắt dấu hiệu chuẩn bị đặc trưng nhất (`vssadmin`, `bcdedit`, `wbadmin`) ngay trước khi dữ liệu bị mất hết."},
                {"source": "Sysmon", "event": "EID 11 & EID 23 (FileCreate / FileDelete)", "fields": ["Image", "TargetFilename"], "enable_vi": "Giám sát tên tệp ransom note hoặc mật độ tạo file đột biến", "volume": "high", "why_vi": "Phát hiện hành vi rải note và đổi đuôi file hàng loạt."},
                {"source": "Windows Security", "event": "EID 5145 (File Share)", "fields": ["SubjectUserName", "IpAddress", "ShareName", "RelativeTargetName"], "enable_vi": "Bật trên File Server quan trọng", "volume": "high", "why_vi": "Là tuyến phòng thủ duy nhất phát hiện mã hoá qua SMB từ máy khác trong mạng."}
            ],
            "skip": [
                {"source": "Sysmon EID 11 không lọc cho thư mục cache trình duyệt/IDE", "reason_vi": "Chrome/Edge và trình biên dịch tạo hàng nghìn file tạm mỗi giờ; phải loại trừ cache trình duyệt và thư mục build code để tránh ngập log."}
            ]
        },
        "detection": {
            "logic": [
                {"name": "Xoá Shadow Copy / Vô hiệu hoá Recovery", "logic_vi": "Cảnh báo ngay khi CommandLine chứa `vssadmin` + `delete shadows`, `shadowcopy delete`, `wbadmin` + `delete`, hoặc `bcdedit` + `recoveryenabled` + `no`.", "fp_vi": "Cực thấp — xứng đáng mức Critical và cô lập máy tự động.", "tuning_vi": "Nếu có phần mềm backup dọn snapshot hợp lệ, lọc theo tiến trình cha của chính agent backup đó."},
                {"name": "Bùng nổ sửa/xoá tệp trên Share SMB", "logic_vi": "Đếm theo cửa sổ 1 phút trên EID 5145: nếu cùng 1 `IpAddress` thực hiện > 200 thao tác ghi/xoá với đuôi file bất thường trong thư mục chia sẻ -> cảnh báo.", "fp_vi": "Thấp: đôi khi xảy ra khi người dùng copy cả dự án hàng nghìn file.", "tuning_vi": "Phân biệt thao tác `Read` và thao tác `Write/Delete` kèm phát hiện xuất hiện tên file `README`/`DECRYPT`."}
            ]
        },
        "mitigation": {
            "items": [
                {"control": "Bản sao lưu Ngoại tuyến & Bất biến (3-2-1 Immutable Backups)", "mitre_id": "M1053", "config_vi": "Lưu tối thiểu 1 bản backup tách biệt mạng hoàn toàn (offline/air-gapped) hoặc bật Object Lock bất biến để Admin bị lộ mật khẩu cũng không xoá được.", "applies_to": "Đảm bảo phục hồi 100% dù bị ransomware hoặc wiper phá hỏng toàn bộ hệ thống trực tuyến", "side_effect_vi": "Chi phí lưu trữ tăng và thời gian khôi phục (RTO) cần được diễn tập định kỳ."},
                {"control": "Controlled Folder Access (CFA)", "mitre_id": "M1040", "config_vi": "Bật Controlled Folder Access trong Microsoft Defender để chỉ ứng dụng tin cậy được sửa tệp trong `Documents`, `Desktop`, thư mục dữ liệu.", "applies_to": "Chặn tiến trình ransomware lạ ghi đè dữ liệu cá nhân", "side_effect_vi": "Phần mềm đặc thù tự viết chưa ký số sẽ bị chặn lưu file cho tới khi Admin thêm vào danh sách cho phép."},
                {"control": "Giới hạn quyền SMB Share & Phân tách mạng", "mitre_id": "M1030", "config_vi": "Không cấp quyền Write toàn phần trên File Share khi người dùng chỉ cần đọc; chia tách vùng máy chủ lưu trữ.", "applies_to": "Giảm bán kính nổ của mã hoá từ xa", "side_effect_vi": "Cần rà soát lại phân quyền nhóm thư mục định kỳ."}
            ]
        }
    },
    {
        "attack_id": "T1547.001",
        "technique_name": "Registry Run Keys / Startup Folder",
        "summary_vi": "Thêm khoá vào Registry (`Run`, `RunOnce`) hoặc đặt tệp/shortcut vào thư mục `Startup` để payload tự khởi chạy mỗi lần người dùng đăng nhập.",
        "review_status": "draft",
        "behavior": {
            "variants": [
                {
                    "name": "Ghi khoá Run / RunOnce trong Registry",
                    "how_vi": "Sửa `HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run` (không cần Admin) hoặc `HKLM\\...\\Run` (cần Admin) trỏ tới tệp thực thi hoặc câu lệnh script.",
                    "prerequisites_vi": "Quyền người dùng hiện tại (cho HKCU) hoặc Administrator (cho HKLM).",
                    "platforms": ["Windows"]
                },
                {
                    "name": "Thả tệp thực thi hoặc Shortcut (.lnk) vào Startup Folder",
                    "how_vi": "Đặt trực tiếp `.exe`, `.bat`, `.vbs` hoặc `.lnk` trỏ tới PowerShell vào `%APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs\\Startup`.",
                    "prerequisites_vi": "Quyền ghi vào thư mục Startup của người dùng hoặc All Users.",
                    "platforms": ["Windows"]
                }
            ]
        },
        "artifacts": {
            "items": [
                {"variant": "Registry Run", "kind": "registry", "detail_vi": "Sysmon EID 13 (RegistryEvent Value Set) sửa giá trị dưới `...\\CurrentVersion\\Run`, `RunOnce`, `Policies\\Explorer\\Run`."},
                {"variant": "Registry CLI", "kind": "process", "detail_vi": "Dòng lệnh `reg.exe add` hoặc PowerShell `Set-ItemProperty` / `New-ItemProperty` nhắm tới khoá `\\CurrentVersion\\Run`."},
                {"variant": "Startup Folder", "kind": "file", "detail_vi": "Sysmon EID 11 tạo tệp mới trong `\\Start Menu\\Programs\\Startup\\`."},
                {"variant": "Kích hoạt sau restart", "kind": "process", "detail_vi": "`explorer.exe` hoặc `userinit.exe` sinh ra tiến trình từ đường dẫn lạ ngay thời điểm người dùng vừa logon."}
            ],
            "baseline": [
                {"context_vi": "Giá trị dữ liệu trong khoá Run", "normal_vi": "Trỏ tới đường dẫn ứng dụng cài đặt chuẩn trong `C:\\Program Files\\...` (OneDrive, Teams, Unikey, driver âm thanh) có chữ ký số rõ ràng.", "anomalous_vi": "Giá trị trỏ tới `AppData`, `Temp`, `Users\\Public`, hoặc gọi thẳng `cmd.exe`, `powershell.exe`, `mshta.exe`, `rundll32.exe`, `wscript.exe`."},
                {"context_vi": "Tiến trình thực hiện thao tác ghi Run Key", "normal_vi": "Bộ cài hợp pháp (`msiexec.exe`, trình cài đặt phần mềm đã ký số).", "anomalous_vi": "Tiến trình script, `reg.exe` được gọi từ shell/tài liệu Office, hoặc tệp nhị phân chạy từ `Temp`."}
            ]
        },
        "telemetry": {
            "collect": [
                {"source": "Sysmon", "event": "EID 13 (RegistryEvent - Value Set)", "fields": ["Image", "TargetObject", "Details"], "enable_vi": "Cấu hình Sysmon giám sát nhánh `CurrentVersion\\Run` và `RunOnce`", "volume": "low", "why_vi": "Thấy ngay cả tiến trình nào ghi, ghi vào key nào và giá trị `Details` trỏ tới lệnh gì."},
                {"source": "Sysmon", "event": "EID 11 (FileCreate)", "fields": ["Image", "TargetFilename"], "enable_vi": "Lọc đường dẫn chứa `\\Start Menu\\Programs\\Startup\\`", "volume": "low", "why_vi": "Gần như không nhiễu và bắt 100% biến thể thả file vào Startup."},
                {"source": "Sysmon / WinSec", "event": "Sysmon EID 1 / Security 4688", "fields": ["Image", "CommandLine", "ParentImage"], "enable_vi": "Bật Process Creation + CommandLine", "volume": "medium", "why_vi": "Bắt lệnh `reg add ...\\Run` ngay khi chạy."}
            ],
            "skip": [
                {"source": "Windows Security 4657 (Registry Value Modified) bật rộng toàn Registry", "reason_vi": "Rất nặng và cần cấu hình SACL phức tạp trên từng khoá; nếu đã có Sysmon EID 13 thì không cần bật 4657 trên toàn máy trạm."}
            ]
        },
        "detection": {
            "logic": [
                {"name": "Khoá Run trỏ tới vùng người dùng hoặc LOLBin", "logic_vi": "Bắt Sysmon EID 13 vào `\\CurrentVersion\\Run*` mà trường `Details` chứa `\\AppData\\`, `\\Temp\\`, `\\Public\\`, `powershell`, `cmd.exe`, `wscript`, `mshta`, `rundll32`.", "fp_vi": "Thấp: vài app chat/update tự cài vào AppData\\Local.", "tuning_vi": "Loại trừ các đường dẫn đã biết của Teams/Slack/Discord/Chrome theo đường dẫn cố định."},
                {"name": "Thả tệp thực thi/LNK mới vào thư mục Startup", "logic_vi": "Cảnh báo mọi Sysmon EID 11 vào `\\Programs\\Startup\\` (trừ khi `Image` là trình cài đặt msiexec tin cậy).", "fp_vi": "Rất thấp trong doanh nghiệp.", "tuning_vi": "Kiểm tra nhanh nội dung target của file `.lnk` nếu phát hiện."}
            ]
        },
        "mitigation": {
            "items": [
                {"control": "Rà soát định kỳ với Sysinternals Autoruns", "mitre_id": "M1047", "config_vi": "Định kỳ đối chiếu baseline các mục tự khởi chạy (Autoruns/EDR query) trên máy chủ và nhóm máy nhạy cảm.", "applies_to": "Phát hiện bám trụ còn sót từ trước khi cài cảm biến", "side_effect_vi": "Tốn công vận hành nếu làm thủ công; nên tự động hoá qua công cụ EDR/osquery."},
                {"control": "Chặn thực thi từ AppData/Temp bằng AppLocker", "mitre_id": "M1038", "config_vi": "Áp dụng AppLocker chặn chạy tệp `.exe`, `.vbs`, `.js` trong `%APPDATA%` và `%TEMP%`.", "applies_to": "Dù kẻ tấn công tạo được Run key trỏ tới payload trong AppData, Windows vẫn chặn chạy lúc logon", "side_effect_vi": "Cần cấu hình ngoại lệ cho ứng dụng hợp lệ cài ở user profile."},
                {"control": "ASR Rule: Block persistence through WMI and Startup", "mitre_id": "M1042", "config_vi": "Kết hợp rule ASR chặn script và công cụ Office sinh tiến trình con sửa Registry.", "applies_to": "Ngăn ngay từ khâu thả persistence", "side_effect_vi": "Thử nghiệm Audit mode trước khi enforce toàn công ty."}
            ]
        }
    },
    {
        "attack_id": "T1204.002",
        "technique_name": "Malicious File",
        "summary_vi": "Kẻ tấn công đánh lừa người dùng tự tay mở tệp độc hại (tài liệu Office chứa macro, shortcut `.lnk`, `.iso`, `.hta`, file nén chứa EXE giả danh PDF).",
        "review_status": "draft",
        "behavior": {
            "variants": [
                {
                    "name": "Tệp Shortcut (.lnk) hoặc tệp lưu trữ ảo (.iso / .img) giả danh tài liệu",
                    "how_vi": "Người dùng giải nén file `.zip` hoặc mount `.iso` rồi click đúp vào tệp `.lnk` mang biểu tượng PDF/Word; shortcut này ngầm gọi `cmd.exe`, `powershell.exe` hoặc `mshta.exe`.",
                    "prerequisites_vi": "Người dùng tải tệp qua email/web và mở trực tiếp.",
                    "platforms": ["Windows", "macOS", "Linux"]
                },
                {
                    "name": "Tài liệu Office chứa Macro hoặc liên kết đối tượng nhúng",
                    "how_vi": "Mở tệp `.docm`/`.xlsm` rồi bấm 'Enable Content' khiến tiến trình Word/Excel sinh ra shell thực thi mã độc.",
                    "prerequisites_vi": "Macro không bị chặn hoàn toàn từ Internet.",
                    "platforms": ["Windows", "macOS"]
                }
            ]
        },
        "artifacts": {
            "items": [
                {"variant": "Mọi biến thể tải từ mạng", "kind": "file", "detail_vi": "Luồng dữ liệu thay thế `Zone.Identifier` (Mark-of-the-Web - MOTW) đánh dấu tệp tải từ `ZoneId=3` (Internet)."},
                {"variant": "Mở tệp .lnk / .iso", "kind": "process", "detail_vi": "`explorer.exe` sinh ra `cmd.exe`, `powershell.exe`, `mshta.exe`, `wscript.exe` với tham số đường dẫn từ `Downloads` hoặc ổ đĩa ảo `D:\\`/`E:\\` mới mount."},
                {"variant": "Tài liệu Office", "kind": "process", "detail_vi": "`winword.exe` / `excel.exe` / `powerpnt.exe` sinh bất kỳ tiến trình script/CLI nào."},
                {"variant": "Giải nén từ Email", "kind": "file", "detail_vi": "Tệp lạ được giải nén trong `%LOCALAPPDATA%\\Microsoft\\Windows\\INetCache\\Content.Outlook\\` hoặc `Temp`."}
            ],
            "baseline": [
                {"context_vi": "Tiến trình con của Office", "normal_vi": "Word/Excel hầu như không bao giờ sinh `cmd.exe`, `powershell.exe`, `wscript.exe`, `rundll32.exe` trong thao tác soạn thảo thông thường.", "anomalous_vi": "Bất kỳ tiến trình dòng lệnh/script nào có cha là ứng dụng Office."},
                {"context_vi": "Tệp tải từ Internet", "normal_vi": "Người dùng mở file PDF, DOCX, XLSX xem nội dung thuần tuý.", "anomalous_vi": "Người dùng vừa tải xong `.zip`/`.iso`/`.lnk` từ trình duyệt/Outlook thì ngay sau đó xuất hiện tiến trình `mshta.exe`/`powershell.exe`."}
            ]
        },
        "telemetry": {
            "collect": [
                {"source": "Sysmon / WinSec", "event": "Sysmon EID 1 / Security 4688", "fields": ["ParentImage", "Image", "CommandLine", "CurrentDirectory"], "enable_vi": "Bật Process Creation + CommandLine", "volume": "medium", "why_vi": "Thấy rõ `explorer.exe` hoặc `winword.exe` đang kích hoạt công cụ gì ngay sau khi người dùng click."},
                {"source": "Sysmon", "event": "EID 15 (FileCreateStreamHash)", "fields": ["TargetFilename", "Contents"], "enable_vi": "Cấu hình Sysmon giám sát `:Zone.Identifier` cho thư mục Downloads/Temp", "volume": "low", "why_vi": "Chứng minh tệp vừa chạy có nguồn gốc tải từ Internet/Email (`HostUrl`, `ReferrerUrl`)."},
                {"source": "Windows Security / AppLocker", "event": "Microsoft-Windows-AppLocker/EXE and DLL", "fields": ["FilePath", "User", "Fqbn"], "enable_vi": "Bật AppLocker ở chế độ Audit ngay cả khi chưa chặn", "volume": "medium", "why_vi": "Ghi lại toàn bộ tệp chưa ký số chạy từ Downloads/Temp."}
            ],
            "skip": [
                {"source": "Log mở tệp đọc thông thường không gắn tiến trình", "reason_vi": "Mở file DOCX/PDF sạch không tạo sự kiện thực thi nguy hiểm; chỉ cần giám sát thời điểm tạo tiến trình con hoặc tệp có đuôi thực thi/script."}
            ]
        },
        "detection": {
            "logic": [
                {"name": "Office sinh tiến trình con bất thường", "logic_vi": "Bắt `ParentImage` là `winword.exe`, `excel.exe`, `powerpnt.exe`, `outlook.exe` và `Image` là `cmd.exe`, `powershell.exe`, `wscript.exe`, `cscript.exe`, `mshta.exe`, `rundll32.exe`, `regsvr32.exe`.", "fp_vi": "Rất thấp.", "tuning_vi": "Mặc định ưu tiên mức High; xác minh nhanh tên file tài liệu đang mở qua CommandLine của tiến trình cha."},
                {"name": "Explorer sinh LOLBin từ Downloads / Temp / Outlook Cache", "logic_vi": "Bắt `ParentImage` là `explorer.exe` sinh ra `mshta.exe`, `wscript.exe`, `powershell.exe -enc` với đường dẫn tham số nằm trong `\\Downloads\\`, `\\Content.Outlook\\`, `\\Temp\\`.", "fp_vi": "Thấp.", "tuning_vi": "Nếu là bộ cài phần mềm hợp lệ của IT, whitelist theo hash hoặc chữ ký."}
            ]
        },
        "mitigation": {
            "items": [
                {"control": "Chặn Macro từ Internet mặc định (MOTW Block)", "mitre_id": "M1049", "config_vi": "Giữ cấu hình mặc định Microsoft 365 chặn macro trên tệp có `Zone.Identifier` (không cho phép bấm Enable Content).", "applies_to": "Triệt tiêu hoàn toàn đường tấn công qua Macro Office đính kèm", "side_effect_vi": "File Excel macro tải từ web nội bộ chưa khai báo Trusted Sites sẽ bị chặn chạy macro."},
                {"control": "Chặn các phần mở rộng nguy hiểm qua Email/Browser & ASR", "mitre_id": "M1021", "config_vi": "Chặn `.iso`, `.img`, `.lnk`, `.hta`, `.vbs`, `.js` ở Mail Gateway và ẩn/đổi trình mở mặc định của `.js`/`.vbs` sang Notepad.", "applies_to": "Ngăn người dùng vô tình click đúp chạy script hoặc mount đĩa giả danh PDF", "side_effect_vi": "Nhân viên IT gửi script nội bộ qua email sẽ phải đóng gói qua kho nội bộ thay vì đính kèm trực tiếp."},
                {"control": "Đào tạo nhận biết phần mở rộng kép & giả danh", "mitre_id": "M1017", "config_vi": "Bật hiển thị đuôi file mặc định trong Windows Explorer (`HideFileExt = 0`) qua GPO.", "applies_to": "Giúp người dùng thấy ngay `hoadon.pdf.lnk` thay vì tưởng nhầm là file PDF", "side_effect_vi": "Không có tác dụng phụ kỹ thuật, giúp người dùng cẩn trọng hơn."}
            ]
        }
    },
    {
        "attack_id": "T1566.001",
        "technique_name": "Spearphishing Attachment",
        "summary_vi": "Kẻ tấn công gửi email nhắm mục tiêu kèm tệp đính kèm chứa mã độc hoặc tài liệu bẫy để lấy chỗ đứng ban đầu bên trong tổ chức.",
        "review_status": "draft",
        "behavior": {
            "variants": [
                {
                    "name": "Đính kèm tệp nén có mật khẩu để qua mặt máy quét Email",
                    "how_vi": "Gửi file `.zip`/`.rar` có đặt mật khẩu ghi ngay trong nội dung email khiến bộ lọc antivirus ở Email Gateway không thể giải nén kiểm tra bên trong.",
                    "prerequisites_vi": "Email Gateway chưa có chính sách cách ly tệp nén đặt mật khẩu từ bên ngoài.",
                    "platforms": ["Windows", "macOS", "Linux"]
                },
                {
                    "name": "Đính kèm tài liệu Office / PDF chứa liên kết hoặc payload ẩn",
                    "how_vi": "Dùng tệp `.docx`, `.xlsx`, `.pdf`, hoặc `.html` dẫn dụ người dùng kích hoạt nội dung hoặc mở ra đường tải giai đoạn tiếp theo.",
                    "prerequisites_vi": "Email lọt qua bộ lọc anti-phishing.",
                    "platforms": ["Windows", "macOS", "Linux"]
                }
            ]
        },
        "artifacts": {
            "items": [
                {"variant": "Mọi biến thể", "kind": "log", "detail_vi": "Mail Gateway / Exchange / M365 Defender log ghi nhận Sender, Subject, AttachmentName, AttachmentHash, kết quả xác thực SPF/DKIM/DMARC."},
                {"variant": "Khi người dùng mở", "kind": "file", "detail_vi": "Tệp được Outlook lưu tạm trong `%LOCALAPPDATA%\\Microsoft\\Windows\\INetCache\\Content.Outlook\\<random>\\` trước khi mở."},
                {"variant": "Khi chạy payload", "kind": "process", "detail_vi": "`outlook.exe` (hoặc trình đọc PDF/Office được mở từ Outlook) sinh tiến trình shell hoặc kết nối mạng bất thường."}
            ],
            "baseline": [
                {"context_vi": "Nguồn gửi & xác thực Email", "normal_vi": "Email từ đối tác thực tế vượt qua cả SPF, DKIM và DMARC; tên miền chính xác.", "anomalous_vi": "Tên hiển thị giả danh sếp/đối tác nhưng địa chỉ thật là domain mới tạo (< 30 ngày) hoặc lỗi DMARC/SPF, kèm tệp `.zip`/`.html`/`.iso`."},
                {"context_vi": "Hành vi sau khi mở đính kèm", "normal_vi": "Chỉ đọc nội dung tài liệu trong cửa sổ Word/Acrobat/Excel rồi đóng.", "anomalous_vi": "Ngay sau khi mở file từ thư mục `Content.Outlook`, máy phát sinh tiến trình PowerShell/cmd/curl hoặc tạo kết nối tới IP mới."}
            ]
        },
        "telemetry": {
            "collect": [
                {"source": "Email Security Gateway / M365", "event": "Email Delivery & Attachment Logs", "fields": ["SenderFromAddress", "Recipient", "Subject", "FileName", "SHA256", "AuthenticationDetails"], "enable_vi": "Bật xuất log Email Gateway về SIEM", "volume": "medium", "why_vi": "Liên kết được ai đã gửi tệp độc hại tới bao nhiêu người trong công ty để thu hồi hàng loạt."},
                {"source": "Sysmon", "event": "EID 11 (FileCreate)", "fields": ["Image", "TargetFilename"], "enable_vi": "Giám sát đường dẫn `\\Content.Outlook\\` cho các file không phải ảnh/tài liệu chuẩn", "volume": "low", "why_vi": "Xác định nhanh người dùng đã thực sự bấm lưu/mở tệp đính kèm trên máy."},
                {"source": "Sysmon / WinSec", "event": "Sysmon EID 1 / Security 4688", "fields": ["ParentImage", "Image", "CommandLine"], "enable_vi": "Bật Process Creation + CommandLine", "volume": "medium", "why_vi": "Bắt bước tiếp theo khi `outlook.exe` hoặc ứng dụng đọc file kích hoạt payload."}
            ],
            "skip": [
                {"source": "Toàn bộ nội dung thân email của mọi nhân viên đổ về EDR", "reason_vi": "Vi phạm quyền riêng tư và tốn chi phí lưu trữ lớn; chỉ cần metadata từ Email Gateway + hành vi trên endpoint khi mở file."}
            ]
        },
        "detection": {
            "logic": [
                {"name": "Outlook sinh tiến trình thực thi lệnh", "logic_vi": "Bắt `ParentImage` là `\\outlook.exe` sinh ra bất kỳ trình thông dịch nào (`powershell.exe`, `cmd.exe`, `mshta.exe`, `wscript.exe`, `curl.exe`).", "fp_vi": "Gần như bằng 0.", "tuning_vi": "Cảnh báo ngay lập tức và kiểm tra hộp thư người dùng liên quan."},
                {"name": "Tương quan Email đính kèm file nén/nguy hiểm với thực thi endpoint", "logic_vi": "Khi Mail Gateway báo có file `.zip`/`.rar`/`.html`/`.iso` từ ngoài tổ chức và trong vòng 15 phút trên máy người nhận có tệp mới trong `Content.Outlook` kèm tiến trình con lạ.", "fp_vi": "Thấp.", "tuning_vi": "Ưu tiên những email từ tên miền mới đăng ký hoặc không đạt DMARC."}
            ]
        },
        "mitigation": {
            "items": [
                {"control": "Cách ly & Sandboxing tệp đính kèm tại Email Gateway", "mitre_id": "M1021", "config_vi": "Chặn tuyệt đối `.exe`, `.bat`, `.vbs`, `.js`, `.iso`, `.lnk`, `.hta` và giữ kiểm duyệt thủ công với `.zip`/`.rar` có đặt mật khẩu.", "applies_to": "Ngăn phần lớn payload tới được hộp thư người dùng", "side_effect_vi": "Các file nén có mật khẩu hợp lệ từ khách hàng cần quy trình xác nhận hoặc truyền qua cổng chia sẻ an toàn."},
                {"control": "Xác thực Email SPF / DKIM / DMARC (p=reject)", "mitre_id": "M1054", "config_vi": "Siết chặt DMARC ở chế độ `quarantine`/`reject` cho tên miền nội bộ và gắn banner cảnh báo `[EXTERNAL]` cho email từ ngoài.", "applies_to": "Chặn email giả mạo danh tính nội bộ", "side_effect_vi": "Hệ thống bên thứ ba gửi email thay cho công ty (marketing, hoá đơn) phải được khai báo vào SPF/DKIM trước."},
                {"control": "Đào tạo diễn tập nhận diện Phishing", "mitre_id": "M1017", "config_vi": "Cung cấp nút 'Report Phishing' ngay trên thanh công cụ Outlook để SOC xử lý và thu hồi email hàng loạt.", "applies_to": "Phát hiện sớm các chiến dịch lừa đảo vượt qua bộ lọc tự động", "side_effect_vi": "Có thể tăng số lượng ticket báo nhầm ban đầu từ nhân viên cẩn thận."}
            ]
        }
    },
    {
        "attack_id": "T1218.005",
        "technique_name": "Mshta",
        "summary_vi": "Lạm dụng tiện ích `mshta.exe` (Microsoft HTML Application Host) để tải và thực thi trực tiếp mã VBScript/JScript từ tệp `.hta` cục bộ hoặc thẳng từ URL từ xa.",
        "review_status": "draft",
        "behavior": {
            "variants": [
                {
                    "name": "Thực thi payload từ xa qua URL (`mshta http://...`)",
                    "how_vi": "Gọi trực tiếp `mshta.exe` kèm đường dẫn URL; `mshta.exe` tự tải nội dung HTML/HTA và chạy phần script bên trong mà không cần tạo file `.hta` trên ổ đĩa.",
                    "prerequisites_vi": "Máy trạm kết nối được tới máy chủ chứa payload.",
                    "platforms": ["Windows"]
                },
                {
                    "name": "Chạy mã inline bằng tham số `javascript:` hoặc `vbscript:`",
                    "how_vi": "Truyền thẳng đoạn script nhỏ vào CommandLine của `mshta.exe` để khởi chạy PowerShell hoặc tải payload giai đoạn sau.",
                    "prerequisites_vi": "`mshta.exe` chưa bị AppLocker/WDAC chặn.",
                    "platforms": ["Windows"]
                }
            ]
        },
        "artifacts": {
            "items": [
                {"variant": "URL từ xa", "kind": "process", "detail_vi": "CommandLine của `mshta.exe` chứa `http://` hoặc `https://`."},
                {"variant": "Inline script", "kind": "process", "detail_vi": "CommandLine của `mshta.exe` chứa `javascript:`, `vbscript:`, `Execute`, `WScript.Shell` hoặc `GetObject`."},
                {"variant": "Thực thi tiếp", "kind": "process", "detail_vi": "`mshta.exe` sinh tiến trình con (`powershell.exe`, `cmd.exe`, `rundll32.exe`) hoặc mở kết nối mạng ra ngoài (Sysmon EID 3)."}
            ],
            "baseline": [
                {"context_vi": "Tần suất chạy `mshta.exe` trong doanh nghiệp", "normal_vi": "Gần như bằng 0 trong môi trường hiện đại; thỉnh thoảng còn sót trong vài phần mềm kế toán/ERP nội bộ viết từ thời cũ.", "anomalous_vi": "Xuất hiện `mshta.exe` được gọi từ shortcut, Office, WMI, hoặc mang tham số URL/script inline."},
                {"context_vi": "Kết nối mạng của `mshta.exe`", "normal_vi": "Không nên kết nối tới địa chỉ IP công cộng bên ngoài.", "anomalous_vi": "`mshta.exe` tải nội dung từ máy chủ ngoài Internet."}
            ]
        },
        "telemetry": {
            "collect": [
                {"source": "Sysmon / WinSec", "event": "Sysmon EID 1 / Security 4688", "fields": ["Image", "CommandLine", "ParentImage", "User"], "enable_vi": "Bật Process Creation + CommandLine", "volume": "medium", "why_vi": "Bắt trọn toàn bộ dòng lệnh gọi `mshta.exe` — độ chính xác rất cao."},
                {"source": "Sysmon", "event": "EID 3 (Network Connection)", "fields": ["Image", "DestinationIp", "DestinationPort"], "enable_vi": "Cấu hình rule cho `Image endswith \\mshta.exe`", "volume": "low", "why_vi": "Phát hiện ngay khi `mshta.exe` ra mạng tải HTA ngay cả khi URL không lộ trực tiếp trên dòng lệnh."},
                {"source": "Sysmon", "event": "EID 7 (ImageLoad)", "fields": ["Image", "ImageLoaded"], "enable_vi": "Theo dõi `mshta.exe` nạp `scrobj.dll` hoặc `System.Management.Automation.dll`", "volume": "low", "why_vi": "Phát hiện HTA gọi ngược vào scriptlet COM hoặc .NET."}
            ],
            "skip": [
                {"source": "Log chi tiết trình duyệt Edge/Chrome cho riêng kỹ thuật này", "reason_vi": "`mshta.exe` là tiến trình độc lập, không chạy trong sandbox trình duyệt nên Process Creation và Sysmon EID 3 đã đủ chính xác."}
            ]
        },
        "detection": {
            "logic": [
                {"name": "Mshta gọi URL hoặc script inline", "logic_vi": "Bắt `Image` kết thúc bằng `\\mshta.exe` khi `CommandLine` chứa `http://`, `https://`, `javascript:`, `vbscript:`, hoặc trỏ tới file trong `\\Temp\\`, `\\AppData\\`, `\\Downloads\\`.", "fp_vi": "Cực thấp.", "tuning_vi": "Chặn/cảnh báo High ngay lập tức trừ khi hệ thống ERP cũ có whitelist chính xác."},
                {"name": "Mshta sinh tiến trình shell hoặc ra mạng", "logic_vi": "Cảnh báo khi `ParentImage` là `\\mshta.exe` sinh ra `cmd.exe`/`powershell.exe`, hoặc `mshta.exe` mở kết nối EID 3 ra ngoài.", "fp_vi": "Gần như bằng 0.", "tuning_vi": "Rất phù hợp để tự động cô lập máy trạm trên EDR."}
            ]
        },
        "mitigation": {
            "items": [
                {"control": "Chặn hoàn toàn `mshta.exe` bằng AppLocker / WDAC", "mitre_id": "M1038", "config_vi": "Tạo rule AppLocker/WDAC Deny trực tiếp tệp `%WINDIR%\\System32\\mshta.exe` và `SysWOW64\\mshta.exe` trên máy trạm người dùng.", "applies_to": "Loại bỏ hoàn toàn bề mặt tấn công T1218.005", "side_effect_vi": "Nếu có ứng dụng nội bộ rất cũ vẫn dùng file `.hta`, cần kiểm tra trước và đưa ứng dụng đó lên máy chủ riêng hoặc viết lại."},
                {"control": "Đổi ứng dụng mặc định cho đuôi `.hta`", "mitre_id": "M1042", "config_vi": "Áp dụng GPO ánh xạ phần mở rộng `.hta` sang Notepad thay vì `mshta.exe`.", "applies_to": "Ngăn người dùng vô tình chạy `.hta` khi bấm đúp từ Downloads/Email", "side_effect_vi": "Không ảnh hưởng nếu kẻ tấn công gọi thẳng `mshta.exe` qua CommandLine (cần kết hợp AppLocker)."},
                {"control": "Chặn tại Proxy & Email Gateway", "mitre_id": "M1021", "config_vi": "Chặn tệp `.hta` qua email và chặn User-Agent đặc trưng của `mshta` ở Web Proxy.", "applies_to": "Ngăn giao đoạn tải file HTA ban đầu", "side_effect_vi": "Ít ảnh hưởng người dùng bình thường."}
            ]
        }
    },
    {
        "attack_id": "T1053.005",
        "technique_name": "Scheduled Task",
        "summary_vi": "Tạo hoặc sửa tác vụ định kỳ trong Windows Task Scheduler (`schtasks`, PowerShell `Register-ScheduledTask`, hoặc API COM) để duy trì bám trụ hoặc thực thi quyền SYSTEM.",
        "review_status": "draft",
        "behavior": {
            "variants": [
                {
                    "name": "Tạo tác vụ qua dòng lệnh `schtasks.exe` hoặc PowerShell",
                    "how_vi": "Dùng `schtasks /create /tn ... /tr ... /sc ...` hoặc `Register-ScheduledTask` để hẹn giờ chạy lại payload mỗi lần đăng nhập hoặc mỗi X phút.",
                    "prerequisites_vi": "Quyền người dùng thường (chạy ở ngữ cảnh User) hoặc Admin (chạy ở ngữ cảnh `SYSTEM`).",
                    "platforms": ["Windows"]
                },
                {
                    "name": "Tạo từ xa qua mạng (`schtasks /s <target>` hoặc RPC ATSvc)",
                    "how_vi": "Kết nối tới máy khác thông qua giao diện RPC của Task Scheduler để đẩy lệnh thực thi trên máy đích (tương tự cơ chế di chuyển ngang).",
                    "prerequisites_vi": "Quyền Local Admin trên máy đích và thông cổng RPC.",
                    "platforms": ["Windows"]
                }
            ]
        },
        "artifacts": {
            "items": [
                {"variant": "Mọi biến thể", "kind": "log", "detail_vi": "Windows Security EID 4698 (A scheduled task was created) và EID 4702 (updated) chứa toàn bộ XML định nghĩa hành động (`<Command>`, `<Arguments>`, `<UserId>`)."},
                {"variant": "TaskScheduler Operational", "kind": "log", "detail_vi": "Kênh `TaskScheduler/Operational` EID 106 (Task Registered), EID 140 (Task Updated), EID 200 (Action Started)."},
                {"variant": "File trên đĩa", "kind": "file", "detail_vi": "Tệp XML định nghĩa task được tạo mới trong `C:\\Windows\\System32\\Tasks\\` (Sysmon EID 11)."},
                {"variant": "Dùng CLI", "kind": "process", "detail_vi": "CommandLine của `schtasks.exe` chứa `/create` hoặc `/change`."}
            ],
            "baseline": [
                {"context_vi": "Nội dung hành động (`<Command>`) trong XML của 4698", "normal_vi": "Trỏ tới công cụ cập nhật phần mềm chuẩn trong `Program Files` (GoogleUpdate, EdgeUpdate, Adobe) hoặc dọn dẹp hệ thống.", "anomalous_vi": "Trỏ tới `powershell.exe`, `cmd.exe`, `mshta.exe`, `rundll32.exe`, `wscript.exe` hoặc file nằm trong `AppData`, `Temp`, `Users\\Public`."},
                {"context_vi": "Tần suất chạy Task & quyền thực thi", "normal_vi": "Chạy theo ngày/tuần khi máy rảnh rỗi.", "anomalous_vi": "Task mới tạo chạy lặp lại mỗi 1–5 phút hoặc cấu hình chạy dưới quyền `NT AUTHORITY\\SYSTEM` nhưng trỏ vào file ở thư mục người dùng."}
            ]
        },
        "telemetry": {
            "collect": [
                {"source": "Windows Security", "event": "EID 4698 & 4702 (Scheduled Task Created/Updated)", "fields": ["TaskName", "TaskContent", "SubjectUserName"], "enable_vi": "Bật GPO: Audit Other Object Access Events (Success)", "volume": "low", "why_vi": "Bắt buộc phải bật chính sách này vì mặc định Windows tắt 4698; XML trong `TaskContent` phơi bày mọi biến thể kể cả tạo qua API COM không dùng CLI."},
                {"source": "Sysmon / WinSec", "event": "Sysmon EID 1 / Security 4688", "fields": ["Image", "CommandLine", "ParentImage", "User"], "enable_vi": "Bật Process Creation + CommandLine", "volume": "medium", "why_vi": "Bắt ngay hành vi chạy `schtasks /create` hoặc `schtasks /s <remote_ip>`."},
                {"source": "Sysmon", "event": "EID 11 (FileCreate)", "fields": ["Image", "TargetFilename"], "enable_vi": "Lọc đường dẫn `C:\\Windows\\System32\\Tasks\\`", "volume": "low", "why_vi": "Bắt nhanh thời điểm file cấu hình task được tạo trên đĩa ngay cả khi chưa bật EID 4698."}
            ],
            "skip": [
                {"source": "TaskScheduler/Operational EID 100/102/201 (Task Completed) cho mọi task hệ thống", "reason_vi": "Windows tự chạy hàng chục task bảo trì nền mỗi giờ; chỉ cần tập trung vào thời điểm tạo/sửa task (4698/4702/106/140)."}
            ]
        },
        "detection": {
            "logic": [
                {"name": "Scheduled Task mới chạy script hoặc từ vùng thư mục người dùng", "logic_vi": "Bắt Security EID 4698/4702 khi nội dung `TaskContent` (XML) chứa `<Command>` trỏ tới `powershell`, `cmd`, `wscript`, `mshta`, `rundll32`, hoặc đường dẫn `AppData`, `Temp`, `ProgramData`, `Users\\Public`.", "fp_vi": "Thấp: vài bộ cài hoặc script IT nội bộ tạo task bảo trì.", "tuning_vi": "Loại trừ theo tên `TaskName` cố định hoặc đường dẫn script đã ký số của IT."},
                {"name": "Tạo Scheduled Task từ xa bằng schtasks", "logic_vi": "Bắt `Image` là `schtasks.exe` có `CommandLine` chứa đồng thời `/create` và `/s `.", "fp_vi": "Rất thấp (hầu như chỉ Admin hoặc kẻ tấn công mới đẩy task từ xa qua CLI).", "tuning_vi": "Chỉ cho phép xuất phát từ máy chủ quản trị/Jump Host."}
            ]
        },
        "mitigation": {
            "items": [
                {"control": "Hạn chế quyền tạo Task & truy cập RPC từ xa", "mitre_id": "M1026", "config_vi": "Chặn Inbound RPC (`\\pipe\\atsvc`) giữa các máy trạm qua Host Firewall; hạn chế quyền Local Admin.", "applies_to": "Ngăn kẻ tấn công dùng Scheduled Task để di chuyển ngang sang máy khác", "side_effect_vi": "Không ảnh hưởng người dùng bình thường; các công cụ IT cần đi qua máy chủ quản trị tập trung."},
                {"control": "Bắt buộc bật Audit Other Object Access Events", "mitre_id": "M1047", "config_vi": "Triển khai GPO bật ghi EID 4698/4702 trên toàn bộ máy chủ và máy trạm trọng yếu.", "applies_to": "Xoá điểm mù khi kẻ tấn công tạo task qua WMI/COM thay vì gọi `schtasks.exe`", "side_effect_vi": "Khối lượng log tăng rất ít vì tạo mới tác vụ xảy ra thưa thớt."},
                {"control": "Kiểm soát thực thi ứng dụng (WDAC / AppLocker)", "mitre_id": "M1038", "config_vi": "Chặn thực thi script và tệp không ký số trong `%APPDATA%`/`%TEMP%`.", "applies_to": "Task có trỏ tới payload trong AppData cũng không thể chạy", "side_effect_vi": "Cần khai báo ngoại lệ cho phần mềm cập nhật user-mode hợp lệ."}
            ]
        }
    },
    {
        "attack_id": "T1550.002",
        "technique_name": "Pass the Hash",
        "summary_vi": "Kẻ tấn công dùng trực tiếp mã băm mật khẩu NTLM vừa trích xuất được (thay vì mật khẩu gốc) để xác thực ngang hàng qua NTLM sang các máy khác trong mạng.",
        "review_status": "draft",
        "behavior": {
            "variants": [
                {
                    "name": "Pass-the-Hash qua mạng (`LogonType 3` dùng NTLM)",
                    "how_vi": "Từ máy đã chiếm quyền, kẻ tấn công tiêm hash NTLM vào tiến trình hoặc dùng công cụ điều khiển (như Impacket/Mimikatz) để mở phiên SMB/WMI/WinRM tới máy khác.",
                    "prerequisites_vi": "Có NTLM hash của tài khoản sở hữu quyền trên máy đích; máy đích vẫn chấp nhận xác thực NTLM.",
                    "platforms": ["Windows"]
                },
                {
                    "name": "Overpass-the-Hash / Tạo phiên đăng nhập mới (`LogonType 9` NewCredentials)",
                    "how_vi": "Tạo tiến trình mới bằng `LogonType = 9` (như `runas /netonly` hoặc cơ chế `sekurlsa::pth`) để sử dụng mã băm NTLM/AES cho kết nối mạng tiếp theo.",
                    "prerequisites_vi": "Quyền Admin cục bộ trên máy nguồn.",
                    "platforms": ["Windows"]
                }
            ]
        },
        "artifacts": {
            "items": [
                {"variant": "Kết nối vào máy đích", "kind": "log", "detail_vi": "Trên máy đích, Security EID 4624 ghi nhận `LogonType = 3`, `AuthenticationPackageName = NTLM`, `LogonProcessName = NtLmSsp`, và `KeyLength = 0` khi tài khoản cục bộ hoặc Admin đăng nhập từ một máy trạm."},
                {"variant": "Thao tác trên máy nguồn", "kind": "log", "detail_vi": "Trên máy nguồn, Security EID 4624 có `LogonType = 9` (NewCredentials) với `LogonProcessName = seclogo` / `Advapi` từ một tiến trình bất thường."},
                {"variant": "Xác thực tại DC", "kind": "log", "detail_vi": "Security EID 4776 trên Domain Controller ghi nhận xác thực NTLM (`MICROSOFT_AUTHENTICATION_PACKAGE_V1_0`) từ máy trạm đích."}
            ],
            "baseline": [
                {"context_vi": "Xác thực NTLM vs Kerberos trong mạng Domain", "normal_vi": "Máy gia nhập Active Directory mặc định dùng **Kerberos** khi truy cập tên máy (`\\\\server01`); NTLM chỉ thỉnh thoảng xảy ra khi truy cập thẳng bằng địa chỉ IP hoặc app cũ.", "anomalous_vi": "Tài khoản quản trị đăng nhập vào máy chủ/máy trạm bằng **NTLM (`LogonType = 3`)** thay vì Kerberos, đặc biệt xuất phát từ một máy trạm người dùng."},
                {"context_vi": "Sự kiện `LogonType = 9` (NewCredentials)", "normal_vi": "Rất hiếm gặp; đôi khi thấy khi kỹ sư dùng `runas /netonly` để mở công cụ quản trị.", "anomalous_vi": "`LogonType = 9` phát sinh không có sự tham gia của quản trị viên hoặc đi kèm truy cập `lsass.exe` (Sysmon EID 10) ngay trước đó."}
            ]
        },
        "telemetry": {
            "collect": [
                {"source": "Windows Security", "event": "EID 4624 (Logon Success)", "fields": ["TargetUserName", "LogonType", "AuthenticationPackageName", "IpAddress", "WorkstationName"], "enable_vi": "Bật mặc định (Audit Logon)", "volume": "medium", "why_vi": "Phân biệt ngay giao thức NTLM (`LogonType 3`) với Kerberos, đồng thời phát hiện `LogonType 9` trên máy nguồn."},
                {"source": "Windows Security", "event": "EID 4648 (Explicit Credentials)", "fields": ["SubjectUserName", "TargetUserName", "TargetServerName", "ProcessName"], "enable_vi": "Bật mặc định (Audit Logon)", "volume": "low", "why_vi": "Ghi lại tiến trình nào vừa chuyển sang danh tính khác để kết nối ra ngoài."},
                {"source": "Microsoft-Windows-NTLM/Operational", "event": "EID 8001–8004 (NTLM Auditing)", "fields": ["TargetName", "CallingProcessName", "ClientUserName"], "enable_vi": "Bật GPO: Network security: Restrict NTLM: Audit Incoming/Outgoing NTLM traffic", "volume": "medium", "why_vi": "Giúp thống kê rõ ứng dụng nào còn dùng NTLM để chuẩn bị tiến tới chặn NTLM."}
            ],
            "skip": [
                {"source": "EID 4634 (Logoff) cho mọi phiên LogonType 3", "reason_vi": "Ít giá trị điều tra riêng lẻ so với 4624/4648/NTLM Operational; chỉ gây tốn dung lượng SIEM."}
            ]
        },
        "detection": {
            "logic": [
                {"name": "Đăng nhập NTLM LogonType 3 bằng tài khoản quản trị từ máy trạm", "logic_vi": "Cảnh báo EID 4624 khi `LogonType = 3`, `AuthenticationPackageName = NTLM`, `TargetUserName` thuộc nhóm Admin (hoặc tài khoản Local Admin RID 500), và `IpAddress` là máy trạm văn phòng.", "fp_vi": "Thấp–trung bình: một số phần mềm quản trị gõ thẳng địa chỉ IP thay vì hostname.", "tuning_vi": "Hướng dẫn IT dùng FQDN (Kerberos) và whitelist dải IP Jump Host hợp pháp."},
                {"name": "Phát hiện tạo phiên LogonType 9 bất thường", "logic_vi": "Tương quan EID 4624 `LogonType = 9` trên máy trạm không phải máy của IT admin, hoặc xảy ra trong vòng 5 phút sau khi có Sysmon EID 10 vào `lsass.exe`.", "fp_vi": "Cực thấp.", "tuning_vi": "Luôn điều tra ưu tiên cao khi thấy chuỗi EID 10 LSASS -> LogonType 9."}
            ]
        },
        "mitigation": {
            "items": [
                {"control": "Triển khai Windows LAPS & Phân tầng quản trị (Tiering)", "mitre_id": "M1026", "config_vi": "Dùng LAPS để mỗi máy có mật khẩu/hash Local Admin riêng; tuyệt đối không đăng nhập tài khoản Domain Admin lên máy trạm.", "applies_to": "Chặn hiệu ứng domino khi 1 máy bị lộ hash sẽ lan ra toàn công ty", "side_effect_vi": "Đội vận hành phải dùng tài khoản quản trị riêng theo từng tầng (Workstation Admin vs Server Admin vs Domain Admin)."},
                {"control": "Nhóm `Protected Users` trong Active Directory", "mitre_id": "M1025", "config_vi": "Đưa toàn bộ tài khoản quản trị cấp cao vào Security Group `Protected Users` trên AD.", "applies_to": "Vô hiệu hoá hoàn toàn NTLM, WDigest và Delegation cho các tài khoản nhạy cảm (bắt buộc dùng Kerberos có thời hạn ngắn)", "side_effect_vi": "Tài khoản trong nhóm này không thể đăng nhập qua NTLM hay khi mất kết nối tới Domain Controller; kiểm tra tương thích với VPN/app cũ trước."},
                {"control": "Hạn chế và tắt dần NTLM qua GPO", "mitre_id": "M1042", "config_vi": "Chạy audit NTLM trước 1 tháng (EID 8001–8004), sau đó chặn Incoming/Outgoing NTLM tới Domain Controller và Server nhạy cảm.", "applies_to": "Triệt tiêu gốc rễ kỹ thuật Pass-the-Hash", "side_effect_vi": "Các phần mềm cổ điển không hỗ trợ Kerberos hoặc truy cập thẳng bằng IP sẽ báo lỗi xác thực."}
            ]
        }
    },
    {
        "attack_id": "T1562.001",
        "technique_name": "Disable or Modify Tools",
        "summary_vi": "Kẻ tấn công tìm cách tắt Antivirus/EDR, gỡ agent phòng thủ, thêm thư mục loại trừ quét hoặc vô hiệu hoá tường lửa để thực thi payload tự do không bị chặn.",
        "review_status": "draft",
        "behavior": {
            "variants": [
                {
                    "name": "Tắt Microsoft Defender hoặc thêm Exclusion qua PowerShell/Registry",
                    "how_vi": "Chạy `Set-MpPreference -DisableRealtimeMonitoring $true` hoặc `-ExclusionPath C:\\`, hay sửa thẳng Registry dưới `HKLM\\SOFTWARE\\Policies\\Microsoft\\Windows Defender`.",
                    "prerequisites_vi": "Quyền Administrator cục bộ và Tamper Protection chưa được bật.",
                    "platforms": ["Windows"]
                },
                {
                    "name": "Dừng/xoá dịch vụ bảo mật hoặc kill tiến trình EDR (BYOVD)",
                    "how_vi": "Dùng `sc stop`, `net stop`, `taskkill` để tắt dịch vụ bảo vệ, hoặc nạp driver dễ bị tổn thương (BYOVD) để chấm dứt tiến trình EDR ở mức kernel.",
                    "prerequisites_vi": "Quyền Administrator / SYSTEM.",
                    "platforms": ["Windows", "Linux"]
                }
            ]
        },
        "artifacts": {
            "items": [
                {"variant": "Sửa cấu hình Defender", "kind": "log", "detail_vi": "Kênh `Microsoft-Windows-Windows Defender/Operational`: EID 5001 (Real-time protection disabled), EID 5007 (Configuration changed - ghi rõ đường dẫn Exclusion vừa thêm)."},
                {"variant": "Tắt bằng CLI", "kind": "process", "detail_vi": "CommandLine chứa `Set-MpPreference`, `-DisableRealtimeMonitoring`, `-ExclusionPath`, `sc stop`, `sc config ... start= disabled` nhắm vào tên dịch vụ AV/EDR."},
                {"variant": "Dừng dịch vụ", "kind": "log", "detail_vi": "Windows System EID 7036 (Service entered the stopped state) hoặc 7040 (Service start type changed) cho dịch vụ `WinDefend`, `Sense`, `CSFalconService`, `Sysmon64`."}
            ],
            "baseline": [
                {"context_vi": "Sự kiện Defender EID 5001 / 5007", "normal_vi": "Chỉ thay đổi khi bộ phận bảo mật đẩy chính sách chuẩn qua Intune/GPO (thực hiện bởi tiến trình quản trị hệ thống).", "anomalous_vi": "Thay đổi cấu hình hoặc thêm ngoại lệ `C:\\`, `Users`, `.exe` từ PowerShell, `reg.exe` hay người dùng cục bộ."},
                {"context_vi": "Dịch vụ EDR/Sysmon dừng đột ngột (EID 7036)", "normal_vi": "Chỉ dừng trong giây lát đúng thời điểm có lịch nâng cấp phiên bản EDR chính thức.", "anomalous_vi": "Dịch vụ bảo mật dừng ngoài khung giờ cập nhật hoặc theo sau bởi `sc.exe` / driver lạ."}
            ]
        },
        "telemetry": {
            "collect": [
                {"source": "Microsoft-Windows-Windows Defender/Operational", "event": "EID 5001, 5007, 5010, 5012", "fields": ["NewValue", "OldValue", "ProcessName"], "enable_vi": "Bật mặc định trên Windows", "volume": "low", "why_vi": "Phát hiện ngay mọi nỗ lực tắt quét thời gian thực hay thêm ngoại lệ `ExclusionPath`."},
                {"source": "Windows System", "event": "EID 7036 & 7040 (Service State/Type Change)", "fields": ["ServiceName", "State", "StartType"], "enable_vi": "Bật mặc định trên Windows", "volume": "medium", "why_vi": "Báo hiệu ngay khi dịch vụ EDR/AV/Sysmon bị ép dừng hoặc đổi sang `disabled`."},
                {"source": "Sysmon / WinSec", "event": "Sysmon EID 1 / Security 4688", "fields": ["Image", "CommandLine", "User"], "enable_vi": "Bật Process Creation + CommandLine", "volume": "medium", "why_vi": "Bắt lệnh `Set-MpPreference`, `sc stop`, `fltmc unload` (gỡ minifilter driver)."}
            ],
            "skip": [
                {"source": "Log cập nhật định kỳ virus definition hàng ngày của Defender (EID 2000/2002)", "reason_vi": "Chỉ là log vận hành thông thường của signature update, không cần cảnh báo trừ khi bị vô hiệu hoá lâu ngày."}
            ]
        },
        "detection": {
            "logic": [
                {"name": "Thêm ngoại lệ hoặc tắt Defender (EID 5001 / 5007)", "logic_vi": "Bắt EID 5001 hoặc EID 5007 có `NewValue` chứa `\\Exclusions\\Paths` trỏ tới thư mục rộng (`C:\\`, `\\Users\\`, `\\ProgramData\\`, `\\Temp\\`) hoặc `DisableRealtimeMonitoring = 1`.", "fp_vi": "Rất thấp.", "tuning_vi": "Xác minh qua GPO/Intune; nếu thay đổi không xuất phát từ chính sách tập trung thì xử lý mức Critical."},
                {"name": "Dịch vụ EDR/Sysmon bị dừng hoặc unload minifilter", "logic_vi": "Bắt CommandLine chứa `fltmc unload` (nhằm tách driver Sysmon/EDR) hoặc System EID 7036/7040 khi dịch vụ bảo mật chuyển sang `stopped`/`disabled`.", "fp_vi": "Cực thấp.", "tuning_vi": "Loại trừ thời điểm agent tự động cập nhật."}
            ]
        },
        "mitigation": {
            "items": [
                {"control": "Bật Tamper Protection & Mật khẩu gỡ cài đặt EDR", "mitre_id": "M1022", "config_vi": "Bật Tamper Protection trong Microsoft Defender/Intune và cài Uninstall Password cho agent EDR.", "applies_to": "Dù kẻ tấn công chiếm được quyền Local Admin vẫn không sửa Registry hay tắt dịch vụ bảo vệ được", "side_effect_vi": "Admin muốn gỡ hoặc bảo trì agent bắt buộc phải lấy token/mật khẩu từ console trung tâm."},
                {"control": "Microsoft Vulnerable Driver Blocklist", "mitre_id": "M1042", "config_vi": "Bật danh sách chặn driver dễ bị tổn thương (HVCI / Vulnerable Driver Blocklist) trong Windows Security.", "applies_to": "Chặn các cuộc tấn công BYOVD nạp driver ký số cũ để giết EDR", "side_effect_vi": "Một số phần mềm điều khiển phần cứng/RGB/ép xung rất cũ trên máy cá nhân có thể không chạy được."},
                {"control": "Cảnh báo mất kết nối cảm biến trên Console EDR", "mitre_id": "M1047", "config_vi": "Bật cảnh báo sensor health khi máy chủ/máy trạm bỗng nhiên chuyển trạng thái Inactive bất thường.", "applies_to": "Phát hiện trường hợp công cụ bị tắt im lặng", "side_effect_vi": "Cần phân biệt với nhân viên đi công tác tắt máy dài ngày."}
            ]
        }
    },
    {
        "attack_id": "T1036.005",
        "technique_name": "Match Legitimate Resource Name or Location",
        "summary_vi": "Kẻ tấn công đặt tên tệp hoặc dịch vụ độc hại trùng với tên thành phần quen thuộc của hệ điều hành (như `svchost.exe`, `csrss.exe`, `lsass.exe`) nhưng chạy từ sai thư mục hoặc sai tiến trình cha.",
        "review_status": "draft",
        "behavior": {
            "variants": [
                {
                    "name": "Chạy nhị phân giả danh tên tiến trình hệ thống ở sai đường dẫn",
                    "how_vi": "Đặt payload mang tên `svchost.exe` hoặc `RuntimeBroker.exe` vào `C:\\ProgramData`, `Temp`, hoặc `AppData` thay vì `C:\\Windows\\System32`.",
                    "prerequisites_vi": "Kẻ tấn công có thể ghi tệp nhị phân vào hệ thống.",
                    "platforms": ["Windows", "Linux", "macOS"]
                },
                {
                    "name": "Đặt nhị phân cùng tên ở System32 nhưng sai tiến trình cha hoặc không có chữ ký số",
                    "how_vi": "Lạm dụng quyền cao đặt tệp trùng tên hệ thống hoặc đổi tên công cụ (ví dụ đổi tên PowerShell/Cobalt Strike) thành tên tiến trình hợp lệ khiến người xem Task Manager lầm tưởng.",
                    "prerequisites_vi": "Quyền ghi vào vị trí thực thi.",
                    "platforms": ["Windows", "Linux", "macOS"]
                }
            ]
        },
        "artifacts": {
            "items": [
                {"variant": "Sai đường dẫn", "kind": "process", "detail_vi": "Sysmon EID 1 / 4688 ghi nhận `Image` mang tên `svchost.exe`, `lsass.exe`, `services.exe`, `csrss.exe` nhưng đường dẫn không phải `C:\\Windows\\System32\\`."},
                {"variant": "Sai tiến trình cha", "kind": "process", "detail_vi": "`svchost.exe` hợp lệ bắt buộc phải có `ParentImage` là `services.exe`; nếu cha là `explorer.exe`/`cmd.exe` thì gần như chắc chắn giả mạo."},
                {"variant": "Giả mạo tên file thực tế", "kind": "file", "detail_vi": "Trường `OriginalFileName` trong PE header (Sysmon EID 1) khác hoàn toàn với tên file trên đĩa (`Image`), ví dụ `OriginalFileName=powershell.exe` nhưng chạy dưới tên `update.exe`."}
            ],
            "baseline": [
                {"context_vi": "Vị trí & Cha của tiến trình cốt lõi Windows", "normal_vi": "`svchost.exe` chỉ chạy từ `System32`/`SysWOW64` và cha luôn là `services.exe`; `lsass.exe` chỉ chạy từ `System32` và cha là `wininit.exe`.", "anomalous_vi": "Bất kỳ ngoại lệ nào về đường dẫn hoặc tiến trình cha (như `svchost.exe` nằm ở `Users\\Public` hoặc có cha là `cmd.exe`)."},
                {"context_vi": "Tên gốc `OriginalFileName` vs tên file `Image`", "normal_vi": "Phần mềm chính chủ thường có `OriginalFileName` khớp với tên thực thi (trừ một số ít trình cài đặt tự giải nén).", "anomalous_vi": "`OriginalFileName` là `PowerShell.EXE`, `cmd.exe`, `rundll32.exe` nhưng tên file đang chạy lại bị đổi thành `google_update.exe` hoặc `helper.exe`."}
            ]
        },
        "telemetry": {
            "collect": [
                {"source": "Sysmon", "event": "EID 1 (Process Creation)", "fields": ["Image", "ParentImage", "OriginalFileName", "Hashes", "Company"], "enable_vi": "Bật mặc định trên Sysmon", "volume": "medium", "why_vi": "Vượt trội so với Security 4688 vì Sysmon tự trích xuất `OriginalFileName`, `Company` và `Hashes` từ file PE giúp bắt đổi tên file tức thì."},
                {"source": "Windows Security", "event": "EID 4688 (Process Creation)", "fields": ["NewProcessName", "ParentProcessName", "CommandLine"], "enable_vi": "Bật Audit Process Creation", "volume": "medium", "why_vi": "Dùng kiểm tra quy luật đường dẫn và tiến trình cha khi máy chưa cài Sysmon."},
                {"source": "Linux auditd / EDR", "event": "SYSCALL execve / process_exec", "fields": ["exe", "comm", "ppid"], "enable_vi": "Theo dõi đường dẫn thực thi từ `/tmp`, `/dev/shm`", "volume": "medium", "why_vi": "Phát hiện trên Linux các tiến trình đặt tên giả như `[kworker]` hoặc `sshd` nhưng đường dẫn `exe` nằm trong `/tmp`."}
            ],
            "skip": [
                {"source": "Log xác minh chữ ký cho mọi lần đọc file tĩnh", "reason_vi": "Tốn I/O đĩa; chỉ cần kiểm tra metadata chữ ký số và `OriginalFileName` tại thời điểm thực thi tiến trình."}
            ]
        },
        "detection": {
            "logic": [
                {"name": "Tiến trình hệ thống Windows chạy sai thư mục hoặc sai cha", "logic_vi": "Cảnh báo khi `Image` kết thúc bằng `\\svchost.exe`, `\\lsass.exe`, `\\csrss.exe`, `\\services.exe`, `\\smss.exe`, `\\winlogon.exe` nhưng không bắt đầu bằng `C:\\Windows\\System32\\` (hoặc `svchost.exe` có `ParentImage` không phải `services.exe`).", "fp_vi": "Gần như bằng 0.", "tuning_vi": "Ưu tiên mức High/Critical; đây là dấu hiệu kinh điển của mã độc và SolarWinds/APT."},
                {"name": "Đổi tên tiện ích Windows (`OriginalFileName` lệch `Image`)", "logic_vi": "Bắt khi `OriginalFileName` là `PowerShell.EXE`, `cmd.exe`, `rundll32.exe`, `mshta.exe`, `certutil.exe`, `psexec.exe` nhưng tên file trong `Image` không khớp.", "fp_vi": "Cực thấp.", "tuning_vi": "Luôn giữ bật vì kẻ tấn công hay copy đổi tên LOLBin để né luật dựa trên tên file."}
            ]
        },
        "mitigation": {
            "items": [
                {"control": "Viết luật phát hiện dựa trên `OriginalFileName` và Hành vi", "mitre_id": "M1047", "config_vi": "Rà soát các rule Sigma nội bộ để không chỉ lọc theo tên file (`Image|endswith`) mà bổ sung `OriginalFileName`.", "applies_to": "Đánh bại hoàn toàn mẹo đổi tên file để né cảnh báo", "side_effect_vi": "Đòi hỏi endpoint có Sysmon hoặc EDR cung cấp trường PE metadata."},
                {"control": "AppLocker / WDAC kiểm soát theo Publisher (Chữ ký số)", "mitre_id": "M1038", "config_vi": "Cho phép phần mềm chạy dựa trên chữ ký số Microsoft/Vendor tin cậy và đường dẫn hệ thống có ACL bảo vệ, không tin tưởng tên file.", "applies_to": "Tệp giả danh `svchost.exe` không có chữ ký Microsoft sẽ bị chặn ngay", "side_effect_vi": "Cần danh sách ngoại lệ cho công cụ nội bộ tự phát triển chưa ký số."},
                {"control": "Bảo vệ quyền ghi thư mục hệ thống", "mitre_id": "M1022", "config_vi": "Giữ nguyên ACL mặc định (`TrustedInstaller`) cho `C:\\Windows\\System32`, không cấp quyền Admin bừa bãi.", "applies_to": "Ngăn kẻ tấn công đặt tệp giả trực tiếp vào thư mục chuẩn", "side_effect_vi": "Không ảnh hưởng vận hành chuẩn."}
            ]
        }
    },
    {
        "attack_id": "T1021.001",
        "technique_name": "Remote Desktop Protocol",
        "summary_vi": "Kẻ tấn công dùng tài khoản hợp lệ hoặc mật khẩu lấy được kết nối từ xa qua giao thức RDP (cổng 3389) để thao tác đồ hoạ trực tiếp trên máy chủ/máy trạm đích.",
        "review_status": "draft",
        "behavior": {
            "variants": [
                {
                    "name": "Di chuyển ngang qua RDP nội bộ giữa các máy",
                    "how_vi": "Từ máy trạm bị xâm nhập, kẻ tấn công mở kết nối RDP tới máy chủ ứng dụng, File Server hoặc máy của người dùng khác để kiểm soát trực tiếp bằng giao diện đồ hoạ.",
                    "prerequisites_vi": "Dịch vụ RDP bật trên máy đích; tài khoản thuộc nhóm `Remote Desktop Users` hoặc `Administrators`.",
                    "platforms": ["Windows"]
                },
                {
                    "name": "RDP từ ngoài Internet hoặc qua đường hầm (Tunnel)",
                    "how_vi": "Kết nối trực tiếp vào cổng 3389 mở công khai ngoài Internet (brute-force/credential stuffing) hoặc chuyển tiếp cổng 3389 qua SSH/Chisel tunnel về `127.0.0.1`.",
                    "prerequisites_vi": "Cổng 3389 lộ ra ngoài hoặc có tunnel chuyển tiếp từ máy bên trong.",
                    "platforms": ["Windows"]
                }
            ]
        },
        "artifacts": {
            "items": [
                {"variant": "Đăng nhập RDP", "kind": "log", "detail_vi": "Windows Security EID 4624 với `LogonType = 10` (RemoteInteractive) ghi rõ `IpAddress` nguồn và `TargetUserName`."},
                {"variant": "Phiên RDP & Kết nối lại", "kind": "log", "detail_vi": "Kênh `TerminalServices-LocalSessionManager/Operational`: EID 21 (Session logon), EID 24 (Disconnected), EID 25 (Reconnection) kèm `Address` nguồn."},
                {"variant": "Gắn lại phiên", "kind": "log", "detail_vi": "Windows Security EID 4778 (Session reconnected) và EID 4779 (Session disconnected) — cực hữu ích vì `LogonType 10` không sinh lại nếu kẻ tấn công chỉ reconnect vào phiên sẵn có."},
                {"variant": "Tunnel RDP nội bộ", "kind": "log", "detail_vi": "EID 4624 `LogonType = 10` hoặc EID 21 nhưng `IpAddress` nguồn lại là `127.0.0.1` (dấu hiệu rõ nét của SSH/SOCKS/Chisel port forwarding)."}
            ],
            "baseline": [
                {"context_vi": "Nguồn kết nối RDP vào máy chủ", "normal_vi": "Chỉ xuất phát từ IP của Bastion / Jump Host / VPN Admin vào giờ làm việc (hoặc theo lịch bảo trì).", "anomalous_vi": "Kết nối `LogonType = 10` xuất phát từ IP công cộng lạ, từ máy trạm nhân viên bình thường, lúc 2–4h sáng, hoặc nguồn là `127.0.0.1`."},
                {"context_vi": "RDP giữa các máy trạm văn phòng", "normal_vi": "Nhân viên ít khi RDP chéo sang máy đồng nghiệp (chủ yếu dùng Teams/UltraViewer hoặc công cụ Helpdesk).", "anomalous_vi": "Một máy trạm mở kết nối TCP 3389 tới hàng loạt máy khác."}
            ]
        },
        "telemetry": {
            "collect": [
                {"source": "Windows Security", "event": "EID 4624 (LogonType 10) & 4778/4779", "fields": ["TargetUserName", "IpAddress", "LogonType", "WorkstationName"], "enable_vi": "Bật mặc định (Audit Logon + Other Logon/Logoff Events)", "volume": "low", "why_vi": "Kết hợp 4624 với 4778 đảm bảo không bỏ sót trường hợp chiếm quyền reconnect vào phiên RDP có sẵn."},
                {"source": "TerminalServices-LocalSessionManager/Operational", "event": "EID 21, 24, 25", "fields": ["User", "Address", "SessionID"], "enable_vi": "Bật mặc định trên Windows", "volume": "low", "why_vi": "Ghi lại chính xác địa chỉ IP nguồn ngay cả trong một số tình huống 4624 ghi là `-` hoặc rỗng."},
                {"source": "TerminalServices-RemoteConnectionManager/Operational", "event": "EID 1149 (User authentication succeeded)", "fields": ["Param1 (User)", "Param2 (Domain)", "Param3 (SourceIP)"], "enable_vi": "Bật mặc định trên Windows", "volume": "low", "why_vi": "Xác nhận kết nối RDP vượt qua bước Network Level Authentication."}
            ],
            "skip": [
                {"source": "Chi tiết chuyển động chuột/bàn phím trong phiên RDP", "reason_vi": "Không khả thi về lưu trữ và quyền riêng tư; log phiên đăng nhập kết hợp Process Creation (Sysmon 1) bên trong phiên là đủ."}
            ]
        },
        "detection": {
            "logic": [
                {"name": "Đăng nhập RDP từ localhost (`127.0.0.1`) — dấu hiệu Port Tunneling", "logic_vi": "Cảnh báo ngay khi EID 4624 (`LogonType = 10`) hoặc EID 21/1149 có `IpAddress`/`Address` là `127.0.0.1` hoặc `::1`.", "fp_vi": "Rất thấp (chỉ có một số ít phần mềm truy cập từ xa dùng tunnel hợp lệ).", "tuning_vi": "Kiểm tra ngay tiến trình đang lắng nghe/chuyển tiếp cổng trên máy đó."},
                {"name": "RDP tới máy chủ không đi qua Jump Host / ngoài giờ", "logic_vi": "Bắt EID 4624 (`LogonType = 10`) hoặc 4778 trên máy chủ quan trọng khi `IpAddress` nguồn không nằm trong danh sách Jump Host hoặc ngoài khung giờ quy định.", "fp_vi": "Thấp nếu tổ chức đã chuẩn hoá quy trình qua Bastion.", "tuning_vi": "Cập nhật danh sách IP Bastion/PAM khi mở rộng hạ tầng."}
            ]
        },
        "mitigation": {
            "items": [
                {"control": "Không mở RDP trực tiếp ra Internet & bắt buộc đi qua Jump Host + MFA", "mitre_id": "M1032", "config_vi": "Đóng hoàn toàn cổng 3389 trên Firewall biên; yêu cầu xác thực đa yếu tố (MFA) qua VPN/Bastion trước khi mở RDP vào mạng quản trị.", "applies_to": "Ngăn tấn công brute-force và lạm dụng mật khẩu bị lộ từ bên ngoài", "side_effect_vi": "Quản trị viên mất thêm 1 bước xác thực MFA khi đăng nhập xử lý sự cố."},
                {"control": "Bật Network Level Authentication (NLA)", "mitre_id": "M1042", "config_vi": "Ép bật NLA (`UserAuthentication = 1`) qua GPO cho tất cả máy cho phép RDP.", "applies_to": "Buộc xác thực trước khi cấp phiên giao diện, ngăn khai thác lỗ hổng màn hình đăng nhập RDP (như BlueKeep)", "side_effect_vi": "Client RDP rất cũ không hỗ trợ CredSSP sẽ không kết nối được."},
                {"control": "Hạn chế nhóm `Remote Desktop Users` & tắt RDP trên máy trạm không cần thiết", "mitre_id": "M1026", "config_vi": "Tắt RDP (`fDenyTSConnections = 1`) trên máy trạm văn phòng thông thường; kiểm soát chặt thành viên nhóm Remote Desktop Users.", "applies_to": "Thu hẹp bề mặt di chuyển ngang giữa máy nhân viên", "side_effect_vi": "Hỗ trợ kỹ thuật sử dụng công cụ Remote Assistance/Quick Assist riêng thay cho RDP trực tiếp."}
            ]
        }
    },
    {
        "attack_id": "T1059.004",
        "technique_name": "Unix Shell",
        "summary_vi": "Kẻ tấn công dùng `bash`, `sh`, `zsh` hoặc `dash` trên máy chủ Linux/macOS để tải payload trực tiếp vào pipeline (`curl | sh`), mở reverse shell hoặc chạy lệnh leo thang đặc quyền.",
        "review_status": "draft",
        "behavior": {
            "variants": [
                {
                    "name": "Tải và chạy thẳng qua pipe (`curl` / `wget` pipe vào `sh`/`bash`)",
                    "how_vi": "Gọi `curl` hoặc `wget` tải script từ máy chủ bên ngoài rồi đẩy thẳng sang `sh` hoặc `bash` qua pipe mà không cần lưu tệp xuống ổ đĩa.",
                    "prerequisites_vi": "Máy chủ Linux có quyền gọi lệnh shell và kết nối ra Internet.",
                    "platforms": ["Linux", "macOS"]
                },
                {
                    "name": "Reverse Shell tương tác qua `/dev/tcp`, `nc` hoặc Python",
                    "how_vi": "Khởi tạo phiên shell tương tác (`bash -i`) chuyển hướng stdin/stdout về IP điều khiển của kẻ tấn công thông qua socket TCP.",
                    "prerequisites_vi": "Tường lửa chiều ra (egress) chưa chặn cổng lạ.",
                    "platforms": ["Linux", "macOS"]
                }
            ]
        },
        "artifacts": {
            "items": [
                {"variant": "Webshell / RCE", "kind": "process", "detail_vi": "Tiến trình dịch vụ web (`nginx`, `apache2`, `www-data`, `java`, `node`, `php-fpm`) sinh ra tiến trình con `/bin/sh` hoặc `/bin/bash`."},
                {"variant": "Pipe thực thi", "kind": "process", "detail_vi": "CommandLine trong `auditd` (`EXECVE`) chứa `curl` / `wget` kèm `| sh` hoặc `| bash`, hoặc chuỗi `base64 -d | bash`."},
                {"variant": "Reverse Shell", "kind": "network", "detail_vi": "Tiến trình `bash`, `sh`, `nc`, `python3` mở kết nối TCP chiều ra tới IP công cộng không thuộc danh sách cập nhật gói hệ thống."},
                {"variant": "Lưu lịch sử", "kind": "file", "detail_vi": "Thao tác xoá hoặc vô hiệu hoá `~/.bash_history` (`unset HISTFILE`, `ln -sf /dev/null ~/.bash_history`)."}
            ],
            "baseline": [
                {"context_vi": "Tiến trình cha sinh ra `/bin/sh` hoặc `/bin/bash`", "normal_vi": "`sshd` (admin đăng nhập SSH), `cron` (tác vụ định kỳ đã khai báo), hoặc `systemd` khi khởi chạy dịch vụ.", "anomalous_vi": "`nginx`, `apache2`, `tomcat`, `java`, `postgres`, `redis-server` đột ngột sinh shell tương tác hoặc chạy `curl`/`wget`/`whoami`/`id`."},
                {"context_vi": "Đường dẫn thực thi nhị phân trên Linux", "normal_vi": "Chạy từ `/usr/bin`, `/bin`, `/usr/sbin` hoặc thư mục ứng dụng đã triển khai cố định.", "anomalous_vi": "Tải file vào `/tmp`, `/dev/shm`, `/var/tmp`, cấp `chmod +x` rồi thực thi trực tiếp."}
            ]
        },
        "telemetry": {
            "collect": [
                {"source": "Linux auditd", "event": "SYSCALL execve + PROCTITLE", "fields": ["exe", "comm", "ppid", "uid", "auid", "proctitle"], "enable_vi": "Thêm rule `-a always,exit -F arch=b64 -S execve -k exec_log` trong `/etc/audit/rules.d/`", "volume": "medium", "why_vi": "Ghi lại toàn bộ lệnh thực thi và quan hệ cha–con trên Linux kể cả khi không lưu `.bash_history`."},
                {"source": "eBPF (Tetragon / Tracee / Falco)", "event": "process_exec & process_connect", "fields": ["process.binary", "process.arguments", "parent.binary", "k8s.pod_name"], "enable_vi": "Triển khai TracingPolicy cho Container/Linux Server", "volume": "low", "why_vi": "Gắn thẳng ngữ cảnh Container/Pod và bắt chính xác kết nối mạng chiều ra từ shell với chi phí CPU thấp."},
                {"source": "Linux Auth Log", "event": "/var/log/auth.log (sshd / sudo)", "fields": ["user", "src_ip", "command"], "enable_vi": "Bật mặc định qua rsyslog/journald và đẩy về SIEM", "volume": "low", "why_vi": "Xác định phiên shell bắt nguồn từ đăng nhập SSH hợp lệ hay từ lỗ hổng ứng dụng."}
            ],
            "skip": [
                {"source": "Thu thập tệp `.bash_history` định kỳ làm nguồn chính", "reason_vi": "Kẻ tấn công dễ dàng xoá, đặt `HISTSIZE=0` hoặc không chạy bash tương tác; phải dựa vào `auditd execve` hoặc eBPF cấp nhân."}
            ]
        },
        "detection": {
            "logic": [
                {"name": "Dịch vụ Web/Database sinh Unix Shell", "logic_vi": "Cảnh báo khi `parent.binary` là `nginx`, `httpd`, `apache2`, `php-fpm`, `java`, `node`, `mysqld`, `postgres` sinh tiến trình con `sh`, `bash`, `dash`, `zsh`.", "fp_vi": "Thấp: vài script healthcheck hoặc plugin cũ của ứng dụng gọi shell.", "tuning_vi": "Loại trừ chính xác chuỗi lệnh healthcheck cố định thay vì loại trừ cả tiến trình cha."},
                {"name": "Tải payload và chạy qua pipe hoặc Reverse Shell", "logic_vi": "Bắt `proctitle` chứa `/dev/tcp/`, `bash -i`, `base64 -d`, hoặc chuỗi `curl`/`wget` thực thi từ `/tmp`, `/dev/shm`.", "fp_vi": "Thấp (trừ một số script cài đặt công cụ CI/CD).", "tuning_vi": "Tách riêng rule nghiêm ngặt hơn cho máy chủ Production không được phép tải script từ Internet."}
            ]
        },
        "mitigation": {
            "items": [
                {"control": "Mount `/tmp` và `/dev/shm` với cờ `noexec,nosuid,nodev`", "mitre_id": "M1038", "config_vi": "Cấu hình trong `/etc/fstab` gắn cờ `noexec,nosuid,nodev` cho `/tmp`, `/var/tmp`, `/dev/shm`.", "applies_to": "Ngăn trực tiếp việc thả binary vào thư mục tạm rồi chạy", "side_effect_vi": "Một số trình cài đặt phần mềm tạm giải nén file thực thi vào `/tmp` sẽ cần chỉ định `TMPDIR` riêng lúc nâng cấp."},
                {"control": "Chặn kết nối chiều ra (Egress Firewall) trên máy chủ Production", "mitre_id": "M1030", "config_vi": "Chỉ cho phép máy chủ ứng dụng kết nối ra ngoài tới repository gói tin nội bộ/Proxy duyệt sẵn; chặn mọi TCP ra Internet trực tiếp.", "applies_to": "Vô hiệu hoá cả `curl | sh` lẫn Reverse Shell", "side_effect_vi": "Cần khai báo rõ các API đối tác/webhook hợp lệ vào danh sách cho phép."},
                {"control": "Container tối giản (Distroless / Read-only RootFS)", "mitre_id": "M1042", "config_vi": "Dùng image không cài sẵn `/bin/sh`, `curl`, `wget` và bật `readOnlyRootFilesystem: true` trên Kubernetes.", "applies_to": "Dù ứng dụng có lỗ hổng RCE, kẻ tấn công cũng không có shell để thao tác", "side_effect_vi": "Đội vận hành không thể `kubectl exec` vào container debug trực tiếp (phải dùng ephemeral debug container)."}
            ]
        }
    },
    {
        "attack_id": "T1055",
        "technique_name": "Process Injection",
        "summary_vi": "Tiêm mã độc hoặc DLL vào không gian bộ nhớ của một tiến trình hợp pháp đang chạy (như `explorer.exe`, `svchost.exe`) để ẩn mình và mượn quyền/kết nối mạng của tiến trình đó.",
        "review_status": "draft",
        "behavior": {
            "variants": [
                {
                    "name": "Tạo luồng từ xa (`CreateRemoteThread`) / Tiêm DLL cổ điển",
                    "how_vi": "Mở handle tiến trình đích (`OpenProcess`), cấp phát bộ nhớ (`VirtualAllocEx`), ghi payload (`WriteProcessMemory`) và kích hoạt thực thi bằng `CreateRemoteThread`.",
                    "prerequisites_vi": "Quyền truy cập vào tiến trình đích (cùng mức Integrity Level hoặc quyền Admin).",
                    "platforms": ["Windows", "Linux"]
                },
                {
                    "name": "Process Hollowing / Early Bird APC Injection",
                    "how_vi": "Khởi chạy một tiến trình hợp pháp ở trạng thái tạm dừng (`CREATE_SUSPENDED`), thay thế mã trong bộ nhớ bằng payload rồi đánh thức tiến trình chạy tiếp.",
                    "prerequisites_vi": "Quyền tạo tiến trình người dùng.",
                    "platforms": ["Windows"]
                }
            ]
        },
        "artifacts": {
            "items": [
                {"variant": "CreateRemoteThread", "kind": "process", "detail_vi": "Sysmon EID 8 (`CreateRemoteThread`) ghi nhận một tiến trình lạ (`SourceImage`) tạo luồng thực thi bên trong `explorer.exe`, `svchost.exe`, `notepad.exe` hoặc trình duyệt."},
                {"variant": "Mở handle ghi bộ nhớ", "kind": "process", "detail_vi": "Sysmon EID 10 (`ProcessAccess`) với `GrantedAccess` có quyền `PROCESS_VM_WRITE` / `PROCESS_CREATE_THREAD` (`0x1F0FFF`, `0x1FFFFF`)."},
                {"variant": "Process Hollowing", "kind": "memory", "detail_vi": "Vùng nhớ mang quyền thực thi (`RWX` / `RX`) nhưng không ánh xạ tới tệp tin nào trên đĩa (unbacked memory) trong tiến trình hợp lệ."},
                {"variant": "Hệ quả sau tiêm mã", "kind": "network", "detail_vi": "Tiến trình không bao giờ dùng mạng như `notepad.exe`, `calc.exe`, `werfault.exe` bỗng nhiên mở kết nối HTTP/HTTPS ra ngoài."}
            ],
            "baseline": [
                {"context_vi": "Sự kiện Sysmon EID 8 (CreateRemoteThread)", "normal_vi": "`csrss.exe` tạo thread hệ thống, trình gỡ lỗi (Visual Studio/WinDbg), hoặc một số tác nhân EDR/AV đã ký số.", "anomalous_vi": "Tiến trình từ `AppData`/`Temp`/PowerShell tạo remote thread vào `explorer.exe`, `svchost.exe`, `lsass.exe`, `notepad.exe`."},
                {"context_vi": "Hành vi mạng của tiến trình hợp lệ", "normal_vi": "`notepad.exe`, `mspaint.exe`, `dllhost.exe` không tự mở phiên C2 ra Internet.", "anomalous_vi": "Các tiến trình hệ thống/văn phòng đơn giản tạo kết nối mạng định kỳ (beaconing)."}
            ]
        },
        "telemetry": {
            "collect": [
                {"source": "Sysmon", "event": "EID 8 (CreateRemoteThread)", "fields": ["SourceImage", "TargetImage", "StartModule", "StartFunction"], "enable_vi": "Bật mặc định trong cấu hình Sysmon chuẩn (loại trừ `csrss.exe`)", "volume": "low", "why_vi": "Tỷ lệ tín hiệu trên nhiễu cực cao; `StartModule` rỗng là dấu hiệu cực mạnh của shellcode tiêm trực tiếp."},
                {"source": "Sysmon", "event": "EID 3 (Network Connection)", "fields": ["Image", "DestinationIp", "DestinationPort"], "enable_vi": "Bật lọc theo tiến trình bất thường hoặc toàn bộ outbound trên máy chủ", "volume": "medium", "why_vi": "Bắt hậu quả của Process Hollowing khi tiến trình mồi (`notepad.exe`, `svchost.exe`) bắt đầu gọi ra C2."},
                {"source": "Windows ETW / EDR", "event": "Microsoft-Windows-Threat-Intelligence (ETW-TI)", "fields": ["CallingProcess", "TargetProcess", "AllocationProtect"], "enable_vi": "Tích hợp sẵn trên các EDR hiện đại (Defender for Endpoint, CrowdStrike, SentinelOne)", "volume": "low", "why_vi": "Bắt được cả các kỹ thuật tiêm không dùng `CreateRemoteThread` như APC Injection hay Thread Hijacking."}
            ],
            "skip": [
                {"source": "Dump toàn bộ RAM định kỳ trên mọi máy trạm", "reason_vi": "Bất khả thi về hiệu năng và dung lượng; hãy kích hoạt quét bộ nhớ (như Pe-sieve/EDR memory scan) có mục tiêu khi có tín hiệu EID 8 hoặc mạng bất thường."}
            ]
        },
        "detection": {
            "logic": [
                {"name": "CreateRemoteThread với `StartModule` rỗng hoặc từ tiến trình lạ", "logic_vi": "Bắt Sysmon EID 8 khi `StartModule` rỗng (chạy shellcode không gắn DLL) hoặc `SourceImage` nằm trong `Users`/`Temp`/`ProgramData` nhắm vào tiến trình hệ thống.", "fp_vi": "Thấp (chủ yếu từ một vài công cụ quay màn hình/overlay game/debugger).", "tuning_vi": "Loại trừ các phần mềm dev/overlay đã ký số chuẩn."},
                {"name": "Tiến trình hệ thống không có chức năng mạng mở kết nối ra ngoài", "logic_vi": "Bắt Sysmon EID 3 từ `notepad.exe`, `calc.exe`, `mspaint.exe`, `regsvr32.exe`, `rundll32.exe` tới IP công cộng.", "fp_vi": "Cực thấp.", "tuning_vi": "Cảnh báo mức High vì đây là dấu hiệu kinh điển của mã độc tiêm vào tiến trình vỏ."}
            ]
        },
        "mitigation": {
            "items": [
                {"control": "Bật Exploit Protection (ACG / CIG) & ASR", "mitre_id": "M1040", "config_vi": "Bật Arbitrary Code Guard / Code Integrity Guard cho trình duyệt và ứng dụng nhạy cảm; bật ASR chặn tiêm mã từ Office.", "applies_to": "Ngăn cấp phát vùng nhớ thực thi mới hoặc nạp DLL không ký số vào tiến trình bảo vệ", "side_effect_vi": "Một số plugin/add-in cũ không ký số sẽ không nạp được vào tiến trình đích."},
                {"control": "Chạy tiến trình trọng yếu ở chế độ Protected Process (PPL)", "mitre_id": "M1025", "config_vi": "Bật `RunAsPPL` cho LSASS và Tamper Protection cho tiến trình EDR.", "applies_to": "Ngăn tiến trình khác mở handle ghi bộ nhớ vào dịch vụ bảo vệ", "side_effect_vi": "Kiểm tra tương thích với các plugin xác thực bên thứ ba."},
                {"control": "Giảm quyền Local Admin & WDAC", "mitre_id": "M1026", "config_vi": "Chặn thực thi binary không ký số từ vùng người dùng và không cấp quyền `SeDebugPrivilege` cho tài khoản thường.", "applies_to": "Thu hẹp khả năng tiến trình nguồn được phép chạy và tiêm vào tiến trình cấp cao hơn", "side_effect_vi": "Cần quy trình phê duyệt ứng dụng cài đặt."}
            ]
        }
    },
    {
        "attack_id": "T1078",
        "technique_name": "Valid Accounts",
        "summary_vi": "Kẻ tấn công dùng chính tài khoản hợp lệ đã đánh cắp, mua từ chợ đen hoặc tài khoản mặc định để đăng nhập vào VPN, Cloud, Active Directory mà không cần khai thác lỗ hổng.",
        "review_status": "draft",
        "behavior": {
            "variants": [
                {
                    "name": "Đăng nhập VPN / Cloud (M365, AWS, Azure) bằng mật khẩu rò rỉ",
                    "how_vi": "Dùng danh sách mật khẩu thu thập từ phishing/infostealer để đăng nhập vào cổng VPN hoặc tài khoản đám mây chưa bật MFA.",
                    "prerequisites_vi": "Tài khoản chưa bật MFA chống phishing hoặc dùng lại mật khẩu.",
                    "platforms": ["Windows", "Linux", "SaaS", "IaaS"]
                },
                {
                    "name": "Lạm dụng tài khoản dịch vụ (Service Account) hoặc tài khoản cũ chưa thu hồi",
                    "how_vi": "Dùng tài khoản nhân viên đã nghỉ việc hoặc tài khoản dịch vụ có mật khẩu yếu/không đổi để đăng nhập tương tác vào máy chủ nội bộ.",
                    "prerequisites_vi": "Tài khoản chưa bị vô hiệu hoá hoặc chưa giới hạn máy được phép đăng nhập.",
                    "platforms": ["Windows", "Linux"]
                }
            ]
        },
        "artifacts": {
            "items": [
                {"variant": "Đăng nhập Cloud/VPN", "kind": "log", "detail_vi": "Nhật ký Entra ID / Okta / VPN ghi nhận đăng nhập thành công từ quốc gia lạ, ASN hosting/VPS (DigitalOcean, Vultr, Tor), hoặc di chuyển địa lý bất khả thi (Impossible Travel)."},
                {"variant": "Đăng nhập nội bộ", "kind": "log", "detail_vi": "Security EID 4624 (`LogonType = 2, 10, 3`) của tài khoản dịch vụ trên máy trạm người dùng hoặc ngoài khung giờ hoạt động."},
                {"variant": "Tài khoản mặc định/cũ", "kind": "log", "detail_vi": "Tài khoản không hoạt động > 60 ngày bỗng nhiên phát sinh phiên đăng nhập thành công."}
            ],
            "baseline": [
                {"context_vi": "Vị trí & Thiết bị đăng nhập Cloud/VPN", "normal_vi": "Đăng nhập từ IP văn phòng hoặc nhà mạng ISP dân dụng quen thuộc của nhân viên trên thiết bị đã quản lý (Intune/MDM).", "anomalous_vi": "Đăng nhập từ IP máy chủ VPS/VPN công cộng, trình duyệt/OS hoàn toàn mới, hoặc cách vị trí cũ hàng nghìn km chỉ sau 10 phút."},
                {"context_vi": "Hành vi của Service Account", "normal_vi": "Chỉ đăng nhập dạng `LogonType = 5` (Service) hoặc `3` (Network) giữa các máy chủ ứng dụng cố định.", "anomalous_vi": "Service Account đăng nhập tương tác qua RDP (`LogonType = 10`) hoặc truy cập vào nhiều máy trạm khác nhau."}
            ]
        },
        "telemetry": {
            "collect": [
                {"source": "Identity Provider (Entra ID / Okta) & VPN", "event": "Sign-in Logs / VPN Auth", "fields": ["UserPrincipalName", "IPAddress", "Location", "DeviceDetail", "UserAgent", "MFAStatus"], "enable_vi": "Đẩy Sign-in & Audit Logs về SIEM theo thời gian thực", "volume": "medium", "why_vi": "Nguồn sống còn để phát hiện tài khoản bị chiếm quyền trước khi kẻ tấn công kịp vào sâu mạng nội bộ."},
                {"source": "Windows Security (Domain Controller)", "event": "EID 4624, 4625, 4768, 4769", "fields": ["TargetUserName", "LogonType", "IpAddress", "Status"], "enable_vi": "Bật mặc định trên Domain Controller", "volume": "high", "why_vi": "Theo dõi tập trung toàn bộ yêu cầu cấp vé Kerberos và đăng nhập bất thường trong miền AD."},
                {"source": "Linux / Cloud", "event": "sshd auth.log / AWS CloudTrail ConsoleLogin", "fields": ["user", "sourceIPAddress", "userAgent"], "enable_vi": "Bật CloudTrail đa vùng & chuyển tiếp auth.log", "volume": "low", "why_vi": "Bắt đăng nhập trái phép vào console đám mây và máy chủ Linux."}
            ],
            "skip": [
                {"source": "Cảnh báo từng lần gõ sai mật khẩu đơn lẻ (4625) không gom nhóm", "reason_vi": "Người dùng gõ nhầm mật khẩu hàng ngày; cần gom theo ngưỡng thất bại đột biến (password spray) kết hợp đăng nhập thành công ngay sau đó."}
            ]
        },
        "detection": {
            "logic": [
                {"name": "Đăng nhập thành công sau chuỗi Password Spray hoặc từ IP Hosting/VPS", "logic_vi": "Cảnh báo khi có đăng nhập thành công từ IP thuộc dải datacenter/VPN ẩn danh, hoặc từ tài khoản vừa có nhiều lần thất bại trước đó.", "fp_vi": "Thấp–trung bình: nhân viên dùng VPN cá nhân khi đi công tác.", "tuning_vi": "Kết hợp kiểm tra trạng thái thiết bị (Managed/Compliant Device) và gửi xác nhận nhanh cho người dùng."},
                {"name": "Tài khoản dịch vụ (Service Account) đăng nhập tương tác RDP/Console", "logic_vi": "Bắt EID 4624 `LogonType = 2` hoặc `10` với `TargetUserName` thuộc danh sách Service Account (`svc_*`).", "fp_vi": "Cực thấp.", "tuning_vi": "Duy trì danh sách chuẩn hóa đặt tên `svc_` hoặc nhóm AD riêng cho Service Account."}
            ]
        },
        "mitigation": {
            "items": [
                {"control": "Bắt buộc MFA chống Phishing (FIDO2 / Passkey / Conditional Access)", "mitre_id": "M1032", "config_vi": "Áp dụng MFA cho 100% tài khoản VPN, Email, Cloud và chỉ cho phép đăng nhập tài nguyên nhạy cảm từ thiết bị được quản lý.", "applies_to": "Vô hiệu hoá mật khẩu bị lộ từ các vụ rò rỉ dữ liệu", "side_effect_vi": "Cần cấp khoá cứng/ứng dụng xác thực cho nhân viên và quy trình hỗ trợ khi mất điện thoại."},
                {"control": "Giới hạn `Deny logon locally / through RDP` cho Service Account", "mitre_id": "M1026", "config_vi": "Dùng GPO chặn đăng nhập tương tác cho nhóm Service Account và chuyển sang gMSA (Group Managed Service Accounts).", "applies_to": "Ngăn lạm dụng tài khoản dịch vụ để điều khiển trực tiếp máy chủ", "side_effect_vi": "Admin không thể dùng tài khoản dịch vụ để RDP vào test tay mà phải dùng tài khoản quản trị riêng."},
                {"control": "Tự động vô hiệu hoá tài khoản không hoạt động & khi nghỉ việc", "mitre_id": "M1018", "config_vi": "Liên kết quy trình HR tự động khoá tài khoản ngay ngày nghỉ việc; cảnh báo và vô hiệu hoá tài khoản không đăng nhập quá 45–60 ngày.", "applies_to": "Xoá bỏ các tài khoản 'ma' kẻ tấn công hay tận dụng", "side_effect_vi": "Tài khoản nhân viên nghỉ thai sản/nghỉ dài ngày cần được gắn ngoại lệ tạm thời."}
            ]
        }
    },
    {
        "attack_id": "T1105",
        "technique_name": "Ingress Tool Transfer",
        "summary_vi": "Kẻ tấn công tải thêm công cụ tấn công, mã độc giai đoạn 2 hoặc tiện ích dò quét từ máy chủ bên ngoài (hoặc từ máy đã chiếm sang máy khác) bằng `certutil`, `bitsadmin`, `curl`, `wget`, PowerShell hoặc SMB.",
        "review_status": "draft",
        "behavior": {
            "variants": [
                {
                    "name": "Dùng tiện ích có sẵn của OS (LOLBins) để tải tệp từ URL",
                    "how_vi": "Dùng `certutil.exe -urlcache -f`, `bitsadmin /transfer`, `curl.exe -o`, `wget`, hoặc PowerShell `Invoke-WebRequest` tải payload về `Temp`, `Users\\Public`, `/tmp`.",
                    "prerequisites_vi": "Máy có kết nối HTTP/HTTPS ra máy chủ lưu công cụ.",
                    "platforms": ["Windows", "Linux", "macOS"]
                },
                {
                    "name": "Chuyển công cụ ngang hàng trong mạng nội bộ",
                    "how_vi": "Chép tệp qua SMB (`ADMIN$`/`C$`), `scp`, hoặc dựng máy chủ HTTP tạm bằng Python trên một máy đã kiểm soát để các máy khác trong mạng tải về.",
                    "prerequisites_vi": "Có ít nhất 1 máy trong mạng làm bàn đạp.",
                    "platforms": ["Windows", "Linux", "macOS"]
                }
            ]
        },
        "artifacts": {
            "items": [
                {"variant": "LOLBin Download", "kind": "process", "detail_vi": "CommandLine của `certutil.exe` chứa `-urlcache`/`-split`, `bitsadmin` chứa `/transfer`, hoặc `curl.exe` tải file trực tiếp vào `C:\\Users\\Public\\`, `%TEMP%`, `/tmp`."},
                {"variant": "Ghi file tải về", "kind": "file", "detail_vi": "Tệp `.exe`, `.dll`, `.ps1`, `.zip`, `.elf` mới được tạo bởi tiến trình dòng lệnh (`certutil`, `curl`, `powershell`) kèm `Zone.Identifier`."},
                {"variant": "Mạng tải về", "kind": "network", "detail_vi": "Web Proxy / Zeek HTTP log ghi nhận User-Agent `CertUtil URL Agent`, `Microsoft BITS`, `curl/`, `PowerShell/` tải tệp nhị phân (header `MZ` hoặc `ELF`) từ IP trần hoặc domain mới."}
            ],
            "baseline": [
                {"context_vi": "Tiến trình tải tệp thực thi từ Internet", "normal_vi": "Trình duyệt (Chrome/Edge) hoặc công cụ cập nhật chuẩn tải bộ cài có chữ ký số từ domain chính thức.", "anomalous_vi": "`certutil.exe`, `bitsadmin.exe`, `powershell.exe`, `curl.exe` tải tệp từ địa chỉ IP trần (`http://1.2.3.4/...`) hoặc GitHub raw/Pastebin về thư mục `Public`/`Temp`."},
                {"context_vi": "Dùng `certutil.exe`", "normal_vi": "Quản trị PKI kiểm tra chứng chỉ số nội bộ.", "anomalous_vi": "`certutil.exe` chạy với cờ `-urlcache` hoặc `-decode` (hầu như chỉ dùng bởi kẻ tấn công)."}
            ]
        },
        "telemetry": {
            "collect": [
                {"source": "Sysmon / WinSec", "event": "Sysmon EID 1 / Security 4688", "fields": ["Image", "CommandLine", "ParentImage", "User"], "enable_vi": "Bật Process Creation + CommandLine", "volume": "medium", "why_vi": "Bắt trực tiếp lệnh tải bằng `certutil`, `bitsadmin`, `curl`, `Invoke-WebRequest`."},
                {"source": "Web Proxy / Zeek NSM", "event": "HTTP / SSL Proxy Logs", "fields": ["src_ip", "dest_host", "uri", "user_agent", "mime_type", "bytes_in"], "enable_vi": "Đẩy log Proxy/Zeek về SIEM", "volume": "high", "why_vi": "Phát hiện tải tệp nhị phân (`application/x-dosexec`) từ IP trần hoặc User-Agent bất thường ngay cả khi endpoint không cài Sysmon."},
                {"source": "Sysmon", "event": "EID 11 (FileCreate)", "fields": ["Image", "TargetFilename"], "enable_vi": "Giám sát tạo `.exe`/`.dll`/`.ps1` trong `Users\\Public` và `ProgramData`", "volume": "low", "why_vi": "Bắt thời điểm công cụ vừa đáp xuống ổ đĩa."}
            ],
            "skip": [
                {"source": "Lưu toàn bộ gói tin PCAP cho mọi lưu lượng HTTPS tải về", "reason_vi": "Cực kỳ tốn lưu trữ; metadata HTTP/TLS từ Proxy/Zeek kết hợp Process Creation trên endpoint đủ chính xác và nhẹ hơn nhiều."}
            ]
        },
        "detection": {
            "logic": [
                {"name": "Lạm dụng Certutil / Bitsadmin tải tệp từ mạng", "logic_vi": "Bắt `CommandLine` chứa `certutil` + (`-urlcache` / `urlcache` / `-verifyctl`) kèm `http`, hoặc `bitsadmin` + `/transfer` + `http`.", "fp_vi": "Gần như bằng 0.", "tuning_vi": "Cảnh báo mức High ngay lập tức."},
                {"name": "Tải tệp thực thi qua dòng lệnh từ IP trần hoặc lưu vào Users\\Public", "logic_vi": "Bắt `curl`, `wget`, `Invoke-WebRequest`, `DownloadFile` có URL là địa chỉ IP trực tiếp hoặc đầu ra ghi vào `C:\\Users\\Public`, `\\Temp\\`, `/tmp/`.", "fp_vi": "Thấp (trừ một số máy chủ Dev/CI chạy script tự động).", "tuning_vi": "Loại trừ máy chủ Build/CI theo hostname hoặc tài khoản runner."}
            ]
        },
        "mitigation": {
            "items": [
                {"control": "Chặn tải tệp thực thi từ IP trần & danh mục rủi ro ở Web Proxy", "mitre_id": "M1021", "config_vi": "Chặn truy cập HTTP/HTTPS tới IP không có tên miền, tên miền mới tạo (< 30 ngày) và chặn tải `.exe`/`.dll`/`.ps1` từ các trang lưu trữ tạm (Pastebin, transfer.sh).", "applies_to": "Cắt đứt phần lớn đường tải công cụ giai đoạn 2", "side_effect_vi": "Nhóm Dev/IT cần tải công cụ hợp lệ phải đi qua kho nội bộ hoặc yêu cầu mở ngoại lệ theo domain."},
                {"control": "Chặn `certutil` / `bitsadmin` ra mạng bằng Host Firewall", "mitre_id": "M1037", "config_vi": "Tạo rule Windows Firewall chặn Outbound của `bitsadmin.exe` và `certutil.exe` ra ngoài Internet (nếu không dùng CRL công cộng qua CLI).", "applies_to": "Vô hiệu hoá mẹo tải file bằng LOLBins", "side_effect_vi": "Kiểm tra trước các tác vụ kiểm tra chứng chỉ số tự động trên máy chủ PKI."},
                {"control": "Kiểm soát thực thi ứng dụng (WDAC / AppLocker)", "mitre_id": "M1038", "config_vi": "Dù công cụ được tải xuống đĩa, không cho phép chạy tệp chưa ký số nằm trong `Users\\Public`, `Temp`, `Downloads`.", "applies_to": "Chặn toàn bộ công cụ ngoại lai kể cả khi vượt qua được Proxy", "side_effect_vi": "Cần khai báo ngoại lệ cho phần mềm nội bộ hợp lệ."}
            ]
        }
    },
    {
        "attack_id": "T1190",
        "technique_name": "Exploit Public-Facing Application",
        "summary_vi": "Kẻ tấn công khai thác lỗ hổng phần mềm trên ứng dụng lộ ra Internet (Web server, VPN, Exchange, API, thiết bị mạng biên) để thực thi mã từ xa (RCE) và đặt chân vào mạng nội bộ.",
        "review_status": "draft",
        "behavior": {
            "variants": [
                {
                    "name": "Khai thác lỗ hổng Web/API để thả Webshell hoặc chạy lệnh RCE",
                    "how_vi": "Gửi yêu cầu HTTP độc hại (SQLi, Deserialization, Path Traversal, SSRF/RCE như Log4Shell, ProxyShell) khiến tiến trình web thực thi lệnh hệ thống hoặc ghi tệp webshell `.aspx`/`.php`/`.jsp`.",
                    "prerequisites_vi": "Ứng dụng công khai tồn tại lỗ hổng chưa vá hoặc cấu hình hở.",
                    "platforms": ["Windows", "Linux", "Containers"]
                },
                {
                    "name": "Khai thác thiết bị biên (VPN Gateway / Firewall / Load Balancer)",
                    "how_vi": "Khai thác lỗ hổng xác thực hoặc command injection trên thiết bị biên (Ivanti, Fortinet, Citrix, Cisco) để chiếm quyền quản trị thiết bị và đi thẳng vào mạng nội bộ.",
                    "prerequisites_vi": "Thiết bị biên chưa cập nhật bản vá bảo mật khẩn cấp.",
                    "platforms": ["Network", "Linux"]
                }
            ]
        },
        "artifacts": {
            "items": [
                {"variant": "RCE từ Web Server", "kind": "process", "detail_vi": "Tiến trình web (`w3wp.exe`, `httpd`, `nginx`, `java`, `tomcat`, `node`, `php-fpm`) sinh ra tiến trình con `cmd.exe`, `powershell.exe`, `/bin/sh`, `whoami`, `curl`."},
                {"variant": "Thả Webshell", "kind": "file", "detail_vi": "Tệp mới mang đuôi `.aspx`, `.php`, `.jsp` được ghi vào thư mục webroot (`inetpub\\wwwroot`, `/var/www/html`) bởi chính tiến trình web ngoài thời điểm triển khai code."},
                {"variant": "Tấn công HTTP", "kind": "log", "detail_vi": "WAF / Web Access Log ghi nhận chuỗi thăm dò bất thường (HTTP 500 liên tiếp, `../`, `${jndi:`, POST vào trang quản trị lạ, User-Agent của công cụ quét)."}
            ],
            "baseline": [
                {"context_vi": "Tiến trình con của dịch vụ Web (`w3wp.exe`, `nginx`, `java`)", "normal_vi": "Chỉ xử lý HTTP request trong bộ nhớ và gọi DB/API nội bộ; gần như KHÔNG BAO GIỜ gọi `whoami`, `ipconfig`, `net user`, `cmd.exe`, `/bin/sh`.", "anomalous_vi": "Bất kỳ tiến trình shell hoặc lệnh dò tìm hệ thống nào có cha là Web Server đều là tín hiệu RCE mức Critical."},
                {"context_vi": "Ghi file trong thư mục Webroot", "normal_vi": "Chỉ xảy ra trong khung giờ CI/CD deploy bởi tài khoản/tiến trình triển khai chính thức.", "anomalous_vi": "Tiến trình web (`w3wp.exe` / `www-data`) tự ghi tệp mã nguồn (`.aspx`/`.php`/`.jsp`) vào thư mục webroot."}
            ]
        },
        "telemetry": {
            "collect": [
                {"source": "Sysmon / Linux auditd / eBPF", "event": "Process Creation (Sysmon 1 / auditd execve)", "fields": ["ParentImage/ppid", "Image/exe", "CommandLine/proctitle", "User"], "enable_vi": "Bắt buộc cài cảm biến tiến trình trên mọi máy chủ DMZ/Web", "volume": "medium", "why_vi": "Kể cả khi lỗ hổng là zero-day vượt qua WAF, bước chạy lệnh từ tiến trình web sẽ lập tức bị bắt."},
                {"source": "WAF & Web Access Logs", "event": "HTTP Request & WAF Alert Logs", "fields": ["src_ip", "method", "uri", "status_code", "user_agent", "waf_rule"], "enable_vi": "Đẩy log WAF/Nginx/IIS về SIEM", "volume": "high", "why_vi": "Giúp truy ngược đúng endpoint bị khai thác và IP tấn công để vá ngay."},
                {"source": "File Integrity Monitoring (Sysmon 11 / auditd watch)", "event": "File Write trong Webroot", "fields": ["Image", "TargetFilename", "User"], "enable_vi": "Giám sát ghi file `.aspx`, `.php`, `.jsp`, `.ashx` trong webroot", "volume": "low", "why_vi": "Phát hiện thả webshell ngay trong vài giây."}
            ],
            "skip": [
                {"source": "Cảnh báo từng lượt quét cổng / bot quét 404 ngoài Internet", "reason_vi": "Mọi IP công khai đều bị quét hàng nghìn lần mỗi ngày; chỉ nên cảnh báo khi có tín hiệu khai thác thành công (HTTP 200 vào endpoint lạ, tạo file webroot hoặc sinh tiến trình con)."}
            ]
        },
        "detection": {
            "logic": [
                {"name": "Web Server sinh tiến trình Shell / Discovery (Dấu hiệu RCE)", "logic_vi": "Bắt `ParentImage` là `w3wp.exe`, `httpd`, `nginx`, `tomcat`, `java`, `php-fpm`, `node` sinh ra `cmd.exe`, `powershell.exe`, `sh`, `bash`, `whoami`, `net.exe`, `curl`.", "fp_vi": "Cực thấp — luôn xử lý ưu tiên Critical.", "tuning_vi": "Nếu ứng dụng thật sự cần gọi tiện ích ngoài (như `ffmpeg`/`wkhtmltopdf`), chỉ whitelist đúng binary đó."},
                {"name": "Ghi tệp kịch bản mới vào thư mục Webroot", "logic_vi": "Cảnh báo khi có tệp `.aspx`/`.php`/`.jsp` tạo mới trong thư mục web bởi tiến trình không phải công cụ CI/CD deploy.", "fp_vi": "Cực thấp.", "tuning_vi": "Loại trừ tài khoản/tiến trình deploy chính thức trong khung giờ release."}
            ]
        },
        "mitigation": {
            "items": [
                {"control": "Quản lý lỗ hổng & Vá khẩn cấp tài sản lộ ra Internet", "mitre_id": "M1051", "config_vi": "Thiết lập SLA vá < 48–72 giờ cho các lỗ hổng CVE đang bị khai thác (CISA KEV) trên VPN, Firewall, Web Server công khai.", "applies_to": "Đóng cửa lỗ hổng trước khi kẻ tấn công quét tới", "side_effect_vi": "Đòi hỏi quy trình test nhanh và lịch bảo trì ngoài giờ cho dịch vụ biên."},
                {"control": "Phân vùng DMZ nghiêm ngặt & Chặn chiều ra từ Web Server", "mitre_id": "M1030", "config_vi": "Cô lập máy chủ Web trong DMZ; chặn Web Server kết nối trực tiếp vào mạng quản trị/AD và hạn chế outbound Internet.", "applies_to": "Dù bị RCE cũng không thể tải thêm công cụ hoặc nhảy ngay vào mạng nội bộ", "side_effect_vi": "Phải khai báo tường minh từng luồng kết nối từ Web tới DB/API backend."},
                {"control": "WAF & Chạy dịch vụ Web với quyền tối thiểu (không quyền ghi Webroot)", "mitre_id": "M1026", "config_vi": "Thu hồi quyền Write của tài khoản chạy web (`IIS_IUSRS`/`www-data`) trên thư mục chứa mã nguồn web.", "applies_to": "Ngăn thả Webshell ngay cả khi có lỗ hổng upload file", "side_effect_vi": "Thư mục upload ảnh/tài liệu của người dùng phải tách riêng và tắt quyền thực thi script."}
            ]
        }
    },
    {
        "attack_id": "T1071.001",
        "technique_name": "Web Protocols",
        "summary_vi": "Mã độc ẩn kênh điều khiển từ xa (C2) bên trong lưu lượng HTTP/HTTPS thông thường để trà trộn vào hàng triệu truy cập web hàng ngày và vượt qua tường lửa.",
        "review_status": "draft",
        "behavior": {
            "variants": [
                {
                    "name": "HTTPS Beaconing định kỳ tới máy chủ C2 riêng",
                    "how_vi": "Payload gọi ra máy chủ kẻ tấn công theo chu kỳ đều đặn (kèm jitter ngẫu nhiên nhẹ) qua cổng 443 với chứng chỉ tự ký hoặc Let's Encrypt trên tên miền mới đăng ký.",
                    "prerequisites_vi": "Máy trạm kết nối được cổng 80/443 ra ngoài (trực tiếp hoặc qua Proxy).",
                    "platforms": ["Windows", "Linux", "macOS"]
                },
                {
                    "name": "Lợi dụng dịch vụ đám mây/CDN hợp lệ làm trung gian C2",
                    "how_vi": "Dùng API của dịch vụ hợp pháp (GitHub, Telegram, Discord, Slack, Google Drive, Azure Front Door) để nhận lệnh và gửi kết quả nhằm né danh sách chặn tên miền lạ.",
                    "prerequisites_vi": "Proxy doanh nghiệp cho phép truy cập các dịch vụ đám mây phổ biến.",
                    "platforms": ["Windows", "Linux", "macOS"]
                }
            ]
        },
        "artifacts": {
            "items": [
                {"variant": "HTTPS Beaconing", "kind": "network", "detail_vi": "Kết nối lặp đi lặp lại hàng trăm lần/ngày tới cùng một domain mới tạo (< 30 ngày) hoặc IP trần, với kích thước gói tin gửi–nhận gần như đồng nhất."},
                {"variant": "TLS bất thường", "kind": "network", "detail_vi": "Dấu vân tay TLS (`JA3`/`JA4`) khớp với các framework C2 (Cobalt Strike, Sliver, Metasploit) hoặc chứng chỉ tự ký với trường Subject mặc định/trống."},
                {"variant": "Tiến trình gọi ra", "kind": "process", "detail_vi": "Tiến trình không phải trình duyệt (`rundll32.exe`, `powershell.exe`, binary lạ ở `AppData`) liên tục mở kết nối 443 ra ngoài."}
            ],
            "baseline": [
                {"context_vi": "Tiến trình mở kết nối HTTPS (cổng 443)", "normal_vi": "Trình duyệt (`chrome.exe`, `msedge.exe`), ứng dụng họp/chat chuẩn (`Teams`, `Zoom`, `OneDrive`), Windows Update.", "anomalous_vi": "`rundll32.exe`, `regsvr32.exe`, `notepad.exe`, `powershell.exe` hoặc file chưa ký số trong `AppData`/`Temp` liên tục gọi cổng 443."},
                {"context_vi": "Mẫu lưu lượng tới 1 tên miền", "normal_vi": "Truy cập tập trung trong giờ làm việc khi người dùng thao tác; kích thước dữ liệu biến thiên lớn (tải ảnh, CSS, video).", "anomalous_vi": "Kết nối đều đặn 24/7 kể cả 3 giờ sáng khi người dùng đã tắt màn hình, gói tin nhỏ và lặp lại theo nhịp đều."}
            ]
        },
        "telemetry": {
            "collect": [
                {"source": "Web Proxy / Firewall", "event": "HTTP/HTTPS Access Logs (có TLS Inspection)", "fields": ["src_ip", "dest_host", "uri", "user_agent", "bytes_out", "bytes_in", "category"], "enable_vi": "Đẩy log Proxy về SIEM kèm phân loại danh mục tên miền", "volume": "high", "why_vi": "Phát hiện truy cập tới tên miền chưa phân loại (Uncategorized), domain mới tạo và mẫu beacon lặp đều."},
                {"source": "Zeek NSM", "event": "conn.log, ssl.log, http.log", "fields": ["id.orig_h", "id.resp_h", "server_name", "ja3", "duration", "orig_bytes"], "enable_vi": "Triển khai cảm biến Zeek tại cổng mạng ra Internet", "volume": "medium", "why_vi": "Phân tích tần suất beacon và dấu vân tay JA3/JA4 mà không cần giải mã toàn bộ nội dung TLS."},
                {"source": "Sysmon", "event": "EID 3 (Network Connection) & EID 22 (DNS Query)", "fields": ["Image", "DestinationIp", "QueryName"], "enable_vi": "Gắn tiến trình nguồn với kết nối ra ngoài", "volume": "medium", "why_vi": "Phân biệt ngay lưu lượng HTTPS đến từ Chrome hợp lệ hay từ tiến trình lạ bị tiêm mã."}
            ],
            "skip": [
                {"source": "Kiểm tra thủ công từng kết nối tới CDN lớn (Akamai, Cloudflare, Google) không có ngữ cảnh tiến trình", "reason_vi": "Chiếm > 60% lưu lượng Internet thông thường; cần kết hợp trường `Image` từ endpoint hoặc phân tích nhịp beacon dài hạn."}
            ]
        },
        "detection": {
            "logic": [
                {"name": "Tiến trình bất thường kết nối HTTPS ra tên miền mới / IP trần", "logic_vi": "Tương quan Sysmon EID 3 + Proxy/Zeek: tiến trình không phải trình duyệt/app tin cậy kết nối cổng 80/443 tới IP trực tiếp hoặc domain chưa phân loại.", "fp_vi": "Thấp.", "tuning_vi": "Loại trừ các tác nhân cập nhật hợp pháp đã ký số theo `Image`."},
                {"name": "Phát hiện nhịp Beaconing kéo dài ngoài giờ làm việc", "logic_vi": "Phân tích chuỗi thời gian trên Proxy/Zeek `conn.log`: tìm cặp `(src_ip, dest_host)` có > 50 kết nối cách đều nhau (độ lệch chuẩn khoảng cách nhỏ) duy trì suốt đêm.", "fp_vi": "Trung bình: các dịch vụ kiểm tra trạng thái/đồng bộ đám mây (NTP, telemetry phần mềm).", "tuning_vi": "Loại trừ top domain hợp lệ và tập trung vào domain có số máy truy cập thấp (1–3 máy trong toàn công ty)."}
            ]
        },
        "mitigation": {
            "items": [
                {"control": "Chặn tên miền mới đăng ký (NRD) & tên miền chưa phân loại ở Proxy/DNS", "mitre_id": "M1021", "config_vi": "Cấu hình Web Proxy / DNS Filter chặn hoặc cô lập các tên miền mới tạo dưới 30 ngày và danh mục `Uncategorized`/`Dynamic DNS`.", "applies_to": "Chặn ngay phần lớn hạ tầng C2 mới dựng của kẻ tấn công", "side_effect_vi": "Đôi khi chặn nhầm website khởi nghiệp hoặc landing page sự kiện vừa ra mắt; cần quy trình mở ngoại lệ nhanh."},
                {"control": "Ép mọi lưu lượng HTTP/HTTPS đi qua Web Proxy có xác thực", "mitre_id": "M1031", "config_vi": "Chặn trực tiếp cổng 80/443 từ máy trạm ra Internet tại Firewall biên, bắt buộc đi qua Proxy tập trung.", "applies_to": "Ngăn mã độc gọi thẳng ra IP C2 để né hệ thống giám sát Proxy", "side_effect_vi": "Các phần mềm không hỗ trợ Proxy hệ thống cần khai báo riêng."},
                {"control": "Hạn chế các ứng dụng chat/lưu trữ cá nhân không dùng trong doanh nghiệp", "mitre_id": "M1021", "config_vi": "Chặn API Telegram, Discord, Pastebin trên máy chủ và máy trạm không có nhu cầu công việc.", "applies_to": "Ngăn lợi dụng dịch vụ đám mây hợp lệ làm kênh C2", "side_effect_vi": "Trao đổi với bộ phận kinh doanh/marketing nếu có nhóm dùng Telegram làm việc với khách hàng."}
            ]
        }
    },
    {
        "attack_id": "T1027",
        "technique_name": "Obfuscated Files or Information",
        "summary_vi": "Mã hoá, đóng gói (packer), chia nhỏ hoặc làm rối chuỗi lệnh/tệp tin để che giấu từ khoá nhạy cảm, vượt qua bộ lọc chữ ký Antivirus và luật phát hiện dựa trên chuỗi tĩnh.",
        "review_status": "draft",
        "behavior": {
            "variants": [
                {
                    "name": "Làm rối dòng lệnh (Command-Line Obfuscation)",
                    "how_vi": "Chèn ký tự thoát (`^` trong CMD, `` ` `` trong PowerShell), nối chuỗi, đảo ngược ký tự hoặc mã hoá Base64/XOR để né luật tìm chuỗi cố định như `mimikatz` hay `DownloadString`.",
                    "prerequisites_vi": "Có khả năng thực thi trình thông dịch dòng lệnh.",
                    "platforms": ["Windows", "Linux", "macOS"]
                },
                {
                    "name": "Đóng gói mã độc trong tệp lưu trữ mật khẩu hoặc tệp đa lớp",
                    "how_vi": "Nén payload nhiều lớp (HTML Smuggling, file `.zip` đặt mật khẩu, binary đóng gói UPX/PyInstaller) để công cụ quét tĩnh không đọc được nội dung bên trong.",
                    "prerequisites_vi": "Chuyển được tệp tới máy nạn nhân.",
                    "platforms": ["Windows", "Linux", "macOS"]
                }
            ]
        },
        "artifacts": {
            "items": [
                {"variant": "Làm rối dòng lệnh", "kind": "process", "detail_vi": "CommandLine dài bất thường (> 500 ký tự), chứa mật độ cao ký tự `^`, `` ` ``, `;`, `+`, `[char]`, `-join` hoặc chuỗi Base64 dài."},
                {"variant": "Giải mã lúc chạy", "kind": "log", "detail_vi": "PowerShell Script Block Logging (EID 4104) và AMSI tự động ghi lại nội dung **sau khi đã giải rối/giải mã** trong bộ nhớ."},
                {"variant": "HTML Smuggling / Nén", "kind": "file", "detail_vi": "Trình duyệt tự sinh tệp `.iso`/`.zip`/`.lnk` từ trang `.html` cục bộ hoặc tệp nhị phân có entropy cao, không có chữ ký số."}
            ],
            "baseline": [
                {"context_vi": "Độ dài & ký tự đặc biệt trên CommandLine", "normal_vi": "Lệnh quản trị chuẩn ngắn gọn, rõ ràng, ít ký tự thoát hoặc nối chuỗi.", "anomalous_vi": "Dòng lệnh có hàng chục dấu `^` (CMD), nhiều dấu backtick `` ` `` (PowerShell), hoặc khối Base64 dài không phải script quản trị đã ký số."},
                {"context_vi": "Chạy script từ trình thông dịch", "normal_vi": "Chạy tệp `.ps1`/`.sh` rõ ràng trên đĩa.", "anomalous_vi": "Giải mã chuỗi trong bộ nhớ (`FromBase64String`, `base64 -d`) rồi chuyển thẳng sang thực thi."}
            ]
        },
        "telemetry": {
            "collect": [
                {"source": "Microsoft-Windows-PowerShell/Operational", "event": "EID 4104 (Script Block Logging)", "fields": ["ScriptBlockText", "Path"], "enable_vi": "Bật GPO Script Block Logging", "volume": "medium", "why_vi": "Lớp giải mã tự nhiên mạnh nhất: dù lớp ngoài có làm rối nhiều tầng, tầng thực thi cuối cùng vẫn lộ nguyên hình trong EID 4104."},
                {"source": "Sysmon / WinSec", "event": "Sysmon EID 1 / Security 4688", "fields": ["Image", "CommandLine", "ParentImage"], "enable_vi": "Bật Process Creation + CommandLine", "volume": "medium", "why_vi": "Phát hiện ngay dấu hiệu làm rối trên dòng lệnh (`^`, `-enc`, độ dài bất thường) và quan hệ cha–con (không bị ảnh hưởng bởi obfuscation)."},
                {"source": "AMSI / EDR", "event": "Antimalware Scan Interface Telemetry", "fields": ["ContentName", "AppName", "ScanResult"], "enable_vi": "Bật mặc định với Windows Defender / EDR hiện đại", "volume": "low", "why_vi": "Chặn và ghi nhận nội dung đã giải mã của PowerShell, VBScript, JScript và .NET trước khi chạy."}
            ],
            "skip": [
                {"source": "Viết hàng trăm luật regex chỉ để bắt từng biến thể đổi chữ hoa/thường", "reason_vi": "Dễ bị vượt qua và tốn công bảo trì; hãy tập trung vào **hành vi sau khi giải mã** (EID 4104, tiến trình cha–con, kết nối mạng, truy cập LSASS)."}
            ]
        },
        "detection": {
            "logic": [
                {"name": "Mật độ ký tự làm rối bất thường trên CMD / PowerShell", "logic_vi": "Cảnh báo khi `CommandLine` của `cmd.exe` chứa > 5 ký tự `^`, hoặc `powershell.exe` chứa nhiều hơn 4 ký tự backtick `` ` `` / chuỗi `FromBase64String` + `IEX`.", "fp_vi": "Rất thấp.", "tuning_vi": "Kiểm tra nhanh nội dung EID 4104 đi kèm cùng thời điểm để xem mục đích thực sự."},
                {"name": "Phát hiện theo hành vi thay vì chuỗi tĩnh", "logic_vi": "Kết hợp tín hiệu obfuscation với hành vi đích: tiến trình cha bất thường (Office/Browser), kết nối mạng ra ngoài, hoặc chạm vào Registry Run / LSASS.", "fp_vi": "Cực thấp.", "tuning_vi": "Đây là chiến lược bền vững nhất theo nguyên lý Pyramid of Pain."}
            ]
        },
        "mitigation": {
            "items": [
                {"control": "Bật AMSI & Script Block Logging bắt buộc", "mitre_id": "M1049", "config_vi": "Đảm bảo AMSI luôn hoạt động song hành với EDR và gỡ bỏ PowerShell v2 để ngăn hạ cấp né AMSI.", "applies_to": "Buộc mọi script làm rối phải lộ nội dung thật khi giải mã", "side_effect_vi": "Không ảnh hưởng ứng dụng hợp lệ."},
                {"control": "Chặn tệp đính kèm làm rối/nén có mật khẩu ở Mail Gateway", "mitre_id": "M1021", "config_vi": "Cách ly email chứa `.html` đính kèm (chống HTML Smuggling) và `.zip`/`.rar` có đặt mật khẩu từ bên ngoài.", "applies_to": "Chặn payload đóng gói trước khi vào tới máy người dùng", "side_effect_vi": "File nén mật khẩu hợp lệ từ đối tác cần kênh truyền riêng hoặc xác nhận thủ công."},
                {"control": "Áp dụng WDAC / AppLocker cho Script & Binary", "mitre_id": "M1038", "config_vi": "Yêu cầu ký số đối với script quản trị và chặn chạy tệp không tin cậy từ vùng người dùng.", "applies_to": "Dù mã độc đóng gói cỡ nào cũng không được phép thực thi", "side_effect_vi": "Cần quy trình ký số nội bộ cho script của đội IT."}
            ]
        }
    },
    {
        "attack_id": "T1195.002",
        "technique_name": "Compromise Software Supply Chain",
        "summary_vi": "Kẻ tấn công xâm nhập vào quy trình xây dựng hoặc phân phối phần mềm của nhà cung cấp (như vụ SolarWinds) để chèn backdoor vào bản cập nhật chính chủ có chữ ký số hợp lệ.",
        "review_status": "draft",
        "behavior": {
            "variants": [
                {
                    "name": "Chèn mã độc vào bản cập nhật phần mềm chính chủ (Build Pipeline Compromise)",
                    "how_vi": "Chèn DLL/thư viện độc hại ngay trong quá trình biên dịch của nhà cung cấp khiến bản cập nhật vẫn mang chữ ký số hợp lệ và tự động phân phối tới hàng nghìn khách hàng.",
                    "prerequisites_vi": "Kẻ tấn công chiếm được máy chủ build/CI hoặc kho mã nguồn của nhà cung cấp.",
                    "platforms": ["Windows", "Linux", "macOS"]
                },
                {
                    "name": "Gói thư viện mã nguồn mở độc hại (Dependency Confusion / Typosquatting)",
                    "how_vi": "Đưa gói giả mạo lên npm, PyPI hoặc kho nội bộ; khi lập trình viên hoặc máy chủ CI cài đặt (`npm install`/`pip install`), mã độc chạy ngay trong `postinstall` script.",
                    "prerequisites_vi": "Quy trình build chưa khoá phiên bản/hash gói phụ thuộc.",
                    "platforms": ["Windows", "Linux", "macOS"]
                }
            ]
        },
        "artifacts": {
            "items": [
                {"variant": "Bản cập nhật bị cấy mã (SolarWinds)", "kind": "network", "detail_vi": "Phần mềm quản trị/giám sát nội bộ (vốn chỉ nên nói chuyện trong LAN) bỗng nhiên phân giải DNS và mở kết nối HTTPS ra tên miền lạ ngoài Internet."},
                {"variant": "Bản cập nhật bị cấy mã", "kind": "process", "detail_vi": "Dịch vụ quản trị đã ký số hợp lệ bất ngờ sinh tiến trình con `cmd.exe`, `powershell.exe` hoặc nạp DLL mới ngay sau thời điểm nâng cấp phiên bản."},
                {"variant": "Gói thư viện độc hại", "kind": "process", "detail_vi": "`node`, `npm`, `python`, `pip` trong quá trình cài gói mở kết nối đẩy biến môi trường (`.env`, AWS keys) ra IP/domain bên ngoài."}
            ],
            "baseline": [
                {"context_vi": "Kết nối mạng của máy chủ quản trị nội bộ (Monitoring / Backup / NMS)", "normal_vi": "Chỉ giao tiếp nội bộ với các máy chủ được giám sát và kết nối định kỳ tới đúng 1 domain cập nhật chính chủ của hãng.", "anomalous_vi": "Máy chủ quản trị bỗng truy vấn tên miền ngẫu nhiên (DGA/DNS beacon) hoặc kết nối ra hạ tầng đám mây không liên quan tới hãng phần mềm."},
                {"context_vi": "Hành vi sau nâng cấp phần mềm", "normal_vi": "Dịch vụ chạy ổn định, không sinh shell hay đọc thông tin xác thực hệ thống.", "anomalous_vi": "Vài ngày/tuần sau bản cập nhật (sleep delay), tiến trình dịch vụ bắt đầu dò mạng, đọc chứng chỉ SAML hoặc tạo tài khoản mới."}
            ]
        },
        "telemetry": {
            "collect": [
                {"source": "DNS Server / Zeek / Firewall", "event": "DNS Query & Outbound Connection Logs", "fields": ["src_ip", "query", "dest_ip", "dest_port", "bytes_out"], "enable_vi": "Ghi log toàn bộ truy vấn DNS và kết nối chiều ra từ phân vùng máy chủ quản trị", "volume": "medium", "why_vi": "Vụ SolarWinds cho thấy chữ ký số hợp lệ vượt qua AV, nhưng truy vấn DNS bất thường từ máy chủ quản trị lại là dấu vết phơi bày rõ nhất."},
                {"source": "Sysmon / EDR", "event": "Sysmon EID 1 (Process) & EID 3 (Network)", "fields": ["Image", "ParentImage", "CommandLine", "DestinationHostname", "Hashes"], "enable_vi": "Giám sát cả phần mềm đã ký số trên máy chủ trọng yếu (không whitelist mù quáng)", "volume": "medium", "why_vi": "Phát hiện khi phần mềm chính chủ bắt đầu có hành vi sai lệch so với baseline (như sinh shell hoặc gọi mạng lạ)."},
                {"source": "CI/CD & Artifact Registry", "event": "Build & Package Install Audit Logs", "fields": ["repo", "package_name", "version", "sha256", "runner_ip"], "enable_vi": "Bật audit log trên GitHub Actions / GitLab CI / Nexus", "volume": "low", "why_vi": "Phát hiện sớm gói phụ thuộc lạ hoặc thay đổi trái phép trong pipeline build."}
            ],
            "skip": [
                {"source": "Tin tưởng tuyệt đối mọi tệp có chữ ký số hợp lệ (bỏ qua giám sát hành vi)", "reason_vi": "Đây chính là điểm mù chết người trong tấn công chuỗi cung ứng: tệp bị cấy mã vẫn mang chữ ký số thật của nhà cung cấp."}
            ]
        },
        "detection": {
            "logic": [
                {"name": "Máy chủ quản trị / Monitoring kết nối ra tên miền lạ", "logic_vi": "Lập danh sách cho phép (allowlist) domain chiều ra cho máy chủ hạ tầng (SolarWinds, SCCM, Backup, SIEM); cảnh báo ngay bất kỳ truy vấn DNS/HTTPS nào ra ngoài danh sách đó.", "fp_vi": "Rất thấp sau khi thiết lập baseline 1–2 tuần.", "tuning_vi": "Cập nhật allowlist khi hãng thay đổi hạ tầng phân phối bản vá."},
                {"name": "Phần mềm quản trị sinh tiến trình shell hoặc đọc kho chứng chỉ", "logic_vi": "Cảnh báo khi tiến trình dịch vụ hạ tầng sinh `powershell.exe`/`cmd.exe` hoặc truy cập kho chứng chỉ/AD bất thường.", "fp_vi": "Thấp.", "tuning_vi": "Đối chiếu ngay với lịch thay đổi cấu hình (Change Request) của đội hạ tầng."}
            ]
        },
        "mitigation": {
            "items": [
                {"control": "Chặn hoàn toàn Internet chiều ra cho máy chủ quản trị trọng yếu", "mitre_id": "M1030", "config_vi": "Đặt máy chủ giám sát/quản trị trong vùng mạng cô lập, chặn outbound Internet mặc định; tải bản vá qua máy trung gian có kiểm duyệt.", "applies_to": "Dù bản cập nhật bị cấy backdoor, mã độc vẫn không thể liên lạc về máy chủ C2", "side_effect_vi": "Phải cập nhật phần mềm theo quy trình offline/staging thay vì bấm auto-update trực tiếp."},
                {"control": "Khoá phiên bản & Hash gói phụ thuộc (Lockfile + Private Registry)", "mitre_id": "M1047", "config_vi": "Bắt buộc dùng `package-lock.json` / hash pinning, cài gói qua proxy nội bộ (Artifactory/Nexus) và tắt chạy script tự động không cần thiết khi cài.", "applies_to": "Chặn tấn công Dependency Confusion và gói mã nguồn mở bị cấy mã", "side_effect_vi": "Lập trình viên phải qua bước kiểm duyệt khi thêm thư viện mới."},
                {"control": "Nguyên tắc quyền tối thiểu cho tài khoản dịch vụ phần mềm bên thứ ba", "mitre_id": "M1026", "config_vi": "Không cấp quyền Domain Admin cho công cụ giám sát/quản trị bên thứ ba; tách riêng quyền đọc giám sát.", "applies_to": "Giới hạn thiệt hại nếu phần mềm bên thứ ba bị chiếm quyền", "side_effect_vi": "Một số tính năng tự động sửa lỗi từ xa của phần mềm quản trị sẽ bị hạn chế."}
            ]
        }
    }
]

def run():
    print("[*] Bat dau tao bang va nap du lieu Ho so 5 mat xich (technique_playbooks)...")
    client = SupabaseDataClient()

    with client.get_pg_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(DDL)
            count = 0
            for pb in PLAYBOOKS:
                cur.execute("""
                    INSERT INTO public.technique_playbooks (
                        attack_id, technique_name, summary_vi, review_status,
                        behavior, artifacts, telemetry, detection, mitigation
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (attack_id) DO UPDATE SET
                        technique_name = EXCLUDED.technique_name,
                        summary_vi = EXCLUDED.summary_vi,
                        review_status = EXCLUDED.review_status,
                        behavior = EXCLUDED.behavior,
                        artifacts = EXCLUDED.artifacts,
                        telemetry = EXCLUDED.telemetry,
                        detection = EXCLUDED.detection,
                        mitigation = EXCLUDED.mitigation,
                        updated_at = now();
                """, (
                    pb["attack_id"],
                    pb["technique_name"],
                    pb["summary_vi"],
                    pb["review_status"],
                    json.dumps(pb["behavior"], ensure_ascii=False),
                    json.dumps(pb["artifacts"], ensure_ascii=False),
                    json.dumps(pb["telemetry"], ensure_ascii=False),
                    json.dumps(pb["detection"], ensure_ascii=False),
                    json.dumps(pb["mitigation"], ensure_ascii=False),
                ))
                count += 1

    with open("supabase/migrations/0004_technique_playbooks.sql", "w", encoding="utf-8") as f:
        f.write(DDL.lstrip())
        print("[+] Da xuat file supabase/migrations/0004_technique_playbooks.sql")

    print(f"[OK] Da nap {count} playbook vao public.technique_playbooks!")

if __name__ == "__main__":
    run()
