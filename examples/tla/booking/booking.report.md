# booking

TLC reached 25 states and 64 steps. The chart draws 6 states and 11 arrows.
The view hides 16 steps, so the chart does not draw them.

## NoDoubleBooking breaks
The shortest path has 4 steps:
0. Phòng trống
1. gửi đặt phòng: 1 yêu cầu chờ duyệt
2. gửi đặt phòng: 2 yêu cầu chờ duyệt
3. quản lý duyệt: Đã có lượt duyệt, còn yêu cầu chờ
4. quản lý duyệt: Hai lượt cùng được duyệt

## Rules that hold
TypeOK, NoDeadlock
