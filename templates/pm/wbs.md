# Project Schedule — <Tên dự án>

<!-- Template: templates/pm/wbs.md. File: docs/pm/wbs.md. Tạo/cập nhật bằng /sdlc-builder:pm schedule.
     Theo mẫu WBS Excel của công ty: các mục dưới tương ứng các sheet
     (0. History, 1. Master Schedule, 2. Project Schedule — sheet chính, Calendar, Member & time).
     Cột Plan do PM chốt. Cột Actual + Progress Rate cập nhật từ state.yaml khi chạy lại — không sửa tay. -->

| Mục | Nội dung |
|---|---|
| Project Name | |
| Management No | |
| Reference Date | YYYY-MM-DD |
| Updater | |
| Version | 1.0 |

## 1. Project Schedule

<!-- Sheet chính.
     Lv: 0 = giai đoạn (I., II., ...) · 1, 2, 3, 4 = cấp công việc (đánh số 1., 2., ... trong cấp cha).
     Code: mã WBS phân cấp theo số thứ tự (2.4.1.2 = giai đoạn II → mục 4 → mục 1 → mục 2); Task name thụt lề theo Lv.
     Company: công ty thực hiện (bên mình / khách hàng — xem Member). PIC: người phụ trách, nhiều người cách nhau "、".
     Dòng cha: Plan Start = min, Plan End = max của dòng con; Progress Rate = trung bình dòng con.
     Ref: ID liên quan (REQ / SCR / INC / TASK / phase) — để cập nhật Actual từ state. -->

**Progress Rate**: 10%: Started · 50%: In self-review / Correction · 80%: Under review / Correction · 90%: Pending approval · 100%: Completed

| # | Lv | Code | Task name | Ref | Company | PIC | Plan Start | Plan End | Actual Start | Actual End | Progress Rate |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 0 | 1 | **I. Design** | | | | | | | | |
| 2 | 1 | 1.1 | 1. Design | design-basic | | | | | | | |
| 3 | 2 | 1.1.1 | &emsp;1. <Chức năng / màn hình> | SCR-001 | | | | | | | |
| 4 | 3 | 1.1.1.1 | &emsp;&emsp;1. <Hạng mục con> | REQ-001 | | | | | | | |
| 5 | 1 | 1.2 | 2. Internal review & Update | | | | | | | | |
| 6 | 1 | 1.3 | 3. Translate to JP | | | | | | | | |
| 7 | 1 | 1.4 | 4. Client review | | | | | | | | |
| 8 | 1 | 1.5 | 5. Update client review | | | | | | | | |
| 9 | 0 | 2 | **II. Development** | implement | | | | | | | |
| 10 | 0 | 3 | **III. Unit Test** | qa-unit, test-unit | | | | | | | |
| 11 | 1 | 3.1 | 1. Create testcase | | | | | | | | |
| 12 | 1 | 3.2 | 2. Review testcase | | | | | | | | |
| 13 | 1 | 3.3 | 3. Fix comment | | | | | | | | |
| 14 | 1 | 3.4 | 4. Execute test | | | | | | | | |
| 15 | 0 | 4 | **IV. Integration Testing** | | | | | | | | |
| 16 | 1 | 4.1 | 1. Create testcase | | | | | | | | |
| 17 | 1 | 4.2 | 2. Review testcase | | | | | | | | |
| 18 | 1 | 4.3 | 3. Fix comment | | | | | | | | |
| 19 | 1 | 4.4 | 4. Execute test | | | | | | | | |
| 20 | 1 | 4.5 | 5. Create test summary report | | | | | | | | |
| 21 | 0 | 5 | **V. Release** | release | | | | | | | |
| 22 | 1 | 5.1 | 1. Create Deployment Guideline | | | | | | | | |
| 23 | 1 | 5.2 | 2. Translate to JP | | | | | | | | |
| 24 | 1 | 5.3 | 3. Client review | | | | | | | | |
| 25 | 1 | 5.4 | 4. Update client review | | | | | | | | |
| 26 | 0 | 6 | **VI. UAT** | test-acceptance | | | | | | | |
| 27 | 1 | 6.1 | 1. UAT | | <khách hàng> | | | | | | |
| 28 | 1 | 6.2 | 2. Fix bug | | | | | | | | |

## 2. Master Schedule

<!-- Tổng hợp mức giai đoạn / milestone từ Project Schedule. Effort (MM) = man-month ước lượng (mục 3).
     Ký hiệu thực hiện: Create at <công ty> · Review/approve at <khách hàng> · Acceptance test at <khách hàng> · Fix bug UAT. -->

| Start Date | End Date |
|---|---|
| YYYY-MM-DD | YYYY-MM-DD |

| # | Phase | Milestone No. | Content | PIC | Effort (MM) | Start Date | Finish Date |
|---|---|---|---|---|---|---|---|
| 1 | Design Phase | Milestone 1 | Requirement Analyze & Create design | | | | |
| 2 | Design Phase | | Review | | | | |
| 3 | Design Phase | | Update follow comment | | | | |
| 4 | Development Phase | Milestone 2 | Coding | | | | |
| 5 | Development Phase | | UT | | | | |
| 6 | Development Phase | | IT | | | | |
| 7 | Development Phase | | Release | | | | |
| 8 | UAT Phase | Milestone 3 | UAT | | | | |
| 9 | UAT Phase | | Fix bug UAT | | | | |

```mermaid
gantt
  dateFormat YYYY-MM-DD
  axisFormat %m/%d
  section Design Phase
  Requirement Analyze & Create design :m11, 2026-07-01, 25d
  Review                              :m12, 2026-07-08, 22d
  section Development Phase
  Coding                              :m21, after m11, 20d
```

## 3. Estimation

<!-- Cơ sở cho Effort (MM) ở Master Schedule. Không có trong file mẫu — giữ để ước lượng lại nhất quán. -->

| Hạng mục | Số lượng | Độ khó | Effort chuẩn (MD) | Effort (MD) | Ghi chú |
|---|---|---|---|---|---|
| Màn hình (SCR) | | thấp / TB / cao | | | |
| API | | | | | |
| **Tổng** | | | | | 1 MM = <n> MD; buffer <x>% |

## 4. Calendar

<!-- Ngày nghỉ (lễ, Tết, du lịch công ty...) — không tính khi xếp lịch. Thêm dòng nếu thiếu. -->

| 祝祭日他 | 日付 | 備考 |
|---|---|---|
| 元日 | YYYY-MM-DD | |

## 5. Member

| Member | Company | Role |
|---|---|---|
| | | |

## 6. History

### Approval History

| No. | Ver | Creator | Date | Head of Group | Date | Head of Department | Date |
|---|---|---|---|---|---|---|---|
| 1 | 1.0 | | | | | | |

### Edit History

| No. | Updated date | Ver | Updater | Note |
|---|---|---|---|---|
| 1 | YYYY-MM-DD | 1.0 | | Create new |
